# -*- coding: utf-8 -*-
"""تقرير PDF من داخل التطبيق (مش طباعة من المتصفح).

العربي هنا بيتشكّل فعلياً عن طريق HarfBuzz جوه fpdf2 (set_text_shaping)،
مش بـ arabic-reshaper + عكس السطور. الفرق مهم: التشكيل الحقيقي بيختار
الصور الصحيحة للحروف والروابط، فالخطوط بتطلع متصلة والجملة من اليمين.
الخط Cairo مضمّن جوه المشروع في app/static/fonts/cairo-full.ttf.
"""
import os

from fpdf import FPDF
from fpdf.fonts import FontFace

_HERE = os.path.dirname(os.path.abspath(__file__))
FONT = os.path.join(_HERE, "static", "fonts", "cairo-full.ttf")

NAVY = (2, 0, 36)
NAVY2 = (9, 9, 121)
CYAN = (0, 212, 255)
INK = (15, 23, 42)
MUTED = (100, 116, 139)
ROW_ALT = (244, 248, 252)
GREEN = (22, 163, 74)
RED = (220, 38, 38)


def _pdf():
    pdf = FPDF(format="A4")
    pdf.add_font("Cairo", fname=FONT)
    # نفس الملف مسجّل كـ"عريض" كمان: fpdf2 بيرفض emphasis=BOLD من غير ستايل
    # مسجّل، والخط أصلاً variable فمش هنكسب شكل جديد لو حمّلنا وزن تاني.
    pdf.add_font("Cairo", style="B", fname=FONT)
    pdf.set_text_shaping(True)
    pdf.set_auto_page_break(True, margin=16)
    pdf.set_margins(14, 14, 14)
    return pdf


_EMOJI = {ord(c): None for c in "📊📈📅🏆⚡📄🗺️🏁📉🔮🎯🩺✅⚠️"}

# ألوان الإشارة في التقرير المطبوع (زيادة أخضر / نقص أحمر). درجات أهدى من
# درجات الشاشة، ومقاسة على خلفية الخلية البيضا: #15803d = 5.02:1،
# #b91c1c = 6.47:1. الإشارة نفسها (+/-) باقية في نص الخلية، فالورقة
# تفضل مفهومة لو اتطبعت أبيض وأسود.
PAPER_GREEN = (21, 128, 61)
PAPER_RED = (185, 28, 28)


def _sign_cell(text, value):
    """خلية بلون حسب الإشارة — أو نص عادي لو القيمة مش رقم أو صفر."""
    try:
        v = float(value)
    except (TypeError, ValueError):
        return text
    if v > 0:
        return (text, PAPER_GREEN)
    if v < 0:
        return (text, PAPER_RED)
    return text


def _plain(text):
    return str(text).translate(_EMOJI).strip()


def _heading(pdf, text):
    if pdf.get_y() > 250:          # عنوان مايتقطعش لوحده في آخر الصفحة
        pdf.add_page()
    pdf.ln(3)
    pdf.set_font("Cairo", size=13)
    pdf.set_text_color(*NAVY2)
    pdf.cell(0, 9, _plain(text), align="R", new_x="LMARGIN", new_y="NEXT")
    pdf.set_draw_color(*CYAN)
    pdf.set_line_width(0.5)
    y = pdf.get_y()
    pdf.line(pdf.l_margin, y, pdf.w - pdf.r_margin, y)
    pdf.ln(3)
    pdf.set_text_color(*INK)


