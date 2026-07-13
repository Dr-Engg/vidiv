---
name: django-patterns
description: Django architecture patterns including DRF, ORM optimization, signals, middleware, and project structure
---

# Django Patterns

## Project Structure

```
project/
  config/
    settings/
      base.py
      local.py
      production.py
    urls.py
    wsgi.py
  apps/
    users/
      models.py
      serializers.py
      views.py
      services.py     # writes: create_order(), cancel_order()
      selectors.py     # reads: get_active_orders_for_user()
      urls.py
      tests/
    orders/
      ...
  common/
    models.py
    permissions.py
    pagination.py
```

Splitting `services.py` (writes) from `selectors.py` (reads) keeps views thin and
gives every piece of business logic exactly one place to live — a view, serializer,
or Celery task that needs to create an order calls the same `services.create_order`
rather than three call sites re-implementing slightly different versions of it.

## ORM Optimization

```python
# select_related: SQL JOIN, one query — for ForeignKey / OneToOne (single row per parent)
orders = Order.objects.select_related("customer", "customer__profile").all()

# prefetch_related: separate query + Python-side join — for reverse FK / ManyToMany
# (a JOIN would multiply parent rows once per child; a second query avoids that)
authors = Author.objects.prefetch_related(
    Prefetch("books", queryset=Book.objects.filter(published=True))
).all()

# defer() / only() trade query flexibility for a smaller result set
posts = Post.objects.defer("body", "metadata").filter(status="published")
emails = User.objects.only("id", "email").filter(is_active=True)

# bulk operations: one round-trip per batch instead of one per row
Product.objects.bulk_create(products, batch_size=1000)
Product.objects.bulk_update(products, ["price", "stock"], batch_size=1000)
```

The `select_related` vs. `prefetch_related` choice is really about cardinality:
joining in a to-many relationship duplicates every parent row once per child row
returned (`O(parents × avg_children)` rows over the wire for no reason), so Django
runs a second query and stitches results together in Python instead — `O(parents +
children)` rows total. Get this backwards (`select_related` on a reverse FK isn't
even valid; `prefetch_related` on a plain FK works but costs an avoidable extra
query) and you either error out or leave a free JOIN on the table. Verify actual
query counts with `django-debug-toolbar` in development and `assertNumQueries` (or
inspecting `django.db.connection.queries`) in tests — "it looks right" and "it issued
N+1 queries" are indistinguishable from the response body alone.

## Django REST Framework Serializers

```python
class OrderSerializer(serializers.ModelSerializer):
    customer_name = serializers.CharField(source="customer.full_name", read_only=True)
    items = OrderItemSerializer(many=True, read_only=True)
    total = serializers.SerializerMethodField()

    class Meta:
        model = Order
        fields = ["id", "customer_name", "items", "total", "status", "created_at"]
        read_only_fields = ["id", "created_at"]

    def get_total(self, obj: Order) -> str:
        # assumes `items` was prefetched by the view — otherwise this is an N+1 per order
        return str(sum(item.price * item.quantity for item in obj.items.all()))

    def validate_status(self, value: str) -> str:
        if self.instance and self.instance.status == "cancelled" and value != "cancelled":
            raise serializers.ValidationError("cannot reopen a cancelled order")
        return value
```

Field-level `validate_<field>` runs only for fields declared in `Meta.fields`;
object-level `validate(self, data)` is for rules spanning two or more fields (e.g. a
date range where `start` must precede `end`) — reach for whichever matches the
rule's actual shape rather than cramming a single-field check into `validate()`,
which forces you to `.get()` every field defensively since partial updates
(`PATCH`) may not include all of them.

## Signals

```python
from django.db.models.signals import post_save
from django.dispatch import receiver

@receiver(post_save, sender=Order)
def order_created_handler(sender, instance, created, **kwargs):
    if created:
        send_order_confirmation.delay(instance.id)
        update_inventory.delay(instance.id)
```

Signals are the right tool specifically for cross-app side effects, where the
sending app (`orders`) shouldn't need to import the receiving app (`notifications`,
`inventory`) to stay decoupled. Inside a single app, call the service function
directly — a signal handler for same-app logic makes the call graph invisible to
anyone reading `services.create_order` top to bottom, since the side effect happens
via Django's dispatcher rather than an explicit function call.

## Custom Middleware

```python
import time
import logging

logger = logging.getLogger(__name__)

class RequestTimingMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response  # stored once at server startup

    def __call__(self, request):
        start = time.monotonic()
        response = self.get_response(request)  # calls the next middleware / view
        duration = time.monotonic() - start
        logger.info("%s %s %s %.3fs", request.method, request.path, response.status_code, duration)
        return response
```

Middleware is a chain of decorators around `get_response`: each layer can act before
calling the next one (request-side), after it returns (response-side), or both,
which is exactly the shape needed for cross-cutting concerns like timing, auth, or
request-ID injection without touching every view. `time.monotonic()` rather than
`time.time()` matters here — it's immune to system clock adjustments (NTP sync,
manual changes) that would otherwise occasionally report a negative duration.

## Anti-Patterns

- Business logic embedded in views or serializers instead of `services.py`/`selectors.py` — makes it untestable without spinning up the HTTP layer.
- `Model.objects.all()` on a list endpoint with no pagination — response time and memory scale with table size, not page size.
- Missing `select_related`/`prefetch_related` causing N+1 queries that only show up under real data volume, not in a dev DB with ten rows.
- Signals used for same-app logic, obscuring a call graph that a direct function call would make explicit.
- Secrets (API keys, DB passwords) committed in `settings.py` instead of read from environment variables.
- Raw SQL built with string formatting/concatenation instead of parameterized queries — a direct SQL injection vector.

## Checklist

- [ ] Business logic lives in services/selectors, not views or serializers
- [ ] List queries use `select_related`/`prefetch_related` matched to relationship cardinality
- [ ] Serializers validate with `validate_<field>` for single-field rules, `validate()` for cross-field rules
- [ ] Settings split into base/local/production, secrets from environment variables
- [ ] Migrations reviewed for locking/backward-compatibility before merging
- [ ] Bulk operations used for batch inserts/updates instead of per-row `.save()`
- [ ] Custom middleware follows the `get_response` callable chain, not a subclassed base class
- [ ] Tests cover model constraints, serializer validation, and view permissions
