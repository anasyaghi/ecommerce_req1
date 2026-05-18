#!/bin/bash
# ─── المتطلب #5: تشغيل 3 instances من Gunicorn ───────────────────────────────
# كل instance يعمل على port مختلف
# Nginx يوزع الطلبات عليهم بـ least_conn

echo "Starting 3 Gunicorn instances..."

# المتطلب #2: Resource Management
# workers=4: عدد العمليات المتوازية لكل instance
# timeout=30: يقتل الـ worker إذا استغرق أكثر من 30 ثانية
# max-requests=1000: يُعيد تشغيل الـ worker بعد 1000 طلب لمنع memory leaks

gunicorn ecommerce.wsgi:application \
  --bind 127.0.0.1:8001 \
  --workers 4 \
  --timeout 30 \
  --max-requests 1000 \
  --max-requests-jitter 100 \
  --daemon \
  --pid /tmp/gunicorn_8001.pid \
  --log-file /tmp/gunicorn_8001.log

gunicorn ecommerce.wsgi:application \
  --bind 127.0.0.1:8002 \
  --workers 4 \
  --timeout 30 \
  --max-requests 1000 \
  --max-requests-jitter 100 \
  --daemon \
  --pid /tmp/gunicorn_8002.pid \
  --log-file /tmp/gunicorn_8002.log

gunicorn ecommerce.wsgi:application \
  --bind 127.0.0.1:8003 \
  --workers 4 \
  --timeout 30 \
  --max-requests 1000 \
  --max-requests-jitter 100 \
  --daemon \
  --pid /tmp/gunicorn_8003.pid \
  --log-file /tmp/gunicorn_8003.log

echo "✅ 3 Gunicorn instances running on ports 8001, 8002, 8003"
echo "   Total workers: 12 (4 per instance)"
echo "   Now start Nginx to distribute load between them"
