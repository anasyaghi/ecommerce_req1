"""
Order Services
==============

يطبق هذا الملف 3 متطلبات غير وظيفية في عملية واحدة:

المتطلب #1 — حماية البيانات من التضارب:
  select_for_update() على المخزون يمنع بيع نفس القطعة مرتين.

المتطلب #3 — المعالجة غير المتزامنة:
  generate_invoice_task.delay() و send_notification_task.delay()
  تُرسل للـ Celery Queue — لا تُبطئ استجابة المستخدم.
"""
import uuid
from django.db import transaction
from django.utils import timezone

from apps.inventory.models import Inventory
from apps.inventory.services import InsufficientStockError
from .models import Order, OrderItem, Cart


def place_order(user) -> Order:
    """
    إتمام الطلب — يجمع المتطلبات #1 و #3.

    الخطوات داخل transaction.atomic():
    1. قراءة السلة
    2. قفل المخزون (select_for_update) ← المتطلب #1
    3. تحديث الكميات
    4. إنشاء الطلب وعناصره
    5. تسجيل الدفع ومسح السلة

    بعد نجاح الـ transaction:
    6. إطلاق مهام Celery في الخلفية ← المتطلب #3
    """
    try:
        cart = Cart.objects.prefetch_related('items__product').get(user=user)
    except Cart.DoesNotExist:
        raise ValueError("السلة فارغة")

    cart_items = list(cart.items.all())
    if not cart_items:
        raise ValueError("السلة فارغة")

    # ══ SYNC POINT: transaction.atomic() ════════════════════════
    # كل العمليات التالية تنجح معاً أو تفشل معاً (ACID)
    # ════════════════════════════════════════════════════════════
    with transaction.atomic():

        order = Order.objects.create(user=user, status='pending')

        product_ids = [item.product_id for item in cart_items]

        # ══ SYNC POINT: select_for_update() ═════════════════════
        # المتطلب #1: يقفل صفوف المخزون — لا يمكن لـ transaction
        # أخرى تعديلها حتى تنتهي هذه العملية
        # ════════════════════════════════════════════════════════
        inventories = {
            inv.product_id: inv
            for inv in Inventory.objects.select_for_update().filter(product_id__in=product_ids)
        }

        order_items = []
        total = 0

        for cart_item in cart_items:
            inv = inventories.get(cart_item.product_id)
            if not inv:
                raise InsufficientStockError(f"لا يوجد مخزون: {cart_item.product.name}")
            if not inv.is_available(cart_item.quantity):
                raise InsufficientStockError(
                    f"الكمية المتوفرة من '{cart_item.product.name}': {inv.quantity}، طُلب: {cart_item.quantity}"
                )
            inv.quantity -= cart_item.quantity
            inv.save(update_fields=['quantity', 'last_updated'])

            order_items.append(OrderItem(
                order=order,
                product=cart_item.product,
                quantity=cart_item.quantity,
                unit_price=cart_item.product.price,
            ))
            total += cart_item.product.price * cart_item.quantity

        OrderItem.objects.bulk_create(order_items)

        order.total_amount = total
        order.status       = 'paid'
        order.payment_id   = f"PAY-{uuid.uuid4().hex[:12].upper()}"
        order.paid_at      = timezone.now()
        order.save()

        cart.items.all().delete()

    # ══ خارج الـ transaction: Async Tasks ═══════════════════════
    # المتطلب #3: نُرسل المهام لـ Celery Queue
    # المستخدم لا ينتظر الفواتير أو الإشعارات
    # ════════════════════════════════════════════════════════════
    from .tasks import generate_invoice_task, send_notification_task
    generate_invoice_task.delay(order.id)
    send_notification_task.delay(order.id)

    return order
