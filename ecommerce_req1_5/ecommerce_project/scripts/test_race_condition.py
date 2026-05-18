"""
Race Condition Test — المتطلب #1
==================================
يُثبت أن النظام يعالج مشكلة الـ Race Condition بشكل صحيح.

يشغّل 20 thread بالتزامن يحاولون كلهم شراء آخر قطعة من منتج.
النتيجة المتوقعة: قطعة واحدة فقط تُباع، الـ 19 الباقين يُرفضون.

التشغيل:
    python scripts/test_race_condition.py
"""
import threading, requests, random
from collections import Counter

BASE_URL   = "http://localhost:8000"
PRODUCT_ID = 1   # تأكد أن هذا المنتج عنده quantity=1 فقط

results = []
lock    = threading.Lock()


def attempt_purchase(user_num: int):
    s     = requests.Session()
    email = f"race_{user_num}_{random.randint(1000,9999)}@test.com"

    s.post(f"{BASE_URL}/api/users/register/", json={
        "username": f"race_{user_num}_{random.randint(1000,9999)}",
        "email": email, "password": "Test1234!"
    })

    login = s.post(f"{BASE_URL}/api/auth/login/", json={"email": email, "password": "Test1234!"})
    if login.status_code != 200:
        with lock: results.append(('login_failed', user_num))
        return

    s.headers.update({"Authorization": f"Bearer {login.json()['access']}"})
    s.post(f"{BASE_URL}/api/orders/cart/add/", json={"product_id": PRODUCT_ID, "quantity": 1})
    resp = s.post(f"{BASE_URL}/api/orders/checkout/")
    with lock: results.append((resp.status_code, user_num))


def main():
    print("=" * 60)
    print("RACE CONDITION TEST — 20 مستخدم متزامن، قطعة واحدة")
    print("=" * 60)
    print("تأكد أن المخزون = 1 قبل التشغيل:")
    print("  python manage.py shell -c \"from apps.inventory.models import Inventory; Inventory.objects.filter(product_id=1).update(quantity=1)\"")
    input("\nاضغط Enter للبدء...")

    threads = [threading.Thread(target=attempt_purchase, args=(i,)) for i in range(20)]
    for t in threads: t.start()
    for t in threads: t.join()

    c         = Counter(code for code, _ in results)
    successes = c.get(201, 0)
    conflicts = c.get(409, 0)

    print("\n" + "=" * 60)
    print("النتائج:")
    print(f"  ✅ نجح الشراء (201):         {successes} مستخدم")
    print(f"  ⚡ نفد المخزون (409):        {conflicts} مستخدم")
    print(f"  ❌ أخطاء أخرى:              {len(results) - successes - conflicts} مستخدم")
    print("=" * 60)

    if successes == 1:
        print("\n✅ PASS — قطعة واحدة فقط بيعت من أصل 20 محاولة متزامنة")
        print("   Pessimistic Locking يعمل بشكل صحيح!")
    elif successes > 1:
        print(f"\n❌ FAIL — {successes} قطع بيعت! Race Condition غير محمي.")
    else:
        print("\n⚠️  لم تنجح أي عملية — تحقق من تشغيل الـ server.")

if __name__ == '__main__':
    main()
