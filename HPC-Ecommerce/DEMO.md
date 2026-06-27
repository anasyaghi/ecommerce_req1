# ورقة العرض الكاملة أمام المعيد (Demo Cheat-Sheet)

> افتح هذا الملف وقت المقابلة وانسخ منه الأوامر بالترتيب.
> كل الأوامر مكتوبة لـ **PowerShell** على Windows.
> الواجهة: http://localhost:8080 — مستخدم: `demo` / `demo12345` — admin: `admin` / `admin12345`

---

## 0) تحضير قبل المقابلة (مرة وحدة)
```powershell
cd "C:\Users\Obada Sh\Downloads\Telegram Desktop\e-commerce\HPC-Ecommerce"
docker compose up -d --build
docker compose ps
```
✅ المتوقّع: كل الخدمات `Up` (db, redis, web1, web2, nginx, worker, beat).

> **مهم:** دائماً استخدم `docker compose up` لتشغيل كل شي مع بعض (هيك nginx يتعرّف على الخوادم صح). جهّز متصفّح مفتوح على `/admin/` وعلى `/api/catalog/products/`.

---

## 1) النظام شغّال + المعمارية (المتطلب #5 بنية)
```powershell
docker compose ps
```
> **قول:** «خادمين تطبيق web1 و web2، موزّع أحمال nginx، قاعدة Postgres، كاش Redis، وعامل Celery ومجدول beat.»

---

## 2) توزيع الأحمال (#5)
```powershell
1..8 | ForEach-Object { curl.exe -s -D - -o $null http://localhost:8080/api/catalog/products/ | Select-String "X-Served-By" }
```
✅ المتوقّع: يتناوب `web1, web2, web1, web2...`
> **قول:** «كل طلب يروح لخادم مختلف بالتناوب (round-robin). الخوادم عديمة الحالة فأي خادم يخدم أي طلب.»

---

## 3) التخزين المؤقت — Redis (#6)
```powershell
curl.exe -s -D - -o $null "http://localhost:8080/api/catalog/products/?nocache=1" | Select-String "X-Cache"
curl.exe -s -D - -o $null "http://localhost:8080/api/catalog/products/" | Select-String "X-Cache"
```
✅ المتوقّع: الأول `BYPASS` (من القاعدة)، والثاني `HIT` (من Redis).
> **قول:** «القراءات المتكرّرة تُخدَم من Redis بدل ضرب قاعدة البيانات كل مرة.»

---

## 4) ⭐ Race Condition + الأقفال + ACID (#1، #7، #8) — أهم إثبات
```powershell
docker compose run --rm migrate python manage.py race_test
```
✅ المتوقّع:
- `[UNSAFE no-lock] final stock = ~78 (should be 0)` → فقدان تحديثات.
- `[SAFE lock=pessimistic] final stock = 0 | successful orders = 100 | rejected = 200`
- `PASS: no overselling`

ولإظهار دعم الاستراتيجية الثانية (قفل متفائل):
```powershell
docker compose run --rm -e LOCK_STRATEGY=optimistic migrate python manage.py race_test
```
> **قول:** «300 مشترٍ متزامن على مخزون 100. بلا قفل ضاع ~80 تحديث (بيع زائد)؛ مع القفل صفر بيع زائد. دعمت القفل المتشائم والمتفائل، والاثنان داخل معاملة ACID.»

---

## 5) المعالجة غير المتزامنة + Celery (#3)
سجّل دخول بالمتصفّح على `/admin/` أولاً، ثم افتح:
`http://localhost:8080/api/orders/cart/` → أضف منتج → ثم `http://localhost:8080/api/orders/checkout/` نفّذ الشراء.
بعدها بالـ PowerShell:
```powershell
docker compose logs --tail=15 worker
```
✅ المتوقّع: أسطر `Invoice generated for order ...` و `Notification sent for order ...`
> **قول:** «الفاتورة والإشعار انتقلوا للعامل بالخلفية عبر Celery — المستخدم ما انتظرهم.»

