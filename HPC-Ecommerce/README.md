# محرك المعالجة عالي الأداء لنظام التجارة الإلكترونية
### High-Performance E-Commerce Backend Engine

مشروع مادة البرمجة المتوازية — الفصل الدراسي 2026.
التقنية المستخدمة: **Django + PostgreSQL + Redis + Celery + nginx** عبر **Docker Compose**.

التركيز على المتطلبات غير الوظيفية (الأداء، التزامن، حماية البيانات)، أما
الوظائف الأساسية (تسجيل، عرض منتجات، سلة، شراء/دفع، مخزون) فهي الحد الأدنى
الكافي لتطبيق تلك المتطلبات.

---

## المتطلبات المسبقة
- **Docker Desktop** يعمل (يتضمن Docker Compose).

## التشغيل (أمر واحد)
```bash
docker compose up --build
```
هذا يبني الصور ويشغّل: قاعدة البيانات، Redis، تطبيق الترحيل (migrate+seed)،
خادمي التطبيق web1/web2، nginx، عامل Celery، ومجدول Celery beat.

بعد أن تستقر الخدمات، الواجهة متاحة عبر موزّع الأحمال على:
```
http://localhost:8080
```

بيانات مستخدم تجريبي تُنشأ تلقائيًا: **demo / demo12345**

---

## نقاط الوصول (API)
| الغرض | الطريقة والمسار |
|------|------------------|
| فحص الحياة | `GET /health/` |
| تسجيل مستخدم | `POST /api/accounts/register/` — `{username, email, password}` |
| قائمة المنتجات (مع كاش) | `GET /api/catalog/products/` |
| قائمة المنتجات (بدون كاش) | `GET /api/catalog/products/?nocache=1` |
| تفاصيل منتج | `GET /api/catalog/products/<id>/` |
| إحصاءات الأداء (AOP) | `GET /api/catalog/perf-stats/` |
| السلة (عرض/إضافة) | `GET\|POST /api/orders/cart/` — `{product_id, quantity}` |
| إتمام الشراء | `POST /api/orders/checkout/` |
| تشغيل المهمة المجمّعة يدويًا | `POST /api/orders/run-daily-batch/` |
| لوحة الإدارة | `GET /admin/` |

> نقاط النهاية التي تتطلب مستخدمًا تقبل **Basic Auth** (demo / demo12345).

أمثلة سريعة (PowerShell/bash مع curl):
```bash
# تسجيل مستخدم
curl -X POST http://localhost:8080/api/accounts/register/ \
  -H "Content-Type: application/json" \
  -d '{"username":"ali","email":"a@a.com","password":"pass123"}'

# شراء عنصرين من المنتج رقم 1
curl -X POST http://localhost:8080/api/orders/checkout/ \
  -u demo:demo12345 -H "Content-Type: application/json" \
  -d '{"items":[{"product_id":1,"quantity":2}]}'

# إثبات توزيع الأحمال: راقب ترويسة X-Served-By تتبدّل بين web1 و web2
curl -i http://localhost:8080/api/catalog/products/ | grep -i x-served-by
```

---

## إثبات المتطلبات (Verification)

### المتطلب #1 و #7 — Race Condition + الأقفال
```bash
# قفل متشائم (افتراضي): يثبت عدم البيع الزائد
docker compose run --rm migrate python manage.py race_test

# قفل متفائل (نفس النتيجة باستراتيجية مختلفة)
docker compose run --rm -e LOCK_STRATEGY=optimistic migrate python manage.py race_test
```
يطبع النتيجة لمسار غير آمن (يحدث فيه فقدان تحديثات) مقابل المسار الآمن
(لا بيع زائد، المخزون لا يصبح سالبًا، المبيعات = min(المخزون, المشترين)).

### المتطلب #10 — القياس قبل/بعد التخزين المؤقت
```bash
python scripts/benchmark.py        # من جهاز المضيف بينما الحزمة تعمل
```
انظر النتائج المسجّلة في `docs/BENCHMARK_REPORT.md`.

### المتطلب #9 — اختبار الضغط (100 مستخدم متزامن)
```bash
docker compose run --rm --no-deps web1 \
  locust -f scripts/locustfile.py --headless -u 100 -r 20 -t 60s --host http://nginx:80
```
انظر النتائج المسجّلة في `docs/STRESS_TEST_REPORT.md`.

### المتطلب #4 — المهمة المجمّعة (Batch)
تُجدول تلقائيًا يوميًا (Celery beat). لتشغيلها يدويًا للعرض:
```bash
curl -X POST http://localhost:8080/api/orders/run-daily-batch/ -u demo:demo12345
# راقب سجل العامل:
docker compose logs -f worker
```

### المتطلب #3 — الطوابير غير المتزامنة
بعد كل عملية شراء يُسلَّم إصدار الفاتورة والإشعار إلى Celery — راقبهما في
`docker compose logs -f worker`.

### المتطلبات #2 و #5 و #6
- **#2** تحديد التزامن: `--workers`/`--threads`/`--concurrency` في `docker-compose.yml` +
  سيمافور الشراء في `apps/core/concurrency.py` (يردّ 503 عند تجاوز السعة).
- **#5** توزيع الأحمال: nginx + ترويسة `X-Served-By`.
- **#6** التخزين المؤقت: ترويسة `X-Cache: HIT/MISS` على استجابات المنتجات.

---

## الإيقاف
```bash
docker compose down        # إيقاف
docker compose down -v      # إيقاف + حذف بيانات قاعدة البيانات
```

## التوثيق
- `docs/ARCHITECTURE.md` — التصميم المعماري + شرح تطبيق AOP (المطلوب a).
- `docs/BENCHMARK_REPORT.md` — تقرير القياس وتحديد الاختناق (المطلب #10).
- `docs/STRESS_TEST_REPORT.md` — تقرير اختبار الضغط (المطلب #9).
