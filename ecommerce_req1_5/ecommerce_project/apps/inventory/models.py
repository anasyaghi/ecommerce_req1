from django.db import models
from apps.products.models import Product

class Inventory(models.Model):
    """
    ─── المتطلب #1: حماية البيانات من التضارب ───────────────────────────────
    SYNC POINT: حقل quantity هو المورد المشترك.
    عدة مستخدمين قد يحاولون تخفيضه في نفس اللحظة.
    الحماية تتم في inventory/services.py بـ select_for_update().
    """
    product      = models.OneToOneField(Product, on_delete=models.CASCADE, related_name='inventory')
    quantity     = models.PositiveIntegerField(default=0)
    last_updated = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'inventory'

    def __str__(self):
        return f"{self.product.name}: {self.quantity} units"

    def is_available(self, qty=1):
        return self.quantity >= qty