---

## 6) المعالجة على دفعات (#4)
```powershell
curl.exe -s -X POST http://localhost:8080/api/orders/run-daily-batch/ -u demo:demo12345
docker compose logs --tail=15 worker
```
✅ المتوقّع: `Batch: processed 100 ... 200 ...` ثم `Daily sales batch complete: {... chunk_size: 100}`
ثم افتح **DailySalesReport** بلوحة admin لتظهر النتائج.
> **قول:** «وظيفة خلفية تجرد مبيعات اليوم على دفعات من 100 سجل، ومجدوَلة يومياً عبر Celery beat.»

---

## 7) القياس وتحديد الاختناق (#10)
```powershell
python scripts/benchmark.py
```
✅ المتوقّع: `BEFORE (DB) ~20ms` مقابل `AFTER (Redis) ~8ms` → أسرع ~2.6×.
> **قول:** «الاختناق هو استعلام قاعدة البيانات؛ الحل طبقة Redis؛ التحسين ~2.6×.»

---

## 8) اختبار الضغط 100 مستخدم (#9)
```powershell
docker compose run --rm --no-deps web1 locust -f scripts/locustfile.py --headless -u 100 -r 20 -t 30s --host http://nginx:80
```
✅ المتوقّع: جدول فيه `Aggregated ... 0(0.00%)` فشل.
> **قول:** «100 مستخدم متزامن، صفر فشل، النظام ما انهار (تدهور رشيق فقط).»

---

## 9) سلامة البيانات بعد الضغط (#8) — ورقة رابحة
```powershell
docker compose exec web1 python -c "import django,os; os.environ.setdefault('DJANGO_SETTINGS_MODULE','config.settings'); django.setup(); from apps.catalog.models import Product; from apps.orders.models import OrderItem; from django.db.models import Sum; p=Product.objects.get(pk=1); s=OrderItem.objects.filter(product_id=1).aggregate(x=Sum('quantity'))['x'] or 0; print('stock',p.stock,'+ sold',s,'=',p.stock+s,'(initial 10000)')"
```
✅ المتوقّع: `stock + sold = 10000` بالضبط (لا تحديثات ضائعة).
> **قول:** «المخزون + المباع = الابتدائي دائماً → ما في فقدان بيانات تحت التزامن.»

---

## 10) إدارة الموارد (#2)
> **قول:** «طبقتان: عدد محدود من العمال والخيوط (`--workers 2 --threads 4`) + سيمافور يحدّ عمليات الشراء المتزامنة ويُسقط الحمل بـ 503 عند الإغراق المستمر — تدهور رشيق بدل الانهيار.»
أظهر السطر بالكود: ملف `apps/core/concurrency.py`.

---

## 11) ملاحظات التوثيق
- **(a) AOP:** افتح `apps/core/aop.py` (المُزخرِف `@measure`) ثم:
  ```powershell
  curl.exe -s http://localhost:8080/api/catalog/perf-stats/
  ```
  ✅ يظهر إحصاءات الأداء الحيّة (count/avg/max) لكل عملية.
- **(b) نقاط التزامن:** افتح `apps/orders/services.py` وأظهر تعليقات `>>> SYNC POINT`.
- **(c) العرض الحي:** هذا العرض نفسه.

---

## 12) لو احتجت تعيد التشغيل من الصفر
```powershell
docker compose down        # إيقاف
docker compose up -d        # تشغيل (لا تنسَ up حتى يتعرّف nginx على الخوادم)
```

---

### ترتيب مقترح سريع (لو الوقت ضيّق)
1) `docker compose ps` → 2) توزيع الأحمال → 3) الكاش → 4) **race_test (الأهم)** → 5) batch + worker logs → 6) benchmark → 7) locust → 8) سلامة البيانات.
