"""
Idempotent demo-data seeder. Run automatically by the migrate container.

Creates:
  * a demo user (demo / demo12345) used by the stress test and manual testing
  * a handful of products, including one high-stock product the race-condition
    test and the stress test hammer concurrently.
"""

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand

from apps.catalog.models import Product


class Command(BaseCommand):
    help = "Seed demo user and products (idempotent)."

    def handle(self, *args, **options):
        user, created = User.objects.get_or_create(
            username="demo", defaults={"email": "demo@example.com"}
        )
        if created:
            user.set_password("demo12345")
            user.save()
            self.stdout.write("Created demo user (demo / demo12345).")

        products = [
            {"name": "Wireless Mouse", "price": "25.00", "stock": 10000},
            {"name": "Mechanical Keyboard", "price": "80.00", "stock": 5000},
            {"name": "USB-C Cable", "price": "9.50", "stock": 20000},
            {"name": "1080p Webcam", "price": "45.00", "stock": 3000},
            {"name": "Laptop Stand", "price": "30.00", "stock": 4000},
        ]
        for p in products:
            obj, created = Product.objects.get_or_create(
                name=p["name"], defaults={"price": p["price"], "stock": p["stock"]}
            )
            if created:
                self.stdout.write(f"Created product: {obj.name}")

        self.stdout.write(self.style.SUCCESS("Seed complete."))
