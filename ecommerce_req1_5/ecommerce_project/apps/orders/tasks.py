"""
Celery Tasks
============

المتطلب #3 — المعالجة غير المتزامنة (Asynchronous Queues):
  generate_invoice_task  : تُولّد الفاتورة في الخلفية بعد الطلب
  send_notification_task : تُرسل إشعار البريد/SMS في الخلفية

المتطلب #4 — معالجة البيانات الضخمة على دفعات (Batch Processing):
  daily_sales_batch : تجرد المبيعات اليومية على chunks
                      تعمل كل يوم الساعة 2 صباحاً (Celery Beat)

كيف تعمل الـ Queue:
  1. الـ API يستدعي task.delay(order_id)   ← يُرسل رسالة لـ Redis
  2. يُرجع response للمستخدم فوراً         ← لا انتظار
  3. Celery Worker يستقبل الرسالة ويُنفّذ الـ task في الخلفية
"""
import logging
from celery import shared_task
from django.utils import timezone

logger = logging.getLogger(__name__)


# ─── المتطلب #3: Async Queue Tasks ────────────────────────────────────────────

@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def generate_invoice_task(self, order_id: int):
    """
    ASYNC TASK — توليد الفاتورة في الخلفية.
    تُنفَّذ بواسطة Celery Worker منفصل عن الـ web server.
    في حالة الفشل: تُعيد المحاولة 3 مرات كل 60 ثانية.
    """
    try:
        from .models import Order
        order = Order.objects.prefetch_related('items__product').get(id=order_id)

        invoice = {
            'invoice_number': f"INV-{order.id:06d}",
            'order_id':       order.id,
            'user_email':     order.user.email,
            'total':          str(order.total_amount),
            'payment_id':     order.payment_id,
            'items': [
                {
                    'product':   item.product.name,
                    'quantity':  item.quantity,
                    'unit_price': str(item.unit_price),
                    'subtotal':  str(item.subtotal),
                }
                for item in order.items.all()
            ],
            'generated_at': timezone.now().isoformat(),
        }

        logger.info(f"[ASYNC][INVOICE] Generated: {invoice['invoice_number']} for Order #{order_id}")
        return {'status': 'success', 'invoice_number': invoice['invoice_number']}

    except Exception as exc:
        logger.error(f"[ASYNC][INVOICE] Failed for Order #{order_id}: {exc}")
        raise self.retry(exc=exc)


@shared_task(bind=True, max_retries=3, default_retry_delay=30)
def send_notification_task(self, order_id: int):
    """
    ASYNC TASK — إرسال إشعار للمستخدم.
    تُنفَّذ في الخلفية — المستخدم يحصل على response فوري بدون انتظار.
    """
    try:
        from .models import Order
        order = Order.objects.select_related('user').get(id=order_id)

        # محاكاة إرسال إيميل/SMS
        logger.info(
            f"[ASYNC][NOTIFICATION] → {order.user.email} | "
            f"Order #{order_id} | Total: {order.total_amount}"
        )
        return {'status': 'sent', 'recipient': order.user.email}

    except Exception as exc:
        logger.error(f"[ASYNC][NOTIFICATION] Failed for Order #{order_id}: {exc}")
        raise self.retry(exc=exc)


# ─── المتطلب #4: Batch Processing ─────────────────────────────────────────────

@shared_task
def daily_sales_batch():
    """
    BATCH PROCESSING — جرد المبيعات اليومية.

    لماذا Chunks بدل تحميل كل البيانات دفعة واحدة؟
    ────────────────────────────────────────────────
    لو عندنا 100,000 طلب يومياً:
    - بدون chunks: نحمّل 100,000 سطر في الذاكرة دفعة واحدة
      ← RAM مفرط ← احتمال crash
    - مع chunks (100 في كل مرة): نحمّل 100 سطر فقط في الذاكرة
      ← ثابت وآمن بغض النظر عن حجم البيانات

    يعمل كل يوم الساعة 2 صباحاً (Celery Beat في settings.py)
    """
    from .models import Order

    today        = timezone.now().date()
    CHUNK_SIZE   = 100
    total_revenue = 0
    total_orders  = 0
    offset        = 0

    logger.info(f"[BATCH] بدء جرد مبيعات يوم {today}")

    while True:
        # SYNC POINT: نجلب CHUNK_SIZE طلب فقط في كل iteration
        chunk = list(
            Order.objects.filter(
                status='paid',
                paid_at__date=today
            )[offset: offset + CHUNK_SIZE]
        )

        if not chunk:
            break  # لا يوجد المزيد — انتهى الجرد

        chunk_revenue  = sum(order.total_amount for order in chunk)
        total_revenue += chunk_revenue
        total_orders  += len(chunk)

        logger.info(
            f"[BATCH] Chunk {offset}–{offset + len(chunk)}: "
            f"{len(chunk)} طلب، إيراد: {chunk_revenue}"
        )

        offset += CHUNK_SIZE

    logger.info(f"[BATCH] انتهى الجرد: {total_orders} طلب، إجمالي إيراد: {total_revenue}")

    return {
        'date':          str(today),
        'total_orders':  total_orders,
        'total_revenue': str(total_revenue),
    }
