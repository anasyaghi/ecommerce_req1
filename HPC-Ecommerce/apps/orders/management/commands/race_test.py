"""
Requirement #1 -- proof that the Race Condition is handled.

This command hammers ONE product with many concurrent buyers and shows two
contrasting results, side by side:

  1. UNSAFE path : a naive read-modify-write with no lock. Concurrent threads
     read the same stock, then each writes back (stock - 1), so updates are lost
     and the product is OVERSOLD (final stock goes negative / too many sales).

  2. SAFE path   : the real checkout() service from apps/orders/services.py,
     which uses the configured lock strategy. No overselling: exactly `stock`
     units are sold and the final stock is exactly 0.

Run it inside the stack:
    docker compose run --rm migrate python manage.py race_test
    docker compose run --rm -e LOCK_STRATEGY=optimistic migrate \
        python manage.py race_test
"""

import time
from concurrent.futures import ThreadPoolExecutor

from django.conf import settings
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.db import connection

from apps.catalog.models import Product
from apps.core.concurrency import CapacityExceeded
from apps.orders.services import InsufficientStock, checkout


def _reset_product(initial_stock):
    product, _ = Product.objects.get_or_create(
        name="RACE-TEST-ITEM", defaults={"price": "1.00"}
    )
    Product.objects.filter(pk=product.pk).update(stock=initial_stock, version=0)
    return product.pk


def _unsafe_buy(product_id):
    """Deliberately broken: read, pause, write-back. Loses concurrent updates."""
    try:
        product = Product.objects.get(pk=product_id)
        if product.stock > 0:
            time.sleep(0.005)  # widen the race window so the bug is visible
            product.stock = product.stock - 1
            product.save(update_fields=["stock"])
    finally:
        connection.close()  # each thread gets its own connection; close it


def _safe_buy(user_id, product_id, results, idx):
    """Calls the production checkout() service (which locks correctly)."""
    try:
        user = User.objects.get(pk=user_id)
        # The capacity limiter (#2) may briefly reject under this artificial
        # 300-threads burst; that is orthogonal to the locking correctness we
        # are proving here, so we retry past it.
        while True:
            try:
                checkout(user, {product_id: 1})
                results[idx] = "ok"
                break
            except CapacityExceeded:
                time.sleep(0.02)
    except InsufficientStock:
        results[idx] = "sold_out"
    except Exception as exc:  # noqa: BLE001 - report anything unexpected
        results[idx] = f"err:{exc}"
    finally:
        connection.close()


# Number of buyers hammering the row *at the same time*. Kept below
# PostgreSQL's connection limit (each concurrent thread holds one connection).
# It is more than enough contention to trigger the race on the unsafe path.
_CONCURRENCY = 50


def _run(target, args_list):
    with ThreadPoolExecutor(max_workers=_CONCURRENCY) as pool:
        list(pool.map(lambda a: target(*a), args_list))


class Command(BaseCommand):
    help = "Demonstrate and verify race-condition handling on product stock."

    def add_arguments(self, parser):
        parser.add_argument("--stock", type=int, default=100)
        parser.add_argument("--buyers", type=int, default=300)

    def handle(self, *args, **options):
        initial = options["stock"]
        buyers = options["buyers"]
        user, _ = User.objects.get_or_create(username="demo")

        self.stdout.write(
            f"\nConcurrent buyers: {buyers} | initial stock: {initial} "
            f"| each buys 1 unit\n"
        )

        # ---------------- UNSAFE ----------------
        # With `buyers` >= `initial` and no lock, the correct final stock is 0.
        # Lost updates leave it ABOVE 0: that gap is stock handed to customers
        # but never deducted -> overselling / data corruption.
        pid = _reset_product(initial)
        _run(_unsafe_buy, [(pid,) for _ in range(buyers)])
        unsafe_final = Product.objects.get(pk=pid).stock
        self.stdout.write(self.style.WARNING(
            f"[UNSAFE no-lock]  final stock = {unsafe_final}  "
            f"(should be 0) -> {unsafe_final} updates LOST to the race condition"
        ))

        # ---------------- SAFE ----------------
        pid = _reset_product(initial)
        results = [None] * buyers
        _run(_safe_buy, [(user.pk, pid, results, i) for i in range(buyers)])
        safe_final = Product.objects.get(pk=pid).stock
        ok = results.count("ok")
        sold_out = results.count("sold_out")
        self.stdout.write(self.style.SUCCESS(
            f"[SAFE lock={settings.LOCK_STRATEGY}]  "
            f"final stock = {safe_final} | successful orders = {ok} | "
            f"rejected (sold out) = {sold_out}"
        ))

        # ---------------- Assertions ----------------
        assert safe_final >= 0, "BUG: stock went negative!"
        assert safe_final == initial - ok, "BUG: stock != initial - sold!"
        assert ok == min(initial, buyers), "BUG: wrong number of sales!"
        self.stdout.write(self.style.SUCCESS(
            "\nPASS: no overselling. stock never negative, "
            "sold == min(initial, buyers), stock == initial - sold.\n"
        ))
