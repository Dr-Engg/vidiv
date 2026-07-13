---
name: data-engineering
description: Data engineering patterns for ETL pipelines, data warehousing, Apache Spark, and data quality validation
---

# Data Engineering

## ETL Pipeline Pattern

Each stage is a separate, independently testable method — extract knows only about the source, load knows only about the warehouse, and transform has no I/O at all. That separation is what lets you unit-test `transform` with plain dicts and swap the source or destination without touching business logic.

```python
from datetime import datetime
from dataclasses import dataclass, field

@dataclass
class PipelineResult:
    records_extracted: int
    records_transformed: int
    records_loaded: int
    errors: list[str]
    duration_seconds: float

class OrderPipeline:
    def __init__(self, source_db, warehouse_db):
        self.source = source_db
        self.warehouse = warehouse_db

    def extract(self, since: datetime) -> list[dict]:
        # watermark-based incremental extract: only rows touched since the
        # last successful run, not a full table scan every time
        query = """
            SELECT o.*, c.name AS customer_name, c.segment
            FROM orders o
            JOIN customers c ON o.customer_id = c.id
            WHERE o.updated_at > %s
        """
        return self.source.fetch_all(query, [since])

    def transform(self, records: list[dict]) -> list[dict]:
        transformed = []
        for record in records:
            transformed.append({
                "order_id": record["id"],
                "customer_name": record["customer_name"],
                "segment": record["segment"].upper(),
                "total_amount": float(record["total"]),
                "order_date": record["created_at"].date(),
                "fiscal_quarter": get_fiscal_quarter(record["created_at"]),
                "is_high_value": float(record["total"]) > 1000,
                "loaded_at": datetime.utcnow(),
            })
        return transformed

    def load(self, records: list[dict]) -> int:
        # upsert on a natural key makes re-running the same batch a no-op
        # instead of a duplicate insert — required for at-least-once retries
        return self.warehouse.upsert_batch(
            table="fact_orders",
            records=records,
            conflict_keys=["order_id"],
            batch_size=5000,
        )

    def run(self, since: datetime) -> PipelineResult:
        start = datetime.utcnow()
        raw = self.extract(since)
        clean = self.transform(raw)
        loaded = self.load(clean)
        return PipelineResult(
            records_extracted=len(raw),
            records_transformed=len(clean),
            records_loaded=loaded,
            errors=[],
            duration_seconds=(datetime.utcnow() - start).total_seconds(),
        )
```

The watermark (`o.updated_at > since`) is what makes this incremental rather than a full reload — cost per run is O(rows changed since last run), not O(table size). It has one sharp edge: if `since` is set from wall-clock time rather than the max `updated_at` actually loaded, a slow-committing transaction that started before the watermark but commits after it can be skipped entirely. Prefer deriving the next watermark from the data you just loaded (or from CDC log position) over trusting `datetime.utcnow()`.

## Apache Spark Processing

```python
from pyspark.sql import SparkSession
from pyspark.sql import functions as F
from pyspark.sql.window import Window

spark = SparkSession.builder \
    .appName("sales-analytics") \
    .config("spark.sql.adaptive.enabled", "true") \
    .config("spark.sql.shuffle.partitions", "200") \
    .getOrCreate()

orders = spark.read.parquet("s3://data-lake/orders/")

daily_revenue = (
    orders
    .filter(F.col("status") == "completed")
    .withColumn("order_date", F.to_date("created_at"))
    .groupBy("order_date", "product_category")
    .agg(
        F.sum("total_amount").alias("revenue"),
        F.count("id").alias("order_count"),
        F.avg("total_amount").alias("avg_order_value"),
    )
    .withColumn(
        "revenue_7d_avg",
        F.avg("revenue").over(
            Window.partitionBy("product_category")
            .orderBy("order_date")
            .rowsBetween(-6, 0)
        )
    )
)

daily_revenue.write \
    .partitionBy("order_date") \
    .mode("overwrite") \
    .parquet("s3://data-warehouse/daily_revenue/")
```

`spark.sql.adaptive.enabled` lets Spark re-plan shuffle partition counts and join strategies at runtime based on actual (not estimated) data sizes, which matters because a static `shuffle.partitions = 200` is a guess that's wrong for a 200 pieces of a differently-sized job. One subtlety in the window function: `rowsBetween(-6, 0)` is a **row-count** window, not a **time** window — it gives a true trailing 7-day average only if there's exactly one row per `order_date` with no gaps. If a category has zero orders on some day (no row at all, since the `groupBy` only emits rows that exist), the "7-day" window silently spans more than 7 calendar days. Use `rangeBetween` on a numeric day-offset column instead of `rowsBetween` if calendar gaps are possible.

Partitioning the output by `order_date` lets downstream readers prune to only the date ranges they need (partition pruning again, same idea as SQL table partitioning) instead of reading the whole dataset.

## Data Quality Checks

Run these between pipeline stages, not just at the end — catching a bad batch before `load` means the warehouse never sees it, versus catching it after and needing a rollback.

