"""
Celery application.

Celery provides two of the non-functional requirements:

  * Requirement #3 (Asynchronous Queues): tasks that the user does not need to
    wait for (invoice generation, notifications) run on a worker, off the
    request path.
  * Requirement #4 (Batch Processing): a periodic background job (scheduled by
    Celery beat) takes inventory of the day's sales in chunks.
"""

import os

from celery import Celery
from celery.schedules import crontab

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

app = Celery("hpc_ecommerce")

# All settings prefixed with CELERY_ in Django settings are read here.
app.config_from_object("django.conf:settings", namespace="CELERY")

# Auto-discover tasks.py in every installed app.
app.autodiscover_tasks()

# Requirement #4: run the daily-sales batch job every day at 00:00 UTC.
app.conf.beat_schedule = {
    "daily-sales-inventory": {
        "task": "apps.orders.tasks.process_daily_sales",
        "schedule": crontab(hour=0, minute=0),
    },
}
