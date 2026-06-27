"""
Background tasks run by the Celery worker (off the request path).

  * generate_invoice / send_notification -> Requirement #3 (Asynchronous Queues)
  * process_daily_sales                  -> Requirement #4 (Batch Processing)
"""

import datetime
import logging
import time
from decimal import Decimal

from celery import shared_task
from django.conf import settings
from django.utils import timezone

logger = logging.getLogger("performance")


@shared_task
def generate_invoice(order_id):
    """Pretend to render + store a PDF invoice. The user never waits for this."""
    time.sleep(0.5)  # simulate the cost of building a document
    logger.info("Invoice generated for order %s", order_id)
    return {"order_id": order_id, "invoice": "generated"}


@shared_task
def send_notification(order_id):
    """Pretend to send an email/SMS confirmation. Also off the request path."""
    time.sleep(0.3)  # simulate the cost of an external call
    logger.info("Notification sent for order %s", order_id)
    return {"order_id": order_id, "notification": "sent"}


@shared_task
def process_daily_sales(target_date=None):
    """
    Requirement #4 -- daily sales inventory as a Batch Processing job.

    Aggregates every paid order item of the day into one DailySalesReport row
    per product. The order items are walked in fixed-size CHUNKS (keyset
    pagination by id) so memory stays flat no matter how many sales there were
    -- that chunking is the whole point of batch processing.
    """
    from .models import DailySalesReport, Order, OrderItem

    # Resolve the day to aggregate.
    #  - explicit target_date (passed as an ISO string by the manual trigger):
    #    aggregate exactly that day.
    #  - no argument (the beat schedule fires at 00:00): aggregate the day that
    #    JUST ENDED (yesterday), not the brand-new empty day.
    if target_date:
        day = (
            datetime.date.fromisoformat(target_date)
            if isinstance(target_date, str)
            else target_date
        )
    else:
        day = timezone.now().date() - datetime.timedelta(days=1)

    chunk_size = settings.BATCH_CHUNK_SIZE

    base = (
        OrderItem.objects.filter(
            order__status=Order.PAID, order__created_at__date=day
        )
        .order_by("id")
    )

    totals = {}  # product_id -> [quantity, revenue]
    last_id = 0
    processed = 0

    while True:
        # Fetch the next chunk only. Never load the whole day into memory.
        chunk = list(base.filter(id__gt=last_id)[:chunk_size])
        if not chunk:
            break
        for item in chunk:
            agg = totals.setdefault(item.product_id, [0, Decimal("0")])
            agg[0] += item.quantity
            agg[1] += item.unit_price * item.quantity
        last_id = chunk[-1].id
        processed += len(chunk)
        logger.info("Batch: processed %s order items so far ...", processed)

    for product_id, (qty, revenue) in totals.items():
        DailySalesReport.objects.update_or_create(
            date=day,
            product_id=product_id,
            defaults={"total_quantity": qty, "total_revenue": revenue},
        )

    result = {
        "date": str(day),
        "processed_items": processed,
        "products": len(totals),
        "chunk_size": chunk_size,
    }
    logger.info("Daily sales batch complete: %s", result)
    return result
