---
name: aws-cloud-patterns
description: AWS cloud patterns for Lambda, ECS, S3, DynamoDB, and Infrastructure as Code with CDK/Terraform
---

# AWS Cloud Patterns

## Lambda Handler Pattern

```typescript
import type { APIGatewayProxyHandlerV2 } from "aws-lambda";
import { DynamoDBClient } from "@aws-sdk/client-dynamodb";
import { DynamoDBDocumentClient, GetCommand } from "@aws-sdk/lib-dynamodb";

// Constructed at module load time, not per invocation.
const ddb = DynamoDBDocumentClient.from(new DynamoDBClient({}));

export const handler: APIGatewayProxyHandlerV2 = async (event) => {
  const id = event.pathParameters?.id;
  if (!id) {
    return { statusCode: 400, body: JSON.stringify({ error: "id is required" }) };
  }

  const { Item } = await ddb.send(
    new GetCommand({ TableName: process.env.TABLE_NAME!, Key: { pk: `ITEM#${id}` } })
  );

  if (!Item) {
    return { statusCode: 404, body: JSON.stringify({ error: "Not found" }) };
  }

  return { statusCode: 200, headers: { "Content-Type": "application/json" }, body: JSON.stringify(Item) };
};
```

Why the client sits outside the handler: Lambda keeps the execution environment (the microVM/container running your code) warm between invocations that land on the same worker. Module-level code — `require`/`import` evaluation, the `DynamoDBClient` constructor, TCP/TLS setup for connection pooling — runs once when the environment initializes, and every subsequent warm invocation replays only the exported handler function against already-open sockets. Put client construction inside the handler and you pay connection-setup latency on every request instead of only on cold starts.

The AWS SDK v3 clients also retry transient failures (throttling, timeouts) internally using an exponential-backoff-with-jitter strategy by default — you generally don't need to hand-roll retry logic around `client.send()` calls for retryable errors; you do need it for business-logic failures the SDK can't see.

## DynamoDB Single-Table Design

```typescript
interface OrderItem {
  pk: string;          // USER#<userId>          — groups a customer's orders
  sk: string;          // ORDER#<orderId>#<ts>    — sorts orders within the group
  gsi1pk: string;      // ORDER#<orderId>         — overloaded index for order-centric lookups
  gsi1sk: string;      // ITEM#<itemId>
  entityType: "Order" | "OrderItem";
  data: Record<string, unknown>;
  ttl?: number;
}

const params = {
  TableName: "AppTable",
  KeyConditionExpression: "pk = :pk AND begins_with(sk, :prefix)",
  ExpressionAttributeValues: { ":pk": `USER#${userId}`, ":prefix": "ORDER#" },
};
```

Model access patterns before schema. List every query the application needs to run, *then* pick a partition/sort key scheme that satisfies each one with a `Query`, never a `Scan`. A single global secondary index (`gsi1pk`/`gsi1sk`) is deliberately reused ("overloaded") across multiple entity types so one table serves several access patterns instead of provisioning a table per entity — this is what "single-table design" actually buys you: fewer round trips (one `Query` returns an item and its related items together) at the cost of a less self-describing schema.

Watch partition key cardinality: DynamoDB spreads throughput across partitions by partition key, and adaptive capacity smooths *some* skew automatically, but a key with low cardinality (e.g., a global `STATUS#pending` key everyone writes to) still creates a hot partition that throttles under load. Prefer high-cardinality keys (`USER#<id>`) and shard further with a suffix if one logical partition is write-heavy.

## CDK Infrastructure

```typescript
import * as cdk from "aws-cdk-lib";
import { Construct } from "constructs";
import * as lambda from "aws-cdk-lib/aws-lambda-nodejs";
import * as dynamodb from "aws-cdk-lib/aws-dynamodb";

export class ApiStack extends cdk.Stack {
  constructor(scope: Construct, id: string, props?: cdk.StackProps) {
    super(scope, id, props);

    const table = new dynamodb.Table(this, "AppTable", {
      partitionKey: { name: "pk", type: dynamodb.AttributeType.STRING },
      sortKey: { name: "sk", type: dynamodb.AttributeType.STRING },
      billingMode: dynamodb.BillingMode.PAY_PER_REQUEST,
      pointInTimeRecovery: true,
      removalPolicy: cdk.RemovalPolicy.RETAIN, // survives `cdk destroy`; delete data explicitly
    });

    const fn = new lambda.NodejsFunction(this, "ApiHandler", {
      entry: "src/handler.ts",
      runtime: cdk.aws_lambda.Runtime.NODEJS_22_X,
      architecture: cdk.aws_lambda.Architecture.ARM_64, // Graviton2: ~20% cheaper per GB-s, same or better perf
      memorySize: 256,   // Lambda allocates CPU proportional to memory — under-sizing memory throttles CPU too
      timeout: cdk.Duration.seconds(10),
      environment: { TABLE_NAME: table.tableName },
    });

    table.grantReadWriteData(fn); // scopes an IAM policy to this table's ARN + its indexes, nothing broader
  }
}
```