```python
from dataclasses import dataclass

@dataclass
class QualityCheck:
    name: str
    query: str
    threshold: float
    severity: str  # "critical" halts the pipeline, "warning" is logged/alerted

CHECKS = [
    QualityCheck(
        name="null_customer_ids",
        query="SELECT COUNT(*) FROM fact_orders WHERE customer_id IS NULL",
        threshold=0,
        severity="critical",
    ),
    QualityCheck(
        name="negative_amounts",
        query="SELECT COUNT(*) FROM fact_orders WHERE total_amount < 0",
        threshold=0,
        severity="critical",
    ),
    QualityCheck(
        name="duplicate_orders",
        query="SELECT COUNT(*) - COUNT(DISTINCT order_id) FROM fact_orders",
        threshold=0,
        severity="warning",
    ),
    QualityCheck(
        name="freshness",
        query="SELECT EXTRACT(EPOCH FROM NOW() - MAX(loaded_at)) / 3600 FROM fact_orders",
        threshold=2.0,
        severity="warning",
    ),
]

def run_quality_checks(db, checks: list[QualityCheck]) -> list[dict]:
    results = []
    for check in checks:
        value = db.fetch_scalar(check.query)
        passed = value <= check.threshold
        results.append({
            "name": check.name,
            "value": value,
            "threshold": check.threshold,
            "passed": passed,
            "severity": check.severity,
        })
        if not passed and check.severity == "critical":
            raise DataQualityError(f"Critical check failed: {check.name} = {value}")
    return results
```

## Data Warehouse Schema (Star Schema)

The fact table's grain — what one row represents — has to match what you're actually measuring, or aggregates silently double-count or under-count. An order can contain multiple line items at different unit prices, so the fact table's grain is the **line item**, not the order; a single `quantity`/`unit_price` pair per `order_id` row would be wrong the moment an order has more than one product.

```sql
CREATE TABLE dim_customers (
    customer_key    BIGINT PRIMARY KEY,
    customer_id     VARCHAR(50) NOT NULL,
    name            VARCHAR(200),
    segment         VARCHAR(50),
    country         VARCHAR(100),
    valid_from      TIMESTAMP NOT NULL,
    valid_to        TIMESTAMP,
    is_current      BOOLEAN DEFAULT TRUE
);
-- valid_from/valid_to/is_current make this a Slowly Changing Dimension
-- Type 2: an update to a customer's segment inserts a new row and closes
-- out the old one, instead of overwriting history. Facts joined against
-- the customer_key that was current at the time of the order still report
-- the segment the customer had *then*, which is what "what was our revenue
-- by segment last quarter" needs to mean.

CREATE TABLE dim_products (
    product_key     BIGINT PRIMARY KEY,
    product_id      VARCHAR(50) NOT NULL,
    name            VARCHAR(200),
    category        VARCHAR(100),
    subcategory     VARCHAR(100)
);

CREATE TABLE fact_order_items (
    order_item_key  BIGINT PRIMARY KEY,
    order_id        VARCHAR(50) NOT NULL,
    line_number     INT NOT NULL,
    customer_key    BIGINT REFERENCES dim_customers(customer_key),
    product_key     BIGINT REFERENCES dim_products(product_key),
    order_date_key  INT,
    quantity        INT,
    unit_price      DECIMAL(10,2),
    line_amount     DECIMAL(12,2),
    loaded_at       TIMESTAMP DEFAULT NOW(),
    UNIQUE (order_id, line_number)
);
```

## Streaming Ingestion and Backpressure

Batch ETL (above) assumes you control when a run happens. Streaming ingestion (Kafka, Kinesis, Spark Structured Streaming) doesn't have that luxury — producers keep emitting regardless of whether the consumer keeps up, so the pipeline needs an explicit backpressure strategy or an unbounded queue turns into an OOM:

- Cap how much a micro-batch consumer pulls per trigger (e.g. Spark's `maxOffsetsPerTrigger`, Kafka consumer `max.poll.records`) so one slow batch doesn't balloon memory trying to catch up all at once
- Commit offsets only after a batch is durably written downstream, so a crash mid-batch replays rather than loses data — this is at-least-once delivery, which is why `load` needs to be idempotent (the same upsert-by-key approach as the batch pipeline)
- Watermarking (`withWatermark` in Structured Streaming) bounds how long the engine waits for late-arriving events before finalizing a windowed aggregate — a tradeoff between completeness (waiting longer catches more stragglers) and latency/memory (state must be held until the watermark passes)

## Anti-Patterns

- Row-by-row processing instead of set-based/batched operations — batching amortizes fixed per-operation overhead (network round trip, transaction commit) across many rows
- Unpartitioned large tables that force full scans for date-range queries
- No data quality checks between stages, so a bad extract silently becomes a bad load
- Loading raw, untransformed data straight into the warehouse and pushing all transformation logic into consumer-side queries
- Full reloads where an incremental (watermark or CDC-based) load would do
- No data lineage — when a number looks wrong, there's no way to trace which run and which source rows produced it

## Checklist

- [ ] Pipeline stages (extract/transform/load) are separately testable
- [ ] Incremental processing driven by a watermark or CDC position, not wall-clock time
- [ ] Data quality checks run between stages, with critical checks able to halt the pipeline
- [ ] Fact table grain matches what's actually being measured (line item vs. order vs. shipment)
- [ ] Slowly changing dimensions use Type 2 (history-preserving) where "as of the time" reporting matters
- [ ] Loads are idempotent (upsert by natural/business key) so retries and replays are safe
- [ ] Streaming consumers bound their per-batch pull size and commit offsets only after durable writes
- [ ] Data freshness monitored with automated alerts
- [ ] Schema evolution handled additively (new nullable columns) rather than breaking changes
