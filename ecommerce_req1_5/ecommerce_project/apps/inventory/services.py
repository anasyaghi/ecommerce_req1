"""
Inventory Services — Concurrent Access & Data Integrity
========================================================

المتطلب #1: حماية البيانات المشتركة من التضارب

المشكلة (Race Condition):
  مستخدم A يقرأ quantity=1 ← ينوي الشراء
  مستخدم B يقرأ quantity=1 ← ينوي الشراء  (في نفس اللحظة)
  A يحفظ quantity=0  ✓
  B يحفظ quantity=0  ✗ (كان يجب أن يُرفض — نفد المخزون)
  النتيجة: بيعت قطعة واحدة مرتين!

الحل — Pessimistic Locking بـ SELECT FOR UPDATE:
  PostgreSQL يقفل السطر عند قراءته.
  B ينتظر حتى A ينهي ← ثم يقرأ quantity=0 ← يُرفض بشكل صحيح.

SYNC POINT: السطر الذي يحتوي select_for_update()
"""
from django.db import transaction
from .models import Inventory


class InsufficientStockError(Exception):
    """رُمي عندما الكمية المطلوبة أكثر من المتوفر"""
    pass


def reserve_stock(product_id: int, quantity: int) -> Inventory:
    """
    تخفيض المخزون بشكل آمن تحت الوصول المتزامن.

    المتطلب #1: Pessimistic Locking
    ─────────────────────────────────
    select_for_update() = SELECT ... FOR UPDATE في SQL
    يقفل السطر على مستوى PostgreSQL حتى تنتهي الـ transaction.
    أي transaction أخرى تحاول تعديل نفس السطر ستنتظر.

    المتطلب #8 (ACID): transaction.atomic() يضمن:
    - Atomicity:   إما يتم كل شيء أو لا شيء
    - Consistency: لا تُحفظ بيانات غير صالحة
    - Isolation:   الـ transactions لا ترى بعضها أثناء التنفيذ
    - Durability:  بعد النجاح البيانات محفوظة بشكل دائم
    """
    with transaction.atomic():

        # ══ SYNC POINT ══════════════════════════════════════════
        # SELECT FOR UPDATE: يقفل هذا السطر في PostgreSQL
        # لا يمكن لأي transaction أخرى تعديله حتى ننتهي
        # ════════════════════════════════════════════════════════
        inventory = Inventory.objects.select_for_update().get(product_id=product_id)

        if not inventory.is_available(quantity):
            raise InsufficientStockError(
                f"الكمية المتوفرة: {inventory.quantity}، الكمية المطلوبة: {quantity}"
            )

        inventory.quantity -= quantity
        inventory.save(update_fields=['quantity', 'last_updated'])

    return inventory
