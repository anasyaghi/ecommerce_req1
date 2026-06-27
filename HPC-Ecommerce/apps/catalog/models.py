from django.db import models


class Product(models.Model):
    name = models.CharField(max_length=200)
    price = models.DecimalField(max_digits=10, decimal_places=2)

    # "stock" is the sensitive shared resource that many users may try to buy at
    # the same time -> protected against race conditions in apps/orders/services.
    stock = models.PositiveIntegerField(default=0)

    # Requirement #7 (Optimistic Locking): a row's version is bumped on every
    # stock change. An optimistic update only succeeds if the version it read is
    # still the current one (compare-and-set), otherwise it retries.
    version = models.PositiveIntegerField(default=0)

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.name} (stock={self.stock})"
