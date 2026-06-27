"""
Checkout service -- the concurrency-critical core of the project.

A single checkout is a *compound* operation: reserve stock for every item +
create the order + create the order items + "take payment". The following
non-functional requirements all meet here:

  #1 Concurrent Access & Data Integrity : many users buy the same product at the
                                          same time without overselling.
  #7 Concurrency Control                : pessimistic (SELECT ... FOR UPDATE) or
                                          optimistic (version compare-and-set),
                                          selectable via settings.LOCK_STRATEGY.
  #8 Transaction Integrity (ACID)       : the whole compound operation runs in
                                          one transaction.atomic() -- it either
                                          fully succeeds or fully rolls back.
  #2 Resource Management                : @limit_concurrency caps how many
                                          checkouts run in parallel per worker.
  #3 Asynchronous Queues                : invoice + notification are handed off
                                          to Celery via transaction.on_commit.

SYNCHRONISATION POINTS are flagged inline with `# >>> SYNC POINT`.
"""

from decimal import Decimal

from django.conf import settings
from django.db import transaction
from django.db.models import F

from apps.catalog.cache import invalidate_product
from apps.catalog.models import Product
from apps.core.aop import measure
from apps.core.concurrency import CapacityExceeded, limit_concurrency


class InsufficientStock(Exception):
    def __init__(self, product_id):
        self.product_id = product_id
        super().__init__(f"Insufficient stock for product {product_id}")


# Max attempts for the optimistic strategy before giving up on a contended row.
_OPTIMISTIC_MAX_RETRIES = 100


def _apply_stock_pessimistic(items):
    """
    Pessimistic locking. SELECT ... FOR UPDATE takes a row-level write lock, so
    any *other* transaction that tries to lock the same product row blocks until
    we commit. While we hold the lock no one else can read-modify-write the same
    stock, which is what eliminates the race condition.
    """
    priced = []
    # Lock rows in a deterministic order (by id) to avoid deadlocks between
    # concurrent checkouts that touch the same set of products.
    for product_id, qty in sorted(items.items()):
        # >>> SYNC POINT: row-level lock acquired here; released at commit.
        product = Product.objects.select_for_update().get(pk=product_id)
        if product.stock < qty:
            raise InsufficientStock(product_id)
        product.stock -= qty
        product.version += 1
        product.save(update_fields=["stock", "version"])
        priced.append((product, qty))
    return priced


def _apply_stock_optimistic(items):
    """
    Optimistic locking. We read the row's version, then issue a conditional
    UPDATE ... WHERE id=? AND version=?. If another transaction changed the row
    in between, the version no longer matches, the UPDATE affects 0 rows, and we
    re-read and retry. No row is held locked between read and write.
    """
    priced = []
    for product_id, qty in sorted(items.items()):
        for _attempt in range(_OPTIMISTIC_MAX_RETRIES):
            product = Product.objects.get(pk=product_id)
            if product.stock < qty:
                raise InsufficientStock(product_id)
            # >>> SYNC POINT: compare-and-set. The WHERE version=... is the
            # guard that makes this update safe under concurrency.
            updated = Product.objects.filter(
                pk=product_id, version=product.version
            ).update(stock=F("stock") - qty, version=F("version") + 1)
            if updated == 1:
                product.stock -= qty  # reflect the change on the in-memory copy
                priced.append((product, qty))
                break
        else:
            # Lost the compare-and-set race too many times. This is transient
            # CONTENTION, not a real sell-out (stock still remained on the last
            # read), so raise a retryable signal (-> HTTP 503) instead of a
            # misleading "out of stock".
            raise CapacityExceeded(
                f"product {product_id} is too contended right now, please retry"
            )
    return priced


@measure("orders.checkout")
@limit_concurrency("checkout", settings.MAX_CONCURRENT_CHECKOUTS)
def checkout(user, items):
    """
    Execute a checkout.

    `items` is a dict {product_id: quantity}. Returns the created Order.
    Raises InsufficientStock on stock problems, CapacityExceeded if the system
    is at its concurrency limit.
    """
    from .models import Order, OrderItem

    if not items:
        raise ValueError("Cannot checkout an empty cart.")

    use_optimistic = settings.LOCK_STRATEGY == "optimistic"

    # >>> SYNC POINT: transaction boundary. Everything inside is atomic -- all of
    # it commits together or none of it does (ACID, requirement #8).
    with transaction.atomic():
        if use_optimistic:
            priced = _apply_stock_optimistic(items)
        else:
            priced = _apply_stock_pessimistic(items)

        total = sum(p.price * Decimal(qty) for p, qty in priced)

        # "Payment": in a real system this would call a payment gateway. It lives
        # inside the same transaction so a payment failure would roll back the
        # stock decrement too. Here it always succeeds.
        order = Order.objects.create(user=user, total=total, status=Order.PAID)
        OrderItem.objects.bulk_create(
            [
                OrderItem(order=order, product=p, quantity=qty, unit_price=p.price)
                for p, qty in priced
            ]
        )

        # Requirement #3 (Async Queues): the user should NOT wait for the invoice
        # or the notification. We enqueue them only after the transaction commits
        # so a task never references an order that got rolled back.
        order_id = order.id
        product_ids = [p.id for p, _ in priced]

        def _enqueue_async():
            from .tasks import generate_invoice, send_notification

            generate_invoice.delay(order_id)
            send_notification.delay(order_id)
            # Requirement #6: stock changed -> drop the affected cache entries.
            for pid in product_ids:
                invalidate_product(pid)

        transaction.on_commit(_enqueue_async)

    return order
