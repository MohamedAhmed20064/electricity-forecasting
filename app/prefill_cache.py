"""شغّله مرة واحدة:  python app/prefill_cache.py   (من مجلد المشروع الرئيسي)

بيحسب مسبقًا كل اللي التطبيق محتاجه عشان يفتح فورًا وقت العرض:
  1. مسار التوقع المتسلسل (سنة ورا سنة) لكل موديلات مصر، عشر سنين.
  2. نفس المسار لكل الدول في الطريقتين التقيلتين (المتوسط و Holt) — دول اللي
     بيتدربوا من جديد مع كل خطوة، فمن غير ما يتحسبوا هنا التطبيق هيقف دقايق
     أول مرة تفتح الخريطة.
الملفات اللي بتتكتب: data/egypt_forecasts.json و data/forecast_paths.json

لو اتقطع في النص، شغّله تاني: كل خطوة اتحسبت بتتحفظ، فبيكمل من مكانه.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PARENT = os.path.dirname(HERE)
# مجلد المشروع الرئيسي = اللي فيه models/ (سواء app.py جنبه أو جوه مجلد app/)
ROOT = next((p for p in (HERE, PARENT) if os.path.isdir(os.path.join(p, "models"))), PARENT)
sys.path.insert(0, ROOT)
os.chdir(ROOT)

from streamlit.testing.v1 import AppTest

at = AppTest.from_file(os.path.join(HERE, "app.py"), default_timeout=7200)
at.run()


def step(what):
    if at.exception:
        print(f"❌ {what}: {at.exception[0].value}")
        sys.exit(1)
    print(f"تم  |  {what}", flush=True)


def box(part):
    for sb in at.selectbox:
        if part in sb.label:
            return sb
    raise SystemExit(f"مش لاقي مربع اختيار فيه: {part}")


# تشغيل واحد باختيار مصر + دولتين بيحسب كل مسارات موديلات مصر (الأربعة،
# لأن الخيار الافتراضي "عرض كل الموديلات") + مسار كل الدول بالطريقة الافتراضية.
at.multiselect(key="sel").set_value(["Egypt", "Germany", "France"]).run()
step("مسارات موديلات مصر + مسار الدول (الطريقة الافتراضية)")

# وبعدين الطريقة التانية التقيلة لباقي الدول (مصر خلاص اتحسبت فوق).
# ملاحظة: set_value بياخد القيمة الداخلية (ets_damped) مش اللابل اللي بيتعرض.
for key, label in [("ensemble", "المتوسط (Holt + اتجاه خطي)"), ("ets_damped", "Holt Damped")]:
    box("طريقة التنبؤ").set_value(key)
    at.run()
    step(f"مسار الدول — {label}")

print("خلص ✅ — الكاش جاهز")