def _table(pdf, headers, rows, widths, align=None):
    pdf.set_font("Cairo", size=9.5)
    pdf.set_fill_color(255, 255, 255)
    align = align or ["RIGHT"] * len(headers)
    head = FontFace(emphasis="BOLD", color=(255, 255, 255), fill_color=NAVY2)
    with pdf.table(col_widths=widths, text_align=align, headings_style=head,
                   line_height=6.2, padding=1.6, borders_layout="HORIZONTAL_LINES",
                   repeat_headings=1) as t:
        r = t.row()
        for h in headers:
            r.cell(h)
        for i, row in enumerate(rows):
            r = t.row()
            for cell in row:
                # خلية ممكن تكون (نص, لون) — التلوين هنا بس، مفيش أي تغيير
                # في المقاسات أو الترتيب.
                if isinstance(cell, tuple) and len(cell) == 2:
                    r.cell(str(cell[0]), style=FontFace(color=cell[1]))
                else:
                    r.cell(str(cell))


def _rgb(col):
    """ألوان الشاشة بتيجي hex (#0d47a1) — بنحوّلها RGB للـPDF."""
    if isinstance(col, tuple) and len(col) == 3:
        return col
    if isinstance(col, str) and len(col) == 7 and col.startswith("#"):
        return tuple(int(col[i:i + 2], 16) for i in (1, 3, 5))
    return (9, 9, 121)


def _chart(pdf, series, fut, selected, palette, fc_end, height=40):
    keys = [c for c in selected if c in series and c in fut][:6]
    if not keys:
        return
    x0, y0 = pdf.l_margin + 16, pdf.get_y() + 6
    # 26مم على اليمين لأسماء الدول في آخر كل خط (الخطوط كلها بنفس الزوج،
    # فالاسم هو اللي بيفرّق بينها). مساحة الرسم نفسها هي هي، بس أضيق شوية.
    w, h = pdf.w - pdf.l_margin - pdf.r_margin - 20 - 26, height
    lo = min(float(min(series[c].iloc[-10:].min(), fut[c].min())) for c in keys)
    hi = max(float(max(series[c].iloc[-10:].max(), fut[c].max())) for c in keys)
    if hi <= lo:
        hi = lo + 1
    hist_n = 10
    idx_all = list(series[keys[0]].iloc[-hist_n:].index) + list(fut[keys[0]].index)
    total = len(idx_all)

    def px(i):
        return x0 + w * i / max(1, total - 1)

    def py(v):
        return y0 + h - h * (v - lo) / (hi - lo)

    pdf.set_draw_color(226, 232, 240); pdf.set_line_width(0.3)
    pdf.rect(x0, y0, w, h)
    pdf.set_font("Cairo", size=7); pdf.set_text_color(*MUTED)
    for frac, val in ((0.0, lo), (0.5, (lo + hi) / 2), (1.0, hi)):
        yy = y0 + h - h * frac
        pdf.set_xy(x0 - 14, yy - 2.2); pdf.cell(12, 4.4, f"{val:,.0f}", align="R")
        pdf.set_draw_color(241, 245, 249)
        pdf.line(x0, yy, x0 + w, yy)

    ORANGE = (230, 81, 0)
    # لون واحد لكل الدول: كحلي متصل = فعلي، برتقالي متقطع = توقع. اللون مش
    # بيعرّف الدولة خلاص؛ الاسم في آخر الخط هو اللي بيعرّفها.
    ends = []
    for c in keys:
        vals = list(series[c].iloc[-hist_n:].values) + list(fut[c].values)
        for i in range(len(vals) - 1):
            forecast = i + 1 >= hist_n
            pdf.set_draw_color(*(ORANGE if forecast else NAVY))
            pdf.set_line_width(0.9 if forecast else 0.7)
            pdf.set_dash_pattern(dash=1.4, gap=1.2) if forecast else pdf.set_dash_pattern()
            pdf.line(px(i), py(float(vals[i])), px(i + 1), py(float(vals[i + 1])))
        pdf.set_dash_pattern()
        ends.append([py(float(vals[-1])), float(vals[-1]), c])

    # أسماء الدول في آخر كل خط: بنزحلقهم رأسياً لما يتقاربوا عشان ما يتراكبوش،
    # وبنسيب خط رفيع من نهاية الخط للاسم عشان يفضل واضح الاسم بتاع مين.
    ends.sort(key=lambda t: t[0])
    min_gap = 3.4
    for i in range(1, len(ends)):
        if ends[i][0] - ends[i - 1][0] < min_gap:
            ends[i][0] = ends[i - 1][0] + min_gap
    over = ends[-1][0] - (y0 + h)
    if over > 0:
        for e in ends:
            e[0] -= over
    if ends[0][0] < y0:
        for e in ends:
            e[0] += y0 - ends[0][0]
    pdf.set_font("Cairo", size=6.8)
    for lab_y, val, c in ends:
        pdf.set_draw_color(*MUTED); pdf.set_line_width(0.2)
        pdf.line(x0 + w, py(val), x0 + w + 1.6, lab_y)
        pdf.set_text_color(*INK)
        pdf.set_xy(x0 + w + 1.8, lab_y - 2.1)
        pdf.cell(24, 4.2, str(c)[:22], align="L")

    # محور السنين: أول سنة معروضة، 2020، 2025، 2030، وآخر سنة توقع
    pdf.set_text_color(*MUTED); pdf.set_font("Cairo", size=7)
    ticks = [idx_all[0]] + [y for y in (2020, 2025, 2030) if idx_all[0] < y < fc_end] + [fc_end]
    for y in ticks:
        if y not in idx_all:
            continue
        xx = px(idx_all.index(y))
        pdf.set_xy(xx - 8, y0 + h + 1.2); pdf.cell(16, 4.4, str(int(y)), align="C")
        pdf.set_draw_color(203, 213, 225); pdf.line(xx, y0 + h, xx, y0 + h + 0.9)

    # المفتاح: متصل = فعلي، متقطع برتقالي = توقع
    lx = x0 + w - 96
    ly = y0 - 5.2
    pdf.set_line_width(1.0)
    pdf.set_draw_color(*NAVY)
    pdf.line(lx, ly + 1.6, lx + 12, ly + 1.6)
    pdf.set_text_color(*INK); pdf.set_font("Cairo", size=7.5)
    pdf.set_xy(lx + 14, ly + 0.9); pdf.cell(26, 4.6, "فعلي", align="R")
    pdf.set_draw_color(*ORANGE); pdf.set_dash_pattern(dash=1.4, gap=1.2)
    pdf.line(lx + 44, ly + 1.6, lx + 56, ly + 1.6); pdf.set_dash_pattern()
    pdf.set_xy(lx + 58, ly + 0.9); pdf.cell(26, 4.6, "توقع", align="R")

    pdf.set_y(y0 + h + 7)
    pdf.set_text_color(*INK)


