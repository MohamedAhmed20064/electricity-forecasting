"""توليد خريطة سطح الكرة الأرضية (texture) من ملف الخريطة اللي في المشروع.

شغّله مرة واحدة بس لما تحتاج تعيد توليد الصورة:

    python app/make_globe_texture.py

بيقرأ app/static/vendor/world.json (نفس ملف الخريطة اللي بيرسم الخريطة المسطّحة)
ويكتب app/static/vendor/globe_earth.png: صورة مسطّحة (equirectangular) بنسبة ٢:١،
المحيط كحلي غامق، واليابس كحلي أفتح، وخط ساحل رفيع بلون سماوي.

مفيش صورة أرض جاهزة بتتحمّل من الإنترنت: الصورة بتتولّد من بيانات المشروع نفسه،
فالكرة بتفضل شغالة من غير إنترنت وبنفس ألوان التطبيق.

مهم: الصورة دي هي «الجلد» بس — مفيش فيها أي ألوان استهلاك. ألوان الدول بتيجي
من العلامات (markers) اللي بتترسم فوق الكرة من نفس أرقام الخريطة المسطّحة.
"""
import json
import os

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
VENDOR = os.path.join(HERE, "static", "vendor")
SRC = os.path.join(VENDOR, "world.json")
OUT = os.path.join(VENDOR, "globe_earth.png")

W, H = 2048, 1024      # مقاس الصورة النهائي (٢:١ = اللازم لسطح الكرة)
SS = 2                 # رسم بضعف المقاس ثم تصغير، عشان الحواف تطلع ناعمة

OCEAN = (5, 15, 36)          # #050f24 — كحلي غامق جداً
LAND = (29, 63, 99)          # #1d3f63 — كحلي أفتح من المحيط، ومختلف عن أغمق فئة لون
COAST = (70, 170, 205, 160)  # #46aacd بشفافية — خط ساحل رفيع


def unwrap(ring):
    """بيمنع الخطوط اللي بتعدي القارة كلها لما الإحداثيات تعبر خط ١٨٠ درجة."""
    out = []
    prev = None
    for lon, lat in ring:
        if prev is not None:
            while lon - prev > 180:
                lon -= 360
            while lon - prev < -180:
                lon += 360
        out.append((lon, lat))
        prev = lon
    return out


def project(lon, lat, w, h):
    x = (lon + 180.0) / 360.0 * w
    y = (90.0 - max(-90.0, min(90.0, lat))) / 180.0 * h
    return (x, y)


def rings_of(geometry):
    """كل حلقة (حلقة خارجية أو فتحة) في الشكل، بعد فك الالتفاف حول خط ١٨٠."""
    if not geometry:
        return []
    if geometry["type"] == "Polygon":
        polys = [geometry["coordinates"]]
    elif geometry["type"] == "MultiPolygon":
        polys = geometry["coordinates"]
    else:
        return []
    out = []
    for poly in polys:
        out.append([unwrap([tuple(p[:2]) for p in ring]) for ring in poly if len(ring) >= 4])
    return out


def main():
    with open(SRC, encoding="utf-8") as f:
        geo = json.load(f)

    w, h = W * SS, H * SS
    img = Image.new("RGBA", (w, h), OCEAN + (255,))
    draw = ImageDraw.Draw(img, "RGBA")

    # بنرسم كل شكل تلات مرات: عند -٣٦٠ و ٠ و +٣٦٠، عشان اللي بيلف حول الكرة
    # (زي روسيا وفيجي) يظهر كامل من غير قطع.
    shapes = []
    for feat in geo.get("features", []):
        for poly in rings_of(feat.get("geometry")):
            if poly:
                shapes.append(poly)

    for poly in shapes:
        for shift in (-360, 0, 360):
            for i, ring in enumerate(poly):
                pts = [project(lon + shift, lat, w, h) for lon, lat in ring]
                if len(pts) < 3:
                    continue
                # أول حلقة هي جسم الدولة، والباقي فتحات (بحيرات) بترجع لمحيت
                draw.polygon(pts, fill=LAND if i == 0 else OCEAN)
                draw.line(pts + [pts[0]], fill=COAST, width=SS, joint="curve")

    img = img.convert("RGB").resize((W, H), Image.LANCZOS)
    # الصورة كام لون بس (كحلي غامق/كحلي/سماوي وحوافهم)، فبنحولها لبالِت صغير:
    # نفس الشكل بالظبط وحجم أقل بكتير، والملف بيتحمّل مرة واحدة مع الكرة.
    img = img.convert("P", palette=Image.ADAPTIVE, colors=64)
    img.save(OUT, optimize=True)
    print(f"✅ {OUT}  ({W}×{H}, {os.path.getsize(OUT) // 1024} KB)")


if __name__ == "__main__":
    main()
