# High-Performance E-Commerce Backend
## مشروع البرمجة المتوازية — المتطلبات 1 إلى 5

---

## المتطلبات المُطبَّقة

| # | المتطلب | الملف الرئيسي | التقنية |
|---|---------|--------------|---------|
| 1 | حماية البيانات من التضارب | `apps/inventory/services.py` | `select_for_update()` |
| 2 | إدارة الموارد الحاسوبية | `ecommerce/settings.py` + `nginx.conf` | Gunicorn workers + CONN_MAX_AGE |
| 3 | المعالجة غير المتزامنة | `apps/orders/tasks.py` | Celery + Redis |
| 4 | معالجة البيانات على دفعات | `apps/orders/tasks.py` → `daily_sales_batch` | Celery Beat + Chunks |
| 5 | توزيع الأحمال | `nginx.conf` | Nginx least_conn |

---

## تشغيل المشروع

### 1 — تثبيت Docker Desktop
https://www.docker.com/products/docker-desktop

### 2 — تثبيت الـ packages
```bash
pip install -r requirements.txt
```

### 3 — تشغيل PostgreSQL و Redis
```bash
docker-compose up -d
```

### 4 — إعداد قاعدة البيانات
```bash
python manage.py makemigrations users products inventory orders
python manage.py migrate
python manage.py createsuperuser
```

### 5 — تشغيل الخدمات (3 terminals)
```bash
# Terminal 1: Django
python manage.py runserver

# Terminal 2: Celery Worker (المتطلب #3 و #4)
celery -A ecommerce worker --loglevel=info

# Terminal 3: Celery Beat (المتطلب #4 - Batch Schedule)
celery -A ecommerce beat --loglevel=info
```

---

## اختبار كل متطلب

### المتطلب #1 — Race Condition
```bash
python scripts/test_race_condition.py
```

### المتطلب #3 — Async Queue
بعد أي checkout، شوف terminal الـ Celery Worker — ستظهر:
```
[ASYNC][INVOICE] Generated: INV-000001
[ASYNC][NOTIFICATION] → user@test.com
```

### المتطلب #4 — Batch Processing (يدوي)
```bash
celery -A ecommerce call apps.orders.tasks.daily_sales_batch
```

### المتطلب #5 — Load Distribution
```bash
bash scripts/run_gunicorn_instances.sh
# ثم شغّل nginx بـ: nginx -c $(pwd)/nginx.conf
```