def build_report_pdf(chg, tbl, roll, selected, method_name, T, FC_START, FC_END,
                     series=None, fut=None, palette=None):
    """نفس بيانات التقرير اللي على الشاشة — مفيش أي رقم مكتوب بالإيد."""
    pdf = _pdf()
    pdf.add_page()

    # غلاف
    pdf.set_fill_color(*NAVY)
    pdf.rect(0, 0, pdf.w, 34, style="F")
    pdf.set_fill_color(*CYAN)
    pdf.rect(0, 34, pdf.w, 1.8, style="F")
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Cairo", size=17)
    pdf.set_xy(0, 8)
    pdf.cell(pdf.w, 10, f"التقرير التنفيذي للتنبؤ باستهلاك الكهرباء حتى {FC_END}", align="C")
    pdf.set_font("Cairo", size=9.5)
    pdf.set_text_color(207, 233, 255)
    names = " , ".join(selected)
    # الأسماء لاتينية والأرقام لاتينية: بنحطهم في سطر لوحدهم عشان خوارزمية
    # الاتجاه ما تعيدش ترتيب "Egypt :(1)" زي ما كان بيحصل.
    pdf.set_xy(0, 18)
    pdf.cell(pdf.w, 7, names, align="C")
    pdf.set_xy(0, 24.5)
    pdf.cell(pdf.w, 7, f"عدد الكيانات: {len(selected)}   |   المنهجية: {method_name}", align="C")
    pdf.set_y(40)
    pdf.set_text_color(*MUTED)
    pdf.set_font("Cairo", size=8.5)
    pdf.cell(0, 6, f"المدى: {FC_START} – {FC_END}   |   سنة العرض: {T}", align="R",
             new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(*INK)

    # أولاً
    _heading(pdf, "📊 أولاً: ملخص التوقعات ومعدلات النمو (TWh)")
    rows = []
    for c in chg.index:
        rows.append([c,
                     f"{chg.loc[c].iloc[0]:,.2f}",
                     f"{chg.loc[c].iloc[1]:,.2f}",
                     _sign_cell(f"{chg.loc[c, 'التغير %']:+.2f}%", chg.loc[c, 'التغير %']),
                     _sign_cell(f"{chg.loc[c, 'نمو سنوي %']:+.2f}%", chg.loc[c, 'نمو سنوي %'])])
    _table(pdf, ["الكيان", "آخر قيمة فعلية", f"المتوقع في {T}", "التغير %", "النمو السنوي %"],
           rows, (46, 34, 34, 28, 34))

    # ثانياً: رسم بياني بسيط (خط متصل للماضي ومتقطع للتوقع) — مفيش مكتبات رسم،
    # نفس بيانات الشاشة، ومحاور مكتوبة بأرقام حقيقية.
    _heading(pdf, "📈 ثانياً: الرسم البياني للتوقعات المستقبلية")
    if series is not None and fut is not None:
        _chart(pdf, series, fut, selected, palette or {}, FC_END)

    # ثالثاً
    _heading(pdf, "📅 ثالثاً: جدول التوقعات التفصيلي لكل سنة (TWh)")
    cols = list(tbl.columns)[:6]
    rows = []
    for yr in tbl.index:
        rows.append([str(int(yr))] + [("—" if tbl.loc[yr, c] != tbl.loc[yr, c] else f"{tbl.loc[yr, c]:,.2f}")
                                      for c in cols])
    w = (24,) + (tuple([(pdf.w - 28 - 24) / max(1, len(cols))] * len(cols)))
    _table(pdf, ["السنة"] + [str(c) for c in cols], rows, w)

    # رابعاً
    if roll:
        _heading(pdf, "🏆 رابعاً: تقييم دقة النماذج (Rolling Backtesting)")
        pdf.set_font("Cairo", size=9.5)
        pdf.set_text_color(*MUTED)
        pdf.multi_cell(0, 5.4,
                       "أربع فترات اختبار، مدة كل فترة ثلاث سنوات، ولكل نموذج على حدة. "
                       "الترتيب من الأقل خطأ إلى الأعلى، والصف الأخير هو متوسط موديلات مصر الأربعة الذي يعرضه التطبيق.",
                       align="R", new_x="LMARGIN", new_y="NEXT")
        pdf.ln(1.5)
        pdf.set_text_color(*INK)
        for c, r in roll.items():
            rows = sorted(((m, float(v)) for m, v in r.items()), key=lambda t: t[1])
            _table(pdf, ["النموذج", "sMAPE %"], [[m, f"{v:.2f}"] for m, v in rows], (70, 40))
            best = rows[0]
            pdf.set_font("Cairo", size=9)
            pdf.set_text_color(*MUTED)
            pdf.multi_cell(0, 5.4, f"أفضل نموذج لـ {c} هو {best[0]}، بنسبة خطأ {best[1]:.2f}%.",
                           align="R", new_x="LMARGIN", new_y="NEXT")
            pdf.set_text_color(*INK)
            pdf.ln(1)

    # مفيش ملاحظة ختامية: التقرير بيخلص على سطر أفضل نموذج.
    return bytes(pdf.output())