`NodejsFunction` bundles your handler with esbuild at synth time, so the deployed artifact contains only the code actually imported — no `node_modules` tree-shaking guesswork needed. `grantReadWriteData` (and its siblings like `grantReadData`) generate a least-privilege policy scoped to the specific table resource ARN instead of a wildcard `dynamodb:*` — always prefer these generated grants over hand-written IAM JSON.

## S3 Event Processing

```typescript
import type { S3Event } from "aws-lambda";
import { S3Client, GetObjectCommand } from "@aws-sdk/client-s3";

const s3 = new S3Client({});

export async function handler(event: S3Event) {
  for (const record of event.Records) {
    const bucket = record.s3.bucket.name;
    const key = decodeURIComponent(record.s3.object.key.replace(/\+/g, " "));
    const requestId = record.responseElements["x-amz-request-id"];

    // Claim the idempotency key with a conditional write (ConditionExpression:
    // "attribute_not_exists(pk)") BEFORE doing any work — not a separate
    // check-then-later-mark. Two concurrent deliveries of the same event race
    // on this single write; exactly one PutItem succeeds, so there is no gap
    // where both invocations can observe "not yet processed" and both proceed.
    const claimed = await claimIdempotencyKey(requestId);
    if (!claimed) continue; // another invocation already owns this event

    try {
      const obj = await s3.send(new GetObjectCommand({ Bucket: bucket, Key: key }));
      await processFile(key, await obj.Body?.transformToString());
    } catch (err) {
      await releaseIdempotencyKey(requestId); // free the claim so a genuine retry can reprocess
      throw err;
    }
  }
}
```

S3 event notifications are **at-least-once**, not exactly-once — the same event can be delivered twice, and Lambda's own async-invoke retry (up to two automatic retries on unhandled errors, then optionally a DLQ or on-failure destination) can also replay a record. A separate "check if processed, do the work, then mark processed" sequence is not actually safe under redelivery: if two deliveries of the same event land as concurrent invocations, both can pass the check before either writes the mark, and both process the file. The claim must happen atomically — a single conditional `PutItem` that both reserves the key and records it — so the redelivered invocation fails the condition and skips instead of racing. This is the same idempotent-receiver requirement you'll see in the microservices-design skill for event consumers — any at-least-once delivery system pushes the dedup responsibility onto the consumer, and the dedup write has to be atomic with the claim, not just present somewhere in the handler.

## Anti-Patterns

- Hardcoding AWS credentials instead of using IAM roles
- Constructing SDK clients inside the handler body instead of at module scope
- Sizing Lambda memory without considering that CPU scales with it — under-provisioning memory silently degrades CPU-bound work
- Scanning DynamoDB instead of querying with key conditions
- One Lambda per CRUD verb instead of grouping by bounded-context/domain
- Missing CloudWatch alarms for error rate, duration, and throttles
- Treating S3/SQS/SNS event handlers as idempotent by assumption instead of by an explicit dedup check
- Implementing that dedup check as check-then-act (read "processed?", do the work, then write "processed") instead of one atomic conditional write — the gap between check and mark is exactly where a redelivered event races through twice

## Checklist

- [ ] SDK clients initialized outside the Lambda handler
- [ ] IAM permissions granted via CDK's scoped `grant*` methods, not wildcard policies
- [ ] DynamoDB access patterns enumerated before the key schema was chosen
- [ ] Lambda uses ARM64 (Graviton) unless a native dependency forces x86_64
- [ ] Event handlers (S3/SQS/SNS/EventBridge) are idempotent against redelivery via an atomic conditional write claiming the dedup key, not a separate check-then-mark step
- [ ] CloudWatch alarms cover Lambda errors, p99 duration, and throttles
- [ ] Infrastructure defined as code (CDK or Terraform), not console clicks
- [ ] Secrets in Secrets Manager or SSM Parameter Store, never in environment variables checked into git
