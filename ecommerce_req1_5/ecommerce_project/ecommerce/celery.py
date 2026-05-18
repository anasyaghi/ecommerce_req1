"""
Celery Configuration
====================
يُشغّل الـ Async Queues والـ Batch Processing.
يستخدم Redis كـ message broker.

المتطلب #3: المعالجة غير المتزامنة (Asynchronous Queues)
المتطلب #4: معالجة البيانات الضخمة على دفعات (Batch Processing)
"""
import os
from celery import Celery

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'ecommerce.settings')

app = Celery('ecommerce')
app.config_from_object('django.conf:settings', namespace='CELERY')
app.autodiscover_tasks()
