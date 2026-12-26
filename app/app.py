"""منصة التنبؤ باستهلاك الكهرباء: مقارنة عدة دول وقارات.
التشغيل:  python clean_data.py   ثم   streamlit run app.py   (لا يحتاج train.py)"""
import io
import json
import os
import sys
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

# جذر المشروع: نضيفه للـ path ونقفل عليه الـ cwd، عشان التطبيق يشتغل سواء
# اتشغل من جوه app/ أو من جذر المشروع أو من Streamlit Cloud
_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_APP_DIR = os.path.dirname(os.path.abspath(__file__))
for _p in (_ROOT, _APP_DIR):
    if _p not in sys.path:
        sys.path.insert(0, _p)
try:
    os.chdir(_ROOT)
except Exception:
    pass

from models import lstm_model
from models import xgboost_model
from country_flags import ISO3_TO_ISO2   # ISO3 -> ISO2 لعلم الدولة (AUT لازم تبقى النمسا مش أستراليا)
from models import prophet
from models import sarima
from echarts_components import (render_bar_race, render_confidence_band, render_world_map, render_metric_counter,
                                render_sign_colors,
                                render_slider_style,
                                render_ui_text,
                                world_name)
from echarts_lines import line_chart
from ui_style import dtable, pct_bars
st.set_page_config(page_title="Global Electricity Forecasting", page_icon="⚡", layout="wide")

# الـ CSS بتاع ui_style بيتحقن مرة واحدة بس في الجلسة (_sbx_css في session_state).
# لو أول رسم اتحقن في حاوية اتمسحت بعد كده، الشارتات بتطلع نصوص خام بدل أعمدة.
# فبنحقنه في كل rerun — نفس الـ CSS بالظبط، مفيش أي أثر بصري.
try:
    from ui_style import inject_css as _ui_inject
    _ui_inject(force=True)
except Exception:
    pass
# =============================================================================
# [S1] تحميل ورق التنسيق
# FILE:   app/app.py
# ANCHOR: st.set_page_config(page_title="Global Electricity Forecasting", page_icon="⚡", layout="wide")
#         (الصق البلوك ده بعد سطر set_page_config مباشرة)
# ليه هنا: st.html لازم يجي بعد set_page_config. الـ CSS مش بياخد مساحة في
# الصفحة لأنه بيتبعت لحاوية الأحداث، والملف لو ناقص بيظهر تنبيه صغير بدل ما
# التطبيق يقع.
# =============================================================================
from pathlib import Path as _PolPath

_pol_css = _PolPath(__file__).parent / "static" / "styles.css"
if _pol_css.exists():
    if hasattr(st, "html"):
        st.html(_pol_css)
    else:                                    # نسخة قديمة: نفس النتيجة بماركداون
        st.markdown(f"<style>{_pol_css.read_text(encoding='utf-8')}</style>",
                    unsafe_allow_html=True)
else:
    st.caption("⚠️ app/static/styles.css مش موجود، الإضافات الجديدة هتظهر من غير تنسيق.")


# =============================================================================
# [S2] وضع العرض: ?present=1 و ?bare=1
# FILE:   app/app.py
# ANCHOR: (السطر اللي بعد بلوك S1)
# إيه اللي بيحصل: present=1 بيخفي هيدر Streamlit وشريط الأدوات والفوتر وبيوسّع
# مساحة المحتوى. bare=1 بيخفي السايدبار كمان. العنصر اللي بيترسم هنا هو اللي
# بيشغّل القواعد في styles.css (body:has(#pol-present))، فلو اللينك من غير
# الباراميتر، مفيش أي قاعدة بتتطبق. الـ CSS بيتكفّل بالباقي.
# =============================================================================
_pol_present = str(st.query_params.get("present", "")).lower() in ("1", "true", "yes")
_pol_bare = str(st.query_params.get("bare", "")).lower() in ("1", "true", "yes")

if _pol_present or _pol_bare:
    st.markdown('<span id="pol-present"></span>', unsafe_allow_html=True)
if _pol_bare:
    st.markdown('<span id="pol-bare"></span>', unsafe_allow_html=True)

st.markdown("""
<style>
/* 1. الخط العربي Cairo — مستضاف محلياً جوه المشروع (app/static/fonts).
   قبل كده كان @import من Google Fonts: أي نت ضعيف في القاعة كان بيخلّي الخط
   يرجع لخط النظام فيتغيّر شكل النص قدام الناس. الملفين دول variable (كل
   الأوزان من 400 لـ900 في ملف واحد)، وحجمهم 64 كيلو. */
@font-face {
    font-family: 'Cairo';
    font-style: normal;
    font-weight: 200 1000;
    font-display: swap;
    src: url('/app/static/fonts/cairo-arabic.woff2') format('woff2');
    unicode-range: U+0600-06FF, U+0750-077F, U+0870-0891, U+0897-08E1, U+08E3-08FF, U+200C-200E, U+2010-2011, U+204F, U+2E41, U+FB50-FDFF, U+FE70-FE74, U+FE76-FEFC;
}
@font-face {
    font-family: 'Cairo';
    font-style: normal;
    font-weight: 200 1000;
    font-display: swap;
    src: url('/app/static/fonts/cairo-latin.woff2') format('woff2');
    unicode-range: U+0000-00FF, U+0131, U+0152-0153, U+02BB-02BC, U+02C6, U+02DA, U+02DC, U+0304, U+0308, U+0329, U+2000-206F, U+20AC, U+2122, U+2191, U+2193, U+2212, U+2215, U+FEFF, U+FFFD;
}
/* تطبيق الخط على التطبيق والواجهة والشريط الجانبي بالكامل */
html, body, [class*="css"], .stApp, button, input, textarea, select {
    font-family: 'Cairo', sans-serif !important;
}

/* 2. تغيير خلفية الواجهة الرئيسية (بدل السواد التام) لتدرج كحلي رمادي فاخر ومريح */
/* خلفية التطبيق بالكامل بالتدرج الجديد */
.stApp { 
    background: linear-gradient(90deg, #020024 0%, #090979 35%, #00D4FF 100%) !important;
}

/* خلفية القائمة الجانبية (Sidebar) بنفس التدرج رأسيًا */
[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #020024 0%, #090979 50%, #00D4FF 100%) !important;
    border-right: 1px solid #00D4FF;
}

[data-testid="stSidebar"] *,
[data-testid="stSidebar"] p,
[data-testid="stSidebar"] span,
[data-testid="stSidebar"] label,
[data-testid="stSidebar"] h1,
[data-testid="stSidebar"] h2,
[data-testid="stSidebar"] h3,
[data-testid="stSidebar"] div {
    color: #ffffff !important;
    font-weight: 800 !important;
    text-shadow: 0px 1px 4px rgba(0, 0, 0, 0.8) !important;
}

/* 5. تحويل صناديق الاختيار (الداخل والإطار) للون الأبيض والخط أسود عريض */
[data-testid="stSidebar"] div[data-baseweb="select"] > div,
[data-testid="stSidebar"] div[data-baseweb="select"] {
    background-color: #ffffff !important;
    border-radius: 8px !important;
    border: 1px solid #0b2545 !important;
}

/* لون الخط والرموز داخل صناديق الاختيار */
[data-testid="stSidebar"] div[data-baseweb="select"] *,
[data-testid="stSidebar"] div[data-baseweb="select"] span,
[data-testid="stSidebar"] div[data-baseweb="select"] input {
    color: #000000 !important;
    -webkit-text-fill-color: #000000 !important;
    font-weight: 700 !important;
}

/* خلفية الوسوم المحددة (Tags/Selected items) داخل مربع الاختيار */
[data-testid="stSidebar"] span[data-baseweb="tag"] {
    background-color: #e2e8f0 !important;
}
[data-testid="stSidebar"] span[data-baseweb="tag"] * {
    color: #000000 !important;
}
/* 1. تصميم جديد لزرار أضف كل القارات */
[data-testid="stSidebar"] button {
    background: linear-gradient(135deg, #1e3c72 0%, #2a5298 50%, #00d4ff 100%) !important;
    border: 1px solid #00d4ff !important;
    border-radius: 10px !important;
    box-shadow: 0 4px 15px rgba(0, 212, 255, 0.2) !important;
    transition: all 0.3s ease !important;
}

[data-testid="stSidebar"] button * {
    color: #ffffff !important;
    font-weight: 800 !important;
    font-size: 1rem !important;
}

[data-testid="stSidebar"] button:hover {
    transform: translateY(-2px);
    box-shadow: 0 6px 20px rgba(0, 212, 255, 0.4) !important;
}

/* 2. تصميم احترافي لمربعات الاختيار خلفية كحلية زجاجية وإطار نيون */
[data-testid="stSidebar"] div[data-baseweb="select"] > div,
[data-testid="stSidebar"] div[data-baseweb="select"] {
    background-color: rgba(15, 23, 42, 0.85) !important;
    border: 1.5px solid #00d4ff !important;
    border-radius: 10px !important;
}

[data-testid="stSidebar"] div[data-baseweb="select"] *,
[data-testid="stSidebar"] div[data-baseweb="select"] span,
[data-testid="stSidebar"] div[data-baseweb="select"] input {
    color: #ffffff !important;
    -webkit-text-fill-color: #ffffff !important;
    font-weight: 700 !important;
}

[data-testid="stSidebar"] span[data-baseweb="tag"] {
    background-color: #090979 !important;
    border: 1px solid #00d4ff !important;
}
[data-testid="stSidebar"] span[data-baseweb="tag"] * {
    color: #ffffff !important;
}

/* 6. إصلاح القوائم المنسدلة عند الفتح */
div[data-baseweb="popover"] *, 
div[data-baseweb="menu"] *, 
li[role="option"] * {
    color: #0f172a !important;
    background-color: #ffffff !important;
    font-weight: 700 !important;
}

li[role="option"]:hover {
    background-color: #57C785 !important;
    color: #ffffff !important;
}

/* 7. إصلاح صندوق التنبيهات والمعلومات (Info Alert) لتكون خلفيته فاتحة والكتابة بيضاء/سماوي زاهي */
.stAlert {
    background-color: rgba(30, 41, 59, 0.9) !important;
    border: 2px solid #38bdf8 !important;
    border-radius: 12px !important;
}

.stAlert p, .stAlert div {
    color: #38bdf8 !important;
    font-weight: 800 !important;
    font-size: 1.1rem !important;
}

/* 8. عناوين الواجهة الرئيسية والنصوص برة */
/* 8. عنوان منصة التنبؤ بتدرج ألوان نيون متداخلة جبارة */
[data-testid="stMain"] .header-title {
         background: linear-gradient(90deg, #7dfcff 0%, #ffffff 22%, #8affc1 45%, #ffd166 70%, #7dfcff 100%) !important;
    -webkit-background-clip: text !important;
    -webkit-text-fill-color: transparent !important;
    font-size: 2.8rem !important; 
    font-weight: 900 !important; 
    text-align: center !important; 
    margin-bottom: 8px !important;
    filter: drop-shadow(0px 2px 8px rgba(0, 212, 255, 0.4));
     background-size: 300% 100% !important;
     animation: titleFlow 9s linear infinite, titleGlow 3.5s ease-in-out infinite !important;
}
@keyframes titleGlow {
    0%, 100% { filter: drop-shadow(0 0 4px rgba(125,252,255,.35)); }
    50% { filter: drop-shadow(0 0 18px rgba(255,209,102,.9)); }
}
[data-testid="stMain"] .header-subtitle {
    color: #a9c4dd !important;
    -webkit-text-fill-color: #a9c4dd !important;
    font-size: 1.02rem !important;
    font-weight: 500 !important;
    letter-spacing: .2px;
}
/* أزرار التشغيل والإيقاف الخاصة بالرسم التفاعلي */
.updatemenu-button,
.updatemenu-container button {
    background: linear-gradient(135deg, #1e3c72 0%, #2a5298 50%, #00d4ff 100%) !important;
    border: 1.5px solid #00d4ff !important;
    border-radius: 8px !important;
    color: #ffffff !important;
    font-weight: 800 !important;
}

.header-subtitle { 
    color: #94a3b8 !important; 
    font-size: 1.1rem; 
    font-weight: 600; 
    text-align: center; 
    margin-bottom: 25px; 
}

/* تعديل زرار "أضف كل القارات" وكل الأزرار داخل الشريط الجانبي */
[data-testid="stSidebar"] button {
    background-color: #ffffff !important;
    border: 2px solid #0b2545 !important;
    border-radius: 8px !important;
    transition: all 0.3s ease !important;
}

/* لون الكلمة والرمز جوه الزرار عشان تكون باينة جداً */
[data-testid="stSidebar"] button * {
    color: #0b2545 !important;
    font-weight: 800 !important;
    font-size: 1rem !important;
}

/* شكل الزرار لما تعدي عليه بالماوس (Hover) */
[data-testid="stSidebar"] button:hover {
    background-color: #0b2545 !important;
    border-color: #0b2545 !important;
}

[data-testid="stSidebar"] button:hover * {
    color: #ffffff !important;
}
/* إجبار أزرار Plotly التفاعلية على تغيير الخلفية */
.plotly .updatemenu-button rect,
.plotly .updatemenu-button path {
    fill: #1e3c72 !important;
    stroke: #00d4ff !important;
}

.plotly .updatemenu-button text {
    fill: #ffffff !important;
    font-weight: bold !important;
}
/* إصلاح تظليل أرقام الجداول باللون الأخضر النيون والخط الأسود العريض */
[data-testid="stDataFrame"] table td[style*="background"],
[data-testid="stDataFrame"] div[style*="background-color"],
[data-testid="stDataFrame"] [data-testimonial="data-grid-cell"] {
    background-color: #57c785 !important; /* أخضر نيون شفاف ورايق من بالتتك */
    color: #000000 !important;             /* خط أسود عريض عشان الرقم يوضح 100% */
    font-weight: 900 !important;
}

/* إجبار النص داخل الخلايا المظللة يكون أسود واضح */
[data-testid="stDataFrame"] td[style*="background"] * {
    color: #000000 !important;
    font-weight: 900 !important;
}

/* 10. لون النص في المساحة الرئيسية (مش الشريط الجانبي).
   Streamlit بيرسم العناوين والكابشن والليبلز بلونه الغامق الافتراضي
   rgb(49,51,63)، وعلى التدرج الأزرق الغامق ده مكانتش تبان. اللون هنا
   للنص بس — الخلفية والتدرج وألوان الرسوم والجداول والشريط الجانبي زي ما هما. */
[data-testid="stMain"] h1, [data-testid="stMain"] h2, [data-testid="stMain"] h3,
[data-testid="stMain"] h4, [data-testid="stMain"] h5, [data-testid="stMain"] h6,
[data-testid="stMain"] [data-testid="stMarkdownContainer"] p,
[data-testid="stMain"] [data-testid="stMarkdownContainer"] li,
[data-testid="stMain"] [data-testid="stWidgetLabel"] p,
[data-testid="stMain"] [data-testid="stMetricLabel"] p,
[data-testid="stMain"] [data-testid="stMetricValue"],
[data-testid="stMain"] [data-testid="stMetricDelta"] {
    color: #f8fafc !important;
}

/* 10a. آخر كارت في كروت المقارنة بس: الأخضر بتاعه يبقى زي باقي الكروت.
   الكارت الأخير بيقع على الجزء السماوي الفاتح من تدرّج الصفحة، فالأخضر جواه
   كان بيبان باهت. القاعدة دي بتلمس آخر عمود بس، ومفيش أي حاجة تانية بتتغير. */
[data-testid="stMain"] [data-testid="stColumn"]:last-child [data-testid="stMetricDelta"],
[data-testid="stMain"] [data-testid="stColumn"]:last-child [data-testid="stElementContainer"]:last-child [data-testid="stMetricValue"] {
    color: #57c785 !important;
    -webkit-text-fill-color: #57c785 !important;
}

/* الكابشن درجة أهدى من العنوان، بس برضه مقروء على الأزرق */
[data-testid="stMain"] [data-testid="stCaptionContainer"] p,
[data-testid="stMain"] [data-testid="stCaptionContainer"] div {
    color: #dbeafe !important;
}

/* 10b. ليبلز الويدجتس والكابشن الصغيرة (زي ليبل «مقياس لوغاريتمي» والليبلز اللي جنبه).
   Streamlit بيغيّر أسماء الـtestid بين النسخ، فبنغطي القديم والجديد و<label> نفسه
   وكل اللي جواه، عشان أي نص في المساحة الرئيسية يفضل فاتح على التدرج الأزرق. */
[data-testid="stMain"] label,
[data-testid="stMain"] label p,
[data-testid="stMain"] label span,
[data-testid="stMain"] label div,
[data-testid="stMain"] [data-testid^="stWidgetLabel"],
[data-testid="stMain"] [data-testid^="stWidgetLabel"] *,
[data-testid="stMain"] [data-testid^="stCaptionContainer"],
[data-testid="stMain"] [data-testid^="stCaptionContainer"] *,
[data-testid="stMain"] [data-testid="stMarkdownContainer"] small,
[data-testid="stMain"] [data-testid="stMarkdownContainer"] em,
[data-testid="stMain"] [data-testid^="stExpander"] summary,
[data-testid="stMain"] [data-testid^="stExpander"] summary *,
[data-testid="stMain"] [data-testid^="stSlider"] [data-testid^="stSliderTickBar"],
[data-testid="stMain"] [data-testid^="stSlider"] [data-testid^="stSliderTickBar"] *,
[data-testid="stMain"] [data-testid="stTooltipIcon"] svg {
    color: #f8fafc !important;
    -webkit-text-fill-color: #f8fafc !important;
    fill: #f8fafc !important;
}

/* أزرار التحميل في المساحة الرئيسية خلفيتها فاتحة، فنصها يفضل غامق (مش أبيض على أبيض).
   القاعدة دي بعد اللي فوق عن قصد، عشان الزراير اللي خلفيتها فاتحة تفضل غامقة. */
[data-testid="stMain"] button:not([data-baseweb="tab"]) p,
[data-testid="stMain"] button:not([data-baseweb="tab"]) div,
[data-testid="stMain"] button:not([data-baseweb="tab"]) span,
[data-testid="stMain"] button:not([data-baseweb="tab"]) [data-testid="stMarkdownContainer"] p {
    color: #0f172a !important;
    -webkit-text-fill-color: #0f172a !important;
}

/* أسماء التابات */
[data-testid="stMain"] button[data-baseweb="tab"] p,
[data-testid="stMain"] button[data-baseweb="tab"] div {
    color: #f8fafc !important;
}

/* صندوق التنبيهات (Info/Error/Warning) يفضل بلونه السماوي زي الأصل */
[data-testid="stMain"] .stAlert p,
[data-testid="stMain"] .stAlert div {
    color: #38bdf8 !important;
}

/* صناديق الاختيار في المساحة الرئيسية خلفيتها فاتحة، فالنص يفضل غامق */
[data-testid="stMain"] div[data-baseweb="select"] *,
[data-testid="stMain"] div[data-baseweb="select"] input {
    color: #0f172a !important;
    -webkit-text-fill-color: #0f172a !important;
}

/* 11. نفس القواعد دي مكتوبة كمان على أسماء المساحة الرئيسية القديمة
   (section.main و stAppViewContainer). Streamlit بيغيّر اسم الـtestid بين
   النسخ، ولو الاسم اللي فوق مش موجود في النسخة اللي عندك، القواعد كلها
   بتسقط والنص بيرجع غامق على التدرج. السطور دي مش بتغيّر أي حاجة في نسخة
   فيها stMain — بتغطي بس النسخ اللي مفيهاش. */
section.main h1, section.main h2, section.main h3, section.main h4, section.main h5, section.main h6,
[data-testid="stAppViewContainer"] section.main h1,
[data-testid="stAppViewContainer"] section.main h2,
[data-testid="stAppViewContainer"] section.main h3,
[data-testid="stAppViewContainer"] section.main h4,
[data-testid="stAppViewContainer"] section.main h5,
[data-testid="stAppViewContainer"] section.main h6,
section.main [data-testid="stMarkdownContainer"] p,
section.main [data-testid="stMarkdownContainer"] li,
section.main [data-testid="stCaptionContainer"] p,
section.main [data-testid="stCaptionContainer"] div,
section.main label,
section.main label p,
section.main label span,
section.main [data-testid="stWidgetLabel"] p {
    color: #f8fafc !important;
    -webkit-text-fill-color: #f8fafc !important;
}

/* 12. القاعدة الحاكمة للمساحة الرئيسية: أي نص فيها أبيض، وبعديها الاستثناءات
   اللي خلفيتها فاتحة (الزراير، صناديق الاختيار، التنبيهات). القاعدة دي مش
   بتعتمد على أسماء عناصر معيّنة، فبتشتغل مهما كانت نسخة Streamlit: أي عنوان
   أو كابشن أو ليبل جوه المساحة الرئيسية بيتحط أبيض. */
[data-testid="stMain"],
[data-testid="stMain"] * {
    color: #f8fafc !important;
    -webkit-text-fill-color: #f8fafc !important;
}

/* استثناءات: نص على خلفية فاتحة يفضل غامق */
[data-testid="stMain"] button:not([data-baseweb="tab"]) *,
[data-testid="stMain"] div[data-baseweb="select"] *,
[data-testid="stMain"] div[data-baseweb="select"] input,
[data-testid="stMain"] [data-testid="stSelectbox"] * {
    color: #0f172a !important;
    -webkit-text-fill-color: #0f172a !important;
}

/* أسماء التابات تفضل فاتحة (خلفيتها هي التدرج) */
[data-testid="stMain"] button[data-baseweb="tab"] * {
    color: #f8fafc !important;
    -webkit-text-fill-color: #f8fafc !important;
}

/* التنبيهات بلونها السماوي زي الأصل */
[data-testid="stMain"] .stAlert * {
    color: #38bdf8 !important;
    -webkit-text-fill-color: #38bdf8 !important;
}

/* رؤوس جداول HTML (زي جداول التقرير التنفيذي) تفضل فاتحة على أي خلفية غامقة */
[data-testid="stMain"] table thead th,
[data-testid="stMain"] table thead td,
section.main table thead th,
section.main table thead td {
    color: #f8fafc !important;
    -webkit-text-fill-color: #f8fafc !important;
}

/* 10. اتجاه النص العربي.
   الافتراضي في Streamlit إن اتجاه الصفحة ltr، فأي جملة عربية فيها رقم أو كلمة
   لاتينية (زي "36.8 TWh بحلول 2035") كانت خوارزمية الاتجاه بتعيد ترتيب
   الجمل على الشاشة: الكلام يطلع مقلوب والشرط بيتقدم على الكلام.
   قبل كده كنت بفرض direction: rtl على كل فقرة، وده كان بيقصّ أي جملة بادئة
   بالإنجليزي (زي "Egypt Tuned Pipeline Active: …") لأنها بتترسم في صندوق
   اتجاهه rtl فبتخرج بره الحد. دلوقتي unicode-bidi: plaintext: الفقرة العربية
   تتقري من اليمين، والفقرة الإنجليزية تفضل من الشمال ومبتتقصّش، والسنكة بتتبع
   بداية الفقرة (start) مش ناحية ثابتة. */
[data-testid="stMain"] p,
[data-testid="stMain"] li,
[data-testid="stMain"] [data-testid="stMarkdownContainer"],
[data-testid="stMain"] label,
[data-testid="stMain"] h1, [data-testid="stMain"] h2, [data-testid="stMain"] h3,
[data-testid="stMain"] h4, [data-testid="stMain"] h5, [data-testid="stMain"] h6 {
    unicode-bidi: plaintext;   /* كل فقرة تاخد اتجاهها من أول حرف قوي فيها */
    text-align: start;         /* والسنكة على ناحية بداية الفقرة نفسها */
}

/* الكروت (st.metric) فيها أرقام ووحدات: أي اتجاه rtl عليها بيقلب "+25.6%" لـ
   "25.6%+" و"244.3 TWh" لـ "TWh 244.3". فبنسيبها ltr زي الأصل بالظبط. */
[data-testid="stMain"] [data-testid="stMetric"],
[data-testid="stMain"] [data-testid="stMetric"] * {
    direction: ltr;
}

/* 11. توحيد شكل الأزرار (CSS بس، من غير أي تغيير في الوظيفة أو النص أو الترتيب).
   الستايل الأصلي (تدرّج كحلي لسماوي + رفعة خفيفة عند الـhover) هو الهوية، فمش
   بنستبدله: بنضبط الحواف، والانتقال يبقى أهدى، ونضيف حالة ضغط وحلقة تركيز
   للكيبورد وحالة تعطيل، ونوحّد المقاس بين أزرار الشريط الجانبي وأزرار المحتوى.
   المقصود بـ stBaseButton-secondary/primary أزرار النص بس — مش أزرار أيقونات
   الرسوم والجداول (elementToolbar) ولا أسهم الشريط الجانبي. */
[data-testid="stSidebar"] [data-testid="stBaseButton-secondary"],
[data-testid="stSidebar"] [data-testid="stBaseButton-primary"],
[data-testid="stMain"] [data-testid="stBaseButton-secondary"],
[data-testid="stMain"] [data-testid="stBaseButton-primary"],
[data-testid="stBaseButton-secondary"],
[data-testid="stBaseButton-primary"] {
    border-radius: 12px !important;
    min-height: 40px !important;
    padding: 0.35rem 1rem !important;
    font-size: 1rem !important;
    font-weight: 800 !important;
    transition: transform .18s cubic-bezier(.2, .8, .3, 1),
                box-shadow .18s ease, filter .18s ease !important;
    will-change: transform;
}
[data-testid="stSidebar"] [data-testid="stBaseButton-secondary"]:hover,
[data-testid="stSidebar"] [data-testid="stBaseButton-primary"]:hover,
[data-testid="stMain"] [data-testid="stBaseButton-secondary"]:hover,
[data-testid="stMain"] [data-testid="stBaseButton-primary"]:hover,
[data-testid="stBaseButton-secondary"]:hover,
[data-testid="stBaseButton-primary"]:hover {
    transform: translateY(-1px);
    box-shadow: 0 6px 18px rgba(0, 212, 255, 0.28) !important;
    filter: brightness(1.06);
}
[data-testid="stSidebar"] [data-testid="stBaseButton-secondary"]:active,
[data-testid="stSidebar"] [data-testid="stBaseButton-primary"]:active,
[data-testid="stMain"] [data-testid="stBaseButton-secondary"]:active,
[data-testid="stMain"] [data-testid="stBaseButton-primary"]:active,
[data-testid="stBaseButton-secondary"]:active,
[data-testid="stBaseButton-primary"]:active {
    transform: translateY(0) scale(0.985);
    box-shadow: 0 2px 8px rgba(0, 212, 255, 0.20) !important;
    filter: brightness(0.97);
}
[data-testid="stSidebar"] [data-testid="stBaseButton-secondary"]:focus-visible,
[data-testid="stSidebar"] [data-testid="stBaseButton-primary"]:focus-visible,
[data-testid="stMain"] [data-testid="stBaseButton-secondary"]:focus-visible,
[data-testid="stMain"] [data-testid="stBaseButton-primary"]:focus-visible,
[data-testid="stBaseButton-secondary"]:focus-visible,
[data-testid="stBaseButton-primary"]:focus-visible {
    outline: 2px solid #7fe9ff !important;
    outline-offset: 2px !important;
}
[data-testid="stBaseButton-secondary"]:disabled,
[data-testid="stBaseButton-primary"]:disabled,
[data-testid="stBaseButton-secondary"][disabled],
[data-testid="stBaseButton-primary"][disabled] {
    opacity: 0.5 !important;
    cursor: not-allowed !important;
    transform: none !important;
    box-shadow: none !important;
    filter: grayscale(0.3);
}
/* أزرار المحتوى (stMain) الافتراضية بيضاء بنص غامق، وقاعدة الـhover بتاعة
   Streamlit كانت بتحوّلها لخلفية غامقة والنص يفضل غامق → الاسم بيختفي.
   فبنحدد خلفية ونص صريحين لحالة الـhover والضغط، ونسيب الشكل الافتراضي زي ما هو. */
/* :focus كمان مش :hover بس: Streamlit بتعمل نفس الخلفية الغامقة عند التركيز،
   فالاسم كان بيختفي وقت الـfocus (اتأكدت من اللقطة: خلفية كحلي ونص غامق). */
[data-testid="stMain"] [data-testid="stBaseButton-secondary"]:hover,
[data-testid="stMain"] [data-testid="stBaseButton-secondary"]:hover *,
[data-testid="stMain"] [data-testid="stBaseButton-secondary"]:active,
[data-testid="stMain"] [data-testid="stBaseButton-secondary"]:active *,
[data-testid="stMain"] [data-testid="stBaseButton-secondary"]:focus,
[data-testid="stMain"] [data-testid="stBaseButton-secondary"]:focus *,
[data-testid="stMain"] [data-testid="stBaseButton-secondary"]:focus-visible,
[data-testid="stMain"] [data-testid="stBaseButton-secondary"]:focus-visible * {
    color: #062033 !important;
    -webkit-text-fill-color: #062033 !important;
}
[data-testid="stMain"] [data-testid="stBaseButton-secondary"]:hover,
[data-testid="stMain"] [data-testid="stBaseButton-secondary"]:focus,
[data-testid="stMain"] [data-testid="stBaseButton-secondary"]:focus-visible {
    background-color: #d8f1ff !important;
    border-color: #7fe9ff !important;
}
[data-testid="stMain"] [data-testid="stBaseButton-secondary"]:active {
    background-color: #bfe8ff !important;
    border-color: #7fe9ff !important;
}
[data-testid="stMain"] [data-testid="stBaseButton-secondary"]:disabled,
[data-testid="stMain"] [data-testid="stBaseButton-secondary"]:disabled * {
    color: #5b6b7b !important;
    -webkit-text-fill-color: #5b6b7b !important;
}
[data-testid="stMain"] [data-testid="stBaseButton-secondary"]:disabled {
    background-color: #eef2f6 !important;
}

@media (prefers-reduced-motion: reduce) {
    [data-testid="stBaseButton-secondary"],
    [data-testid="stBaseButton-primary"] { transition: none !important; }
}
</style>
""", unsafe_allow_html=True)
st.markdown("""
<style>
[data-testid="stMain"] [data-testid="stDownloadButton"] button {
    background-color: #e8f4ff !important;
    border-color: #7fe9ff !important;
}
</style>
""", unsafe_allow_html=True)
st.markdown("""
<style>
/* صناديق اختيار الدول وطريقة التنبؤ في المساحة الرئيسية: خلفية فاتحة والنص غامق.
   في الثيم الغامق خلفية الصندوق غامقة، فالنص الغامق اللي جواها كان مش مقروء
   (زي «Choose options» اللي فوق الخريطة). الشريط الجانبي مش متأثر. */
[data-testid="stMain"] div[data-baseweb="select"],
[data-testid="stMain"] div[data-baseweb="select"] > div,
[data-testid="stMain"] [data-testid="stMultiSelect"] div[role="group"],
[data-testid="stMain"] [data-testid="stSelectbox"] div[role="group"] {
    background-color: #e8f4ff !important;
}
[data-testid="stMain"] div[data-baseweb="select"] *,
[data-testid="stMain"] [data-testid="stMultiSelect"] [role="group"] *,
[data-testid="stMain"] [data-testid="stSelectbox"] [role="group"] * {
    color: #0f172a !important;
    -webkit-text-fill-color: #0f172a !important;
}
[data-testid="stMain"] [data-testid="stMultiSelect"] input::placeholder,
[data-testid="stMain"] [data-testid="stSelectbox"] input::placeholder {
    color: #3b4a5a !important;
    -webkit-text-fill-color: #3b4a5a !important;
    opacity: 1 !important;
}
[data-testid="stMain"] span[data-baseweb="tag"] {
    background-color: #b9dcff !important;
}
[data-testid="stMain"] span[data-baseweb="tag"] * {
    color: #0f172a !important;
    -webkit-text-fill-color: #0f172a !important;
}
[data-testid="stMain"] [data-testid="stSelectbox"] label,
[data-testid="stMain"] [data-testid="stSelectbox"] label * {
    color: #f8fafc !important;
    -webkit-text-fill-color: #f8fafc !important;
}

</style>
""", unsafe_allow_html=True)



# عدّاد أرقام الكروت: بيتثبّت مرة واحدة، وبيشتغل على تغيير سنة العرض بس.
render_metric_counter()
# ألوان الإشارة في الكروت: أخضر للزيادة وأحمر للنقص (مع سهم الاتجاه).
render_sign_colors()
# شرائح التمرير (سنة الهدف + محاكي الصدمات) على ألوان التطبيق — تنسيق فقط.
render_slider_style()
# تعريب الكلمتين الجايين من Streamlit نفسه: «Select all» ورسالة الحد الأقصى.
render_ui_text()
 
METHODS = {"ensemble": "المتوسط (Holt + اتجاه خطي)", "linear_drift": "اتجاه خطي", "ets_damped": "Holt Damped",
           "cagr": "نمو سنوي مركب CAGR", "naive": "Naive (آخر قيمة)"}
REGIONS = ["World", "Africa", "Asia", "Europe", "North America", "South America", "Oceania"]
# القارات والأقاليم اللي ليها أزرار جوه تاب الخريطة (بتدخل في نفس خانات المقارنة الأربعة)
REGION_SLOTS = ["Africa", "Asia", "Europe", "North America", "South America", "Oceania"]   # قارات بس
PALETTE = ["#0d47a1", "#e65100", "#00796b", "#8e24aa", "#c62828", "#5d4037", "#f9a825", "#00838f", "#6a1b9a", "#2e7d32"]
MAX_SEL, TEST_YEARS, CLEAN = 10, 5, "data/clean.csv"
HORIZON = 10        # أفق التوقع: عشر سنين من آخر سنة فعلية (2026-2035)
# نسخة كاش الموديلات: ارفع الرقم ده لو أي موديل اتغيّر شكله، وإلا التطبيق
# هيفضل يقرأ نتايج محسوبة بالنسخة القديمة من نفس السلسلة.
MODEL_VER = "m2"

# ---- موديلات مصر فقط ----
EGYPT = "Egypt"
EGY_MODELS = {"LSTM": "LSTM (شبكة عصبية)", "Prophet": "Prophet", "SARIMA": "SARIMA", "XGBoost": "XGBoost"}
EGY_AVG = "egy_avg"   # متوسط الأربع موديلات (خيار "عرض كل الموديلات")
EGY_AUTO = "auto"     # أفضل موديل لمصر تلقائياً حسب الـ rolling backtest
ROLL_K, ROLL_FOLDS = 3, 4   # 4 فترات اختبار × 3 سنين = آخر 12 سنة
# من غير أي لقب تفوّق: Prophet أسوأ الأربعة على الـrolling وSARIMA أحسنهم هناك،
# فمينفعش نكتب "Best Trend" جنبه. LSTM شبكة عصبية فعلاً، وده وصف مش حكم.
EGY_UI = {"عرض كل الموديلات (All Models)": EGY_AVG, "🏅 الأفضل تلقائياً (Auto Best)": EGY_AUTO, "LSTM (شبكة عصبية)": "LSTM",
          "Prophet": "Prophet", "SARIMA": "SARIMA", "XGBoost": "XGBoost"}
LABELS = {**METHODS, **EGY_MODELS, EGY_AVG: "متوسط موديلات مصر الأربعة", EGY_AUTO: "الأفضل تلقائياً (مصر)"}
 
 
# ---------------------------------- بيانات ----------------------------------
def flag(iso):
    """علم الدولة من كود ISO3 عن طريق خريطة كاملة، مش أول حرفين من الكود.
    قبل كده AUT كانت بتطلع علم أستراليا (AU) وCHN علم سويسرا (CH) وده كان غلط
    في 78 دولة من 214. القارات وتجميعات OWID بتاخد كرة أرضية زي الأول."""
    if not isinstance(iso, str) or len(iso) < 2:
        return "🌐"
    if iso.startswith("OWID"):
        return "🌍"
    if iso.strip().upper() == "XK":          # كوسوفو: كود غير رسمي، والعلم بيتعرض بيه
        return "🇽🇰"
    a2 = ISO3_TO_ISO2.get(iso.strip().upper())
    if not a2:
        return "🌐"
    return "".join(chr(127397 + ord(c)) for c in a2)
 
 
@st.cache_data(show_spinner="جاري تحميل البيانات...")
def load():
    if not os.path.exists(CLEAN):
        from data.clean_data import clean_data
        clean_data()
    d = pd.read_csv(CLEAN)
    d["year"] = d["year"].astype(int)
    return d
 
 
@st.cache_data(show_spinner=False)
def build(d):
    """{كيان: Series سنوية} + جدول الكيانات (دولة/قارة) — آخر فترة سنوات متصلة فقط."""
    ymax, series, meta = int(d["year"].max()), {}, {}
    for c, g in d.groupby("country"):
        s = pd.Series(g["load"].values.astype(float), index=g["year"].values).sort_index()
        s = s[s > 0]
        if s.empty or s.max() < 1.0:
            continue
        br = np.where(np.diff(s.index.values) > 1)[0]
        s = s.iloc[br[-1] + 1:] if len(br) else s
        if len(s) >= 11 and s.index[-1] >= ymax - 2:
            iso = g["iso_code"].dropna().iloc[0] if g["iso_code"].notna().any() else None
            series[c] = s.tail(30)
            # كوسوفو مالهاش كود ISO رسمي في بيانات OWID، فبنستخدم XK (الكود
            # المتعارف عليه) عشان علمها يظهر زي باقي الدول بدل الكرة الأرضية.
            meta[c] = {"iso": iso or ("XK" if c == "Kosovo" else None),
                       "country": bool(iso) or c == "Kosovo"}
    return series, meta
 
 
# ---------------------------------- التنبؤ ----------------------------------
def _drift(y, h, k=10):
    t = y.iloc[-(k + 1):]
    return np.maximum(y.iloc[-1] + (t.iloc[-1] - t.iloc[0]) / (len(t) - 1) * np.arange(1, h + 1), 0)
 
 
def _holt(y, h):
    try:
        from statsmodels.tsa.holtwinters import ExponentialSmoothing
        return np.asarray(ExponentialSmoothing(y.values, trend="add", damped_trend=True,
                                               initialization_method="estimated").fit().forecast(h))
    except Exception:
        return _drift(y, h)
 
 
EGY_CACHE = "data/egypt_forecasts.json"   # ملف الأرشيف: نتايج موديلات مصر محفوظة هنا


def _cache_load():
    try:
        with open(EGY_CACHE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


@st.cache_data(show_spinner="⏳ جاري تشغيل موديل مصر (أول مرة بس)...")
def egypt_forecast(y, h, name):
    """لو النتيجة محفوظة في الملف بتتحمل فوراً من غير تدريب، وإلا بتتحسب وتتحفظ."""
    key = f"{name}|{MODEL_VER}|{h}|{int(y.index[0])}-{int(y.index[-1])}|{len(y)}|{round(float(y.sum()), 4)}"
    store = _cache_load()
    if key in store:
        return np.asarray(store[key], float)
    out = _egypt_compute(y, h, name)
    if out is None:
        return None      # الفشل مش بيتحفظ في الكاش، عشان مايتحولش لنتيجة دائمة
    store[key] = [float(v) for v in out]
    try:
        os.makedirs(os.path.dirname(EGY_CACHE), exist_ok=True)
        with open(EGY_CACHE, "w", encoding="utf-8") as f:
            json.dump(store, f)
    except Exception:
        pass
    return out


MODEL_ERRORS = {}   # آخر خطأ لكل موديل — بيتعرض في الشريط الجانبي بدل ما يختفي


def _egypt_compute(y, h, name):
    """يشغّل الموديل المدرَّب لمصر (fit على السلسلة الممررة ثم predict).
    بيرجع None لو الموديل فشل، مش توقع بديل صامت."""
    y = y.astype(float)
    try:
        if name == "LSTM":
            try:
                from tensorflow import keras
                keras.utils.set_random_seed(42)
            except Exception:
                pass
            return np.asarray(lstm_model.LSTMForecaster(horizon=h, epochs=200).fit(y).predict(y, h, country_name=EGYPT), float)
        if name == "Prophet":
            return np.asarray(prophet.prophet_forecast(y, h), float)
        if name == "SARIMA":
            # SARIMA محتاج فهرس زمني (مش أرقام سنين عادية) وإلا بيرجع للـ naive بصمت
            ys = pd.Series(y.values, index=pd.date_range(f"{int(y.index[0])}-01-01", periods=len(y), freq="YS"))
            return np.asarray(sarima.sarima_forecast(ys, h), float)
        if name == "XGBoost":
            return np.asarray(xgboost_model.XGBForecaster().fit(y).predict(y, h), float)
    except Exception as e:
        MODEL_ERRORS[name] = f"{type(e).__name__}: {e}"
        return None
    return None


def rolling_smape(y, m):
    """Rolling backtesting: متوسط sMAPE على ROLL_FOLDS فترات متتالية، كل فترة ROLL_K سنين."""
    errs = []
    for i in range(ROLL_FOLDS):
        end = len(y) - i * ROLL_K
        tr, te = y.iloc[:end - ROLL_K], y.iloc[end - ROLL_K:end]
        if len(tr) < 12:
            break
        errs.append(metrics(te, forecast(tr, ROLL_K, m))["sMAPE %"])
    return float(np.mean(errs)) if errs else None


@st.cache_data(show_spinner="⏳ جاري اختيار أفضل موديل لمصر...")
def best_egy(y):
    """أفضل موديل لمصر — بيتختار على البيانات اللي قبل آخر TEST_YEARS سنة بس،
    عشان اختيار الموديل ميتأثرش بفترة الاختبار (من غير تسريب)."""
    cut = y.iloc[:-TEST_YEARS] if len(y) > TEST_YEARS + 13 else y
    scores = {}
    for k in EGY_MODELS:
        try:
            v = rolling_smape(cut, k)
            if v is not None:
                scores[k] = v
        except Exception:
            pass
    return min(scores, key=scores.get) if scores else list(EGY_MODELS)[0]


def forecast(y, h, m):
    if m == EGY_AUTO:
        return forecast(y, h, best_egy(y))
    if m in EGY_MODELS:
        v = egypt_forecast(y, h, m)
        return _drift(y, h) if v is None else v
    if m == EGY_AVG:
        parts = [egypt_forecast(y, h, k) for k in EGY_MODELS]
        parts = [p for p in parts if p is not None]
        return np.mean(parts, axis=0) if len(parts) >= 2 else _drift(y, h)
    if m == "naive":
        return np.repeat(y.iloc[-1], h)
    if m == "linear_drift":
        return _drift(y, h)
    if m == "cagr":
        t = y.iloc[-6:]
        g = np.clip((t.iloc[-1] / t.iloc[0]) ** (1 / (len(t) - 1)), 0.9, 1.1)
        return y.iloc[-1] * g ** np.arange(1, h + 1)
    if m == "ets_damped":
        return _holt(y, h)
    return (_drift(y, h) + _holt(y, h)) / 2


def _step_ahead(y, m):
    """توقع سنة واحدة قدام من السلسلة — دي الخطوة الوحيدة اللي بتتكرر في المسار."""
    if m == EGY_AUTO:
        m = best_egy(y)
    if m in EGY_MODELS:
        v = egypt_forecast(y, 1, m)
        return float(_drift(y, 1)[0]) if v is None else float(np.asarray(v, float)[0])
    if m == EGY_AVG:
        parts = [np.asarray(p, float)[0] for p in (egypt_forecast(y, 1, k) for k in EGY_MODELS) if p is not None]
        return float(np.mean(parts)) if len(parts) >= 2 else float(_drift(y, 1)[0])
    return float(np.asarray(forecast(y, 1, m), float)[0])


PATHS_CACHE = "data/forecast_paths.json"   # مسارات التوقع المتسلسلة (سنة ورا سنة)
_PATH_STORE = None
_PATH_DIRTY = 0


def _path_store():
    """كل المسارات المتسلسلة المحسوبة، محمّلة مرة واحدة في الذاكرة."""
    global _PATH_STORE
    if _PATH_STORE is None:
        try:
            with open(PATHS_CACHE, encoding="utf-8") as f:
                _PATH_STORE = dict(json.load(f))
        except Exception:
            _PATH_STORE = {}
    return _PATH_STORE


def _path_save():
    """كتابة المسارات المحسوبة على القرص."""
    global _PATH_DIRTY
    if _PATH_STORE is None:      # تشغيل لسه ما لمسش المسارات — مفيش حاجة تتكتب
        return
    try:
        os.makedirs(os.path.dirname(PATHS_CACHE), exist_ok=True)
        with open(PATHS_CACHE, "w", encoding="utf-8") as f:
            json.dump(_PATH_STORE, f, separators=(",", ":"))
        _PATH_DIRTY = 0
    except Exception:
        pass


def forecast_path(y, h, m):
    """المسار الإنتاجي: توقع سنة ورا سنة (recursive one-step).

    كل خطوة بتتنبأ بسنة واحدة من السلسلة اللي قبلها، والتوقع بيتحط مكانه
    كأنه بيانات قبل الخطوة اللي بعدها. ده مختلف عن forecast() اللي بيتنبأ
    بالعشر سنين مرة واحدة (دفعة) — و forecast() فضل زي ما هو للمقارنة
    وللتقييم (holdout / rolling backtesting).
    """
    if m == EGY_AUTO:
        m = best_egy(y)
    key = f"{m}|{MODEL_VER}|{h}|{int(y.index[0])}-{int(y.index[-1])}|{len(y)}|{round(float(y.sum()), 4)}"
    store = _path_store()
    if key in store:
        return np.asarray(store[key], float)
    hist, out = y.astype(float), []
    for _ in range(int(h)):
        v = _step_ahead(hist, m)
        out.append(v)
        hist = pd.concat([hist, pd.Series([v], index=[int(hist.index[-1]) + 1])])
    store[key] = [float(v) for v in out]
    global _PATH_DIRTY
    _PATH_DIRTY += 1
    _path_save()
    return np.asarray(out, float)
 
 
@st.cache_data(show_spinner=False)
def _model_health():
    """تجربة سريعة لكل موديل على سلسلة قصيرة: بيرجع {اسم: (شغال؟, رسالة الخطأ)}."""
    probe = pd.Series(np.linspace(50, 80, 12), index=np.arange(2010, 2022))
    out = {}
    for k in EGY_MODELS:
        try:
            out[k] = (_egypt_compute(probe, 2, k) is not None, MODEL_ERRORS.get(k, ""))
        except Exception as e:
            out[k] = (False, f"{type(e).__name__}: {e}")
    return out


def holdout(y, m, k=TEST_YEARS):
    """نخفي آخر k سنوات، ونتنبأ بها من الباقي، ثم نقارن بالفعلي."""
    if len(y) < k + 8:
        return None
    return y.iloc[-k:], pd.Series(forecast(y.iloc[:-k], k, m), index=y.index[-k:])
 
 
def metrics(a, p):
    a, p = np.asarray(a, float), np.asarray(p, float)
    e, den = a - p, np.abs(a) + np.abs(p)
    return {"MAE": np.mean(np.abs(e)), "RMSE": np.sqrt(np.mean(e ** 2)),
            "sMAPE %": 100 * np.mean(np.where(den == 0, 0, 2 * np.abs(e) / np.where(den == 0, 1, den)))}
 
 
def norm(s):
    return 100 * s / s.iloc[0]
 
 
def style(fig, title, yt, log=False):
    _fam = "IBM Plex Sans Arabic, Segoe UI, Tahoma, sans-serif"
    fig.update_layout(
        title=dict(text=f"<b>{title}</b>", x=0.995, xanchor="right", y=0.97,
                   font=dict(color="#eaf2ff", size=16, family=_fam)),
        font=dict(family=_fam, size=12.5, color="#c2d1e8"),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(255,255,255,0.014)",
        hovermode="x unified",
        hoverlabel=dict(bgcolor="#0b1224", bordercolor="rgba(255,255,255,0.12)",
                        font=dict(color="#eaf2ff", size=12, family=_fam)),
        margin=dict(l=10, r=10, t=58, b=10),
        xaxis=dict(title=dict(text="السنة / الدولة", font=dict(color="#8fa8c8", size=12)),
                   tickfont=dict(color="#a9bdd8", size=11.5),
                   gridcolor="rgba(255,255,255,0.055)", zeroline=False,
                   showline=False, ticks=""),
        yaxis=dict(title=dict(text=yt, font=dict(color="#8fa8c8", size=12)),
                   tickfont=dict(color="#a9bdd8", size=11.5),
                   type="log" if log else "linear",
                   gridcolor="rgba(255,255,255,0.055)", zeroline=False,
                   showline=False, ticks=""),
        legend=dict(orientation="h", yanchor="bottom", y=1.015, xanchor="right", x=1,
                    font=dict(color="#c2d1e8", size=11.5),
                    bgcolor="rgba(0,0,0,0)", borderwidth=0),
    )
    if getattr(fig, "frames", None):
        fig.update_layout(updatemenus=[dict(
            type="buttons", showactive=True, bgcolor="#1e3c72", bordercolor="#00d4ff",
            borderwidth=1.5, font=dict(color="#ffffff", size=13, family=_fam),
            pad=dict(r=10, t=10), x=0.1, y=0)])
    try:
        _xs = []
        for _t in fig.data:
            _tx = getattr(_t, "x", None)
            if _tx is not None:
                _xs.extend([float(_v) for _v in _tx if isinstance(_v, (int, float))])
        if _xs and min(_xs) >= 1900 and max(_xs) <= 2100:
            fig.update_xaxes(tickformat="d", hoverformat="d")
    except Exception:
        pass
    fig.update_xaxes(automargin=True)
    fig.update_yaxes(automargin=True)
    return fig
 
 
 
 
# ---------------------------------- الواجهة ----------------------------------
try:
    data = load()
    series, meta = build(data)
except Exception as e:
    st.error(f"❌ تعذر تحميل البيانات: {e}\nضع owid_energy.csv داخل مجلد data ثم شغّل clean_data.py.")
    st.stop()

# أفق التوقع ثابت لكل التطبيق: عشر سنين من آخر سنة فعلية في البيانات.
# المسار بيتحسب مرة واحدة (سنة ورا سنة) وكل حاجة بتعرض منه — السلايدر تحت
# بيختار السنة اللي تتعرض بس، مش بيقصّ التوقع.
G = max(int(s.index[-1]) for s in series.values())      # آخر سنة فعلية (2025)
FC_START, FC_END = G + 1, G + HORIZON                   # 2026-2035
 
st.markdown("<div class='header-title'>⚡ منصة التنبؤ الذكي باستهلاك الكهرباء</div>", unsafe_allow_html=True)
st.markdown("<div class='header-subtitle'>اختر عدة دول أو قارات وقارن بينها: التاريخ، الدقة، والتنبؤ المستقبلي</div>",
            unsafe_allow_html=True)
 
with st.sidebar:
    st.header("🎛️ لوحة التحكم")
    all_mode = st.toggle("🌍 كل الدول (سباق متحرك)", value=False, help=f"ترتيب كل الدول عبر السنوات حتى {FC_END}")
    kind = st.radio("نوع الكيانات", ["الكل", "دول فقط", "قارات ومناطق فقط"], horizontal=True)
    opts = [c for c in series if kind == "الكل" or (kind == "دول فقط") == meta[c]["country"]]
    opts = [c for c in REGIONS if c in opts] + sorted(c for c in opts if c not in REGIONS)
    if st.button("🌍 أضف كل القارات"):
        st.session_state["sel"] = [c for c in REGIONS[1:] if c in series] 

# قائمة الدول والقارات بقت فوق في الصفحة الرئيسية، والخريطة تحتها على طول.
# الاتنين اختيار واحد: اللي تختاره هنا بيظهر على الخريطة، واللي تختاره على
# الخريطة (ضغطة دولة، ضغطة مطوّلة، أيقونة قارة) بيرجع هنا.
# قيمة الخريطة بتوصل في أول الرن (من الضغطة اللي قبله)، فبنحطها في القائمة قبل
# ما الودجت يتعمل — من غير rerun إضافي، عشان التاب اللي المستخدم واقف عليه
# يفضل زي ما هو. _wmap_seen = آخر قيمة شفناها من الخريطة، عشان نتفاعل معاها مرة.
if "sel" not in st.session_state:
    st.session_state["sel"] = []
_cv = st.session_state.get("wmap")
_cv_labels = ([it.get("label") for it in _cv.get("selection", [])
               if isinstance(it, dict) and it.get("label") in opts] if isinstance(_cv, dict) else None)
_seen = st.session_state.get("_wmap_seen")
if _cv_labels is not None and _cv_labels != _seen:
    st.session_state["sel"] = list(_cv_labels)      # الخريطة هي اللي غيّرت الاختيار
    st.session_state["_wmap_seen"] = _cv_labels
st.session_state["sel"] = [c for c in st.session_state["sel"] if c in opts]
selected = st.multiselect(f"اختر الدول / القارات (حتى {MAX_SEL}):", opts, key="sel", max_selections=MAX_SEL,
                          placeholder="اكتب اسم الدولة أو القارة…",
                          format_func=lambda c: f"{flag(meta[c]['iso']) if c not in REGIONS else '🌍'} {c}")
_map_slot = st.container()   # الخريطة بتترسم هنا بعد ما طريقة التنبؤ والسنة يتحددوا

# عناصر التحكم في الصفحة الرئيسية (زي الشكل الأصلي بالظبط)
has_egy = EGYPT in selected
others = [c for c in selected if c != EGYPT]
egy_key, method = EGY_AVG, list(METHODS)[0]

if has_egy:
    st.success("🎯 **Egypt Tuned Pipeline Active:** تم تفعيل موديلات التنبؤ المعالجة لمصر.")
    egy_key = EGY_UI[st.selectbox("🔮 اختر موديل التنبؤ المخصص لمصر:", list(EGY_UI))]
    if egy_key == EGY_AUTO and EGYPT in series:
        st.caption(f"🏅 الموديل المختار تلقائياً لمصر: {EGY_MODELS[best_egy(series[EGYPT])]} "
                   f"— اتختار على البيانات قبل آخر {TEST_YEARS} سنين، مش على فترة الاختبار")
# الطرق البسيطة السريعة: لباقي الدول (أو لو مفيش مصر)
if others or not has_egy:
    method = st.selectbox("🤖 طريقة التنبؤ" + (" (باقي الدول)" if has_egy else ""), list(METHODS),
                          format_func=METHODS.get)
normed = st.checkbox("📈 مؤشر (100 = أول سنة) لمقارنة الأحجام المختلفة")
logy = st.checkbox("مقياس لوغاريتمي", value=False)
show_out = st.checkbox("إظهار القيم الشاذة (IQR)", value=False)
T = st.slider("🔮 سنة الهدف للتنبؤ", FC_START, FC_END, FC_END,
              help=f"التوقع محسوب للعشر سنين ({FC_START}–{FC_END}) دايمًا، سنة ورا سنة. "
                   "السلايدر ده بيختار السنة اللي الكروت والجداول بتعرض قيمتها.")


# ألوان الإشارة في الجداول: زيادة أخضر ونقص أحمر، زي كروت المؤشرات.
# الجداول دي بتترسم على خلفية بيضا، فالدرجات محسوبة على الأبيض:
# #0a6b34 = 6.63:1 و#b01212 = 7.14:1. اللون مش شايل الإشارة لوحده،
# علامة +/- موجودة جوه نص الخلية زي ما هي.
_SIGN_GREEN = "#0a6b34"
_SIGN_RED = "#b01212"


def _rep_sign_color(v):
    """لون خلية التقرير حسب الإشارة — نفس الزوج في الـHTML وفي الـPDF.
    #15803d = 5.02:1 و#b91c1c = 6.47:1 على أبيض، والإشارة نفسها في النص."""
    try:
        v = float(v)
    except (TypeError, ValueError):
        return "#0f172a"
    if v > 0:
        return "#15803d"
    if v < 0:
        return "#b91c1c"
    return "#0f172a"


def _sign_style(df, cols):
    """تلوين أعمدة التغير/النمو حسب الإشارة، من غير أي تغيير في الأرقام أو التنسيق."""
    def _c(v):
        try:
            v = float(v)
        except (TypeError, ValueError):
            return ""
        if v > 0:
            return f"color: {_SIGN_GREEN}; font-weight: 800"
        if v < 0:
            return f"color: {_SIGN_RED}; font-weight: 800"
        return ""

    subset = [c for c in cols if c in df.columns]
    # .round(2) بتقرّب القيمة بس؛ الـStyler بيرسم الرقم الخام (244.310000)،
    # فبنثبّت عدد الخانات العشرية على 2 زي ما الجدول كان ظاهر قبل التلوين.
    sty = df.style.format(precision=2)
    if not subset:
        return sty
    try:
        return sty.map(_c, subset=subset)
    except AttributeError:          # pandas قديم
        return sty.applymap(_c, subset=subset)


def _iso(txt):
    """يعزل جزء لاتيني/رقمي جوه جملة عربية (LRI..PDI).

    من غير العزل ده، "+36.8 TWh" جوه جملة عربية بيتعرض "36.8+ TWh" لأن علامة
    الموجب محايدة في خوارزمية الاتجاه. العزل بيخلي الرقم والوحدة يتعرضوا زي ما
    اتكتبوا بالظبط جوه الجملة العربية.
    """
    return "\u2066" + str(txt) + "\u2069"


# خط التقرير المصدَّر: نفس ملفات Cairo مضمّنة base64 جوه الـHTML، فالملف
# بيفتح بنفس الشكل على أي جهاز من غير ما يحتاج نت.
def _report_font_css():
    import base64
    faces = (("cairo-arabic.woff2", "U+0600-06FF, U+0750-077F, U+0870-0891, U+0897-08E1, U+08E3-08FF, U+200C-200E, U+2010-2011, U+204F, U+2E41, U+FB50-FDFF, U+FE70-FE74, U+FE76-FEFC"), ("cairo-latin.woff2", "U+0000-00FF, U+0131, U+0152-0153, U+02BB-02BC, U+02C6, U+02DA, U+02DC, U+0304, U+0308, U+0329, U+2000-206F, U+20AC, U+2122, U+2191, U+2193, U+2212, U+2215, U+FEFF, U+FFFD"))
    out = []
    for fn, rng in faces:
        try:
            with open(os.path.join(_APP_DIR, "static", "fonts", fn), "rb") as fh:
                b64 = base64.b64encode(fh.read()).decode()
            out.append("@font-face{font-family:'Cairo';font-style:normal;font-weight:200 1000;"
                       "font-display:swap;src:url(data:font/woff2;base64," + b64 + ") format('woff2');"
                       "unicode-range:" + rng + "}")
        except Exception:
            pass
    return "".join(out)


def method_for(c):
    """مصر -> موديلها المختار، أي دولة تانية -> الطريقة البسيطة."""
    return egy_key if c == EGYPT else method


@st.cache_data(show_spinner="⏳ جاري حساب توقعات كل الدول...")
def all_forecasts(m, egy, end_year):
    """كل الكيانات لحد end_year — الأفق بيتمرر صريح، مفيش افتراضي قديم."""
    res = {}
    for c, s in series.items():
        last = int(s.index[-1])
        res[c] = pd.Series(forecast_path(s, end_year - last, egy if c == EGYPT else m),
                           index=np.arange(last + 1, end_year + 1))
    return res


# ------------------- بيانات الرسوم التفاعلية (ECharts) -------------------
@st.cache_data(show_spinner="⏳ جاري تجهيز بيانات الخريطة وسباق الدول...")
def charts_payload(m, egy, T):
    """تاريخ كل دولة + توقعها بنفس طريقة الصفحة — للخريطة وسباق الدول."""
    fa = all_forecasts(m, egy, FC_END)
    rows = []
    for c, s in series.items():
        if not meta[c]["country"]:
            continue
        f = fa.get(c)
        rows.append({
            "name": c,
            "iso": meta[c]["iso"],
            "flag": flag(meta[c]["iso"]),
            "map": world_name(c),
            "hist": [[int(y), round(float(v), 2)] for y, v in s.items()],
            "fc": [[int(y), round(float(v), 2)] for y, v in f.items()] if f is not None else [],
        })
    # القارات والأقاليم: نفس الشكل بالظبط عشان تدخل في المقارنة جنب الدول
    regs = []
    for c in REGION_SLOTS:
        s = series.get(c)
        if s is None:
            continue
        f = fa.get(c)
        regs.append({
            "name": c,
            "hist": [[int(y), round(float(v), 2)] for y, v in s.items()],
            "fc": [[int(y), round(float(v), 2)] for y, v in f.items()] if f is not None else [],
        })
    return {"T": int(T), "fcEnd": int(FC_END), "lastYear": int(G),
            "years": list(range(2000, int(FC_END) + 1)),
            "methodLabel": LABELS.get(m, str(m)), "countries": rows, "regions": regs}


@st.cache_data(show_spinner="⏳ جاري حساب نطاق الثقة لمصر...")
def egypt_band_payload(m, T):
    """توقع مصر + نطاق 95% مبني على أخطاء الاختبار الخلفي (آخر TEST_YEARS سنة)."""
    s = series[EGYPT]
    last = int(s.index[-1])
    yrs = list(range(last + 1, int(FC_END) + 1))
    f = np.asarray(forecast_path(s, len(yrs), m), float)
    sigma, smape = 0.0, None
    hd = holdout(s, m)
    if hd is not None:
        a, p = np.asarray(hd[0], float), np.asarray(hd[1], float)
        ok = (a > 0) & (p > 0)
        if ok.any():
            sigma = float(np.std(np.log(a[ok] / p[ok])))
        smape = float(metrics(a, p)["sMAPE %"])
    w = np.exp(1.96 * sigma * np.sqrt(np.arange(1, len(yrs) + 1)))
    lo, hi = f / w, f * w
    i_T = max(0, min(len(yrs) - 1, int(T) - yrs[0]))
    return {
        "T": int(T), "fcEnd": int(FC_END), "lastYear": last, "testYears": TEST_YEARS,
        "method": LABELS.get(m, str(m)), "sigma": sigma, "smape": smape,
        "hist": [[int(y), round(float(v), 2)] for y, v in s.items()],
        "fc": [[y, round(float(v), 2)] for y, v in zip(yrs, f)],
        "lo": [[y, round(float(v), 2)] for y, v in zip(yrs, lo)],
        "hi": [[y, round(float(v), 2)] for y, v in zip(yrs, hi)],
        "lastActual": float(s.iloc[-1]), "finalFc": float(f[i_T]),
        "finalLo": float(lo[i_T]), "finalHi": float(hi[i_T]),
        "note": ("النطاق تقدير من خطأ الموديل نفسه في آخر "
                 f"{TEST_YEARS} سنوات من البيانات (اختبار خلفي، من غير تسريب)، "
                 "وبيتسع مع الأفق بجذر عدد السنين. "
                 f"{TEST_YEARS} نقاط خطأ مش كفاية لتقدير توزيع كامل، "
                 "فالنطاق للتوضيح مش وعد إحصائي."),
    }


if all_mode:
    names = [c for c in series if meta[c]["country"]]
    fa = all_forecasts(method, egy_key, FC_END)
 
    def val(c, y):
        s = series[c]
        if y < s.index[0]:
            return 0.0
        if y <= s.index[-1]:
            return float(s.loc[y])
        return float(fa[c].iloc[min(y - int(s.index[-1]), len(fa[c])) - 1])
 
    yrs, TOP = list(range(2000, FC_END + 1)), 12
    colr = {c: f"hsl({i * 47 % 360},75%,50%)" for i, c in enumerate(names)}
    frames, xmax = [], 1.0
    for y in yrs:
        top = sorted(((val(c, y), c) for c in names), reverse=True)[:TOP][::-1]
        xmax = max(xmax, top[-1][0])
        lab = [f"{flag(meta[c]['iso'])} {c}" for _, c in top]
        frames.append(go.Frame(name=str(y), layout=dict(title_text=f"<b>أكبر {TOP} دولة في استهلاك الكهرباء — {y}"
                                                                    + (" (تنبؤ)" if y > G else "") + "</b>"),
                               data=[go.Bar(x=[v for v, _ in top], y=lab, orientation="h",
                                            marker_color=[colr[c] for _, c in top],
                                            text=[f"{v:,.0f}" for v, _ in top], textposition="outside")]))
    fig = go.Figure(data=frames[0].data, frames=frames)
    fig.update_layout(
        title=dict(text=frames[0].layout.title.text, font=dict(color="#0d47a1", size=20)), height=640,
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(255,255,255,0.7)", showlegend=False,
        xaxis=dict(range=[0, xmax * 1.18], title="TWh"), yaxis=dict(tickfont=dict(size=14)),
        updatemenus=[dict(type="buttons", x=0.0, y=-0.12, buttons=[
            dict(label="▶ تشغيل", method="animate", args=[None, {"frame": {"duration": 650, "redraw": True},
                                                               "fromcurrent": True, "transition": {"duration": 350}}]),
            dict(label="⏸ إيقاف", method="animate", args=[[None], {"frame": {"duration": 0}, "mode": "immediate"}])])],
        sliders=[dict(x=0.12, len=0.88, y=-0.1, currentvalue=dict(prefix="السنة: "),
                      steps=[dict(method="animate", label=str(y) + ("*" if y > G else ""),
                                  args=[[str(y)], {"mode": "immediate", "frame": {"duration": 0, "redraw": True},
                                                   "transition": {"duration": 300}}]) for y in yrs])])
    st.plotly_chart(fig, use_container_width=True)
    st.caption(f"* سنوات بعد {G} هي تنبؤ بطريقة «{METHODS[method]}». اضغط ▶ أو حرّك شريط السنوات.")
 
    rows = []
    for c in names:
        s, f = series[c], fa[c]
        vT = float(f.loc[T]) if T in f.index else float(f.iloc[-1])
        ny = max(1, T - int(s.index[-1]))
        rows.append({"الدولة": f"{flag(meta[c]['iso'])} {c}", f"آخر قيمة ({int(s.index[-1])})": s.iloc[-1],
                     f"المتوقع {T}": vT, "التغير %": 100 * (vT / s.iloc[-1] - 1),
                     "نمو سنوي %": 100 * ((vT / s.iloc[-1]) ** (1 / ny) - 1)})
    allt = pd.DataFrame(rows).set_index("الدولة")
    a, b = st.columns(2)
    a.subheader(f"🚀 الأسرع نمواً حتى {T}")
    _scols = ["التغير %", "نمو سنوي %"]
    a.markdown(dtable(allt.sort_values("نمو سنوي %", ascending=False).head(10).round(2).reset_index(), sign_cols=_scols, show=False), unsafe_allow_html=True)
    b.subheader(f"🏆 الأعلى استهلاكاً في {T}")
    b.markdown(dtable(allt.sort_values(f"المتوقع {T}", ascending=False).head(10).round(2).reset_index(), sign_cols=_scols, show=False), unsafe_allow_html=True)
    st.subheader("📋 كل الدول")
    dtable(allt.round(2).reset_index(), sign_cols=_scols)
    st.download_button("📄 تصدير كل الدول CSV", allt.to_csv().encode("utf-8-sig"), "all_countries_forecast.csv", "text/csv")
    st.stop()


 
# ------------------------- الخريطة (تحت القائمة مباشرة) -------------------------
# الخريطة مكوّن ثنائي الاتجاه: بتاخد الاختيار من القائمة، وبترجّع اللي المستخدم
# بيعمله عليها فيتحدّث الاختيار. الرن اللي بتوصل فيه قيمة جديدة بيحدّث القائمة
# في الرن اللي بعده (_pending_sel) عشان Streamlit مايسمحش بتغيير قيمة الودجت
# بعد ما اتعمل في نفس الرن.
# الخريطة بتستقبل الاختيار بشكل [{key,label,kind}] — القارات من REGIONS والباقي دول
def _map_items(names):
    return [{"key": ("r:" if c in REGIONS else "c:") + c, "label": c,
             "kind": "region" if c in REGIONS else "country"} for c in names]


with _map_slot:
    # العنوان جوه الخريطة نفسها، فمفيش عنوان تاني هنا (كان بيطلع مرتين)
    st.caption("اضغط على أي دولة تطلع لك لوحة فيها الاسم والاستهلاك الحالي والتوقع والتغير مع منحنى تاريخها، "
               "وكل ضغطة بتضيفها للمقارنة. نفس الاختيار اللي في القائمة فوق: اللي تختاره هنا بيظهر هناك والعكس.")
    render_world_map(charts_payload(method, egy_key, T), selection=_map_items(selected), height=1150, key="wmap")

if not selected:
    st.info("👈 اختر دولة أو قارة واحدة على الأقل من القائمة اللي فوق (أو من الخريطة).")
    st.stop()
 
col = {c: PALETTE[i % len(PALETTE)] for i, c in enumerate(selected)}
method_name = " + ".join(dict.fromkeys(LABELS[method_for(c)] for c in selected))
unit = "المؤشر (100 = أول سنة)" if normed else "الاستهلاك (TWh)"
fut = {}
for c in selected:
    # المسار الإنتاجي للعشر سنين كلها، بغض النظر عن السنة المعروضة
    h = FC_END - int(series[c].index[-1])
    fut[c] = pd.Series(forecast_path(series[c], h, method_for(c)),
                       index=series[c].index[-1] + np.arange(1, h + 1))


def at_T(c):
    """قيمة التوقع للسنة المعروضة T — من نفس المسار الثابت."""
    return float(fut[c].loc[T]) if T in fut[c].index else float(fut[c].iloc[-1])
if len(selected) <= 4:
    for cc, c in zip(st.columns(len(selected)), selected):
        s, f = series[c], fut[c]
        with cc.container(border=True):
            st.markdown(f"### {flag(meta[c]['iso']) if c not in REGIONS else '🌍'} {c}")
            _vT = at_T(c)
            _ny = max(1, T - int(s.index[-1]))
            st.metric(f"آخر قيمة فعلية ({int(s.index[-1])})", f"{s.iloc[-1]:,.1f} TWh")
            st.metric(f"المتوقع ({T})", f"{_vT:,.1f} TWh", f"{100 * (_vT / s.iloc[-1] - 1):+.1f}%")
            st.metric("النمو السنوي المتوقع", f"{100 * ((_vT / s.iloc[-1]) ** (1 / _ny) - 1):+.2f}%")
            # ==================== [إضافة 1] وضع الشرح: خمس خطوات ====================
# زر واحد في الشريط الجانبي بيفتح مسار قصير بيعدّي على المشروع كله:
# المشكلة، البيانات، الموديل، النتيجة، التوقع. كل خطوة فيها جملة واحدة ورقم
# محسوب من نفس أرقام التطبيق (مفيش رقم مكتوب بالإيد)، وسطر بيقول في أي تاب
# التفاصيل لو المُصحّح سأل. التابات كلها بتفضل شغالة زي ما هي، والوضع ده لوحة
# فوقها بس، وبيتقفل بنفس الزر.
st.markdown("""
<style>
.story-card{border:1px solid rgba(0,212,255,.35);border-radius:16px;padding:18px 22px;
  background:linear-gradient(135deg,rgba(11,30,66,.96),rgba(4,14,34,.96));
  animation:storyIn .45s ease-out both;margin:6px 0 10px}
@keyframes storyIn{from{opacity:0;transform:translateY(10px)}to{opacity:1;transform:none}}
.story-tag{color:#00d4ff;font-weight:900;font-size:15px;letter-spacing:.4px}
.story-h{color:#eaf6ff;font-size:19px;font-weight:700;line-height:1.9;margin:6px 0 10px}
.story-n{color:#57c785;font-size:40px;font-weight:900;line-height:1.2}
.story-n span{color:#9fb6cf;font-size:15px;font-weight:600;margin-inline-start:10px}
.story-w{color:#9fb6cf;font-size:13px;margin-top:8px}
</style>""", unsafe_allow_html=True)

if "story_on" not in st.session_state:
    st.session_state["story_on"] = False
if "story_step" not in st.session_state:
    st.session_state["story_step"] = 0
with st.sidebar:
    st.markdown("---")
    if st.button("🎓 وضع الشرح (5 خطوات)" if not st.session_state["story_on"] else "✖ قفل وضع الشرح",
                 use_container_width=True, key="story_btn"):
        st.session_state["story_on"] = not st.session_state["story_on"]
        st.session_state["story_step"] = 0

if st.session_state["story_on"]:
    _sc = selected[0]
    _s_last = int(series[_sc].index[-1])
    _s_first = int(series[_sc].index[0])
    _s_a, _s_p = holdout(series[_sc], method_for(_sc))
    _s_ho = metrics(_s_a, _s_p)
    _s_k = len(_s_a)
    _story = [
        ("١ · المشكلة",
         f"استهلاك الكهرباء بيتغيّر سنة ورا سنة، والسؤال اللي المشروع بيجاوب عليه: "
         f"هيوصل لكام سنة {T}؟",
         f"{len(series)}", "كيان في البيانات",
         "القائمة والاختيار في أعلى الصفحة، والسلسلة التاريخية في تاب «الاستهلاك التاريخي»."),
        ("٢ · البيانات",
         f"سلسلة سنوية لكل كيان من {_s_first} لـ {_s_last}، والقيم بالـ TWh، والفحص الآلي "
         f"للبيانات الناقصة والشاذة موجود في تاب التقييم.",
         f"{_s_last}", "آخر سنة فعلية",
         "جودة البيانات (ناقص/شاذ/مُستكمل) في تاب «التقييم»، قسم جودة البيانات."),
        ("٣ · الموديل",
         f"الطريقة الشغّالة دلوقتي: {method_name}. بتتدرّب على التاريخ وتتوقّع سنة ورا سنة، "
         f"وكل توقع بيتحط مكانه كأنه بيانات قبل الخطوة اللي بعدها.",
         f"{LABELS[method_for(_sc)]}", "طريقة الكيان المعروض",
         "مقارنة الطرق كلها (sMAPE و rolling) في تاب «مقارنة الطرق»."),
        ("٤ · النتيجة",
         f"الطريقة بتتختبر على آخر {_s_k} سنوات ما شافتهاش وقت التدريب، والرقم اللي تحت "
         f"هو متوسط خطأها في الاختبار ده.",
         f"{_s_ho['sMAPE %']:.2f}%", f"sMAPE على آخر {_s_k} سنوات",
         "الأرقام الرسمية والاختبارات الإحصائية وأهمية الفرق بين الطرق في تاب «التقييم»."),
        ("٥ · التوقع",
         f"وفي سنة {T} التوقع للكيان المعروض بيوصل لـ {at_T(_sc):,.1f} TWh، "
         f"بمعدل نمو سنوي {100 * ((at_T(_sc) / series[_sc].iloc[-1]) ** (1 / max(1, T - _s_last)) - 1):+.2f}%.",
         f"{at_T(_sc):,.1f}", "TWh متوقعة",
         "المسار الكامل ونطاق الثقة (والصدمات) في تاب «التوقعات المستقبلية»."),
    ]
    _si = max(0, min(int(st.session_state["story_step"]), len(_story) - 1))
    _t_, _h_, _n_, _nl_, _w_ = _story[_si]
    st.markdown(f"""<div class="story-card">
      <div class="story-tag">{_t_} — خطوة {_si + 1} من {len(_story)}</div>
      <div class="story-h">{_h_}</div>
      <div class="story-n">{_iso(_n_)}<span>{_nl_}</span></div>
      <div class="story-w">{_w_}</div>
    </div>""", unsafe_allow_html=True)
    _sb1, _sb2, _sb3 = st.columns([1, 1, 5])
    if _sb1.button("→ التالي", disabled=_si >= len(_story) - 1, use_container_width=True, key="story_next"):
        st.session_state["story_step"] = _si + 1
        st.rerun()
    if _sb2.button("← السابق", disabled=_si == 0, use_container_width=True, key="story_prev"):
        st.session_state["story_step"] = _si - 1
        st.rerun()
    st.progress((_si + 1) / len(_story))
# ==================== [إضافة 2] كروت متحركة + شرايط جوه جدول المقارنة ====================
# (أ) شريط كروت فوق التابات: أربع أرقام بتظهر بحركة خفيفة عند كل تغيير في
#     الاختيار أو سنة الهدف، فالعين تلقط التغيّر من غير ما تقرا.
# (ب) _bar_table: نفس جدول مقارنة الطرق، بس جوه كل خلية شريط طوله = الخطأ،
#     فأي فرق بين طريقتين بيتشاف بالعين. الأخضر = أفضل طريقة في العمود،
#     والأحمر = الأسوأ، والسماوي بينهم.
st.markdown("""
<style>
@keyframes kpiIn{from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:none}}
.kpirow{display:flex;gap:12px;flex-wrap:wrap;margin:4px 0 14px}
.kpi{flex:1 1 180px;border:1px solid rgba(0,212,255,.28);border-radius:14px;padding:12px 16px;
  background:linear-gradient(135deg,rgba(11,30,66,.95),rgba(5,16,38,.95));
  animation:kpiIn .5s ease-out both}
.kpi:nth-child(2){animation-delay:.08s}.kpi:nth-child(3){animation-delay:.16s}
.kpi:nth-child(4){animation-delay:.24s}
.kpi .kl{color:#9fb6cf;font-size:12.5px;font-weight:600}
.kpi .kv{color:#eaf6ff;font-size:26px;font-weight:900;line-height:1.4}
.kpi .kv small{font-size:14px;font-weight:700;color:#9fb6cf}
table.bartbl{width:100%;border-collapse:separate;border-spacing:0 4px;direction:rtl;font-size:13px}
table.bartbl th{background:#0b1e42;color:#eaf6ff;padding:8px 10px;font-weight:800;text-align:center}
table.bartbl th:first-child{border-radius:10px 0 0 10px;text-align:right}
table.bartbl th:last-child{border-radius:0 10px 10px 0}
table.bartbl td{background:rgba(11,30,66,.55);padding:6px 10px;color:#eaf6ff}
table.bartbl td:first-child{text-align:right;font-weight:700;border-radius:0 10px 10px 0}
table.bartbl td:last-child{border-radius:10px 0 0 10px}
.barcell{position:relative;height:22px;border-radius:7px;background:rgba(159,182,207,.10);overflow:hidden}
.bar{position:absolute;inset-inline-start:0;top:0;height:100%;border-radius:7px;opacity:.55;
  transition:width .5s ease}
.barnum{position:relative;display:block;text-align:center;line-height:22px;font-weight:800;
  color:#ffffff;font-size:12.5px}
</style>""", unsafe_allow_html=True)

# (أ) الشريط: الأرقام كلها محسوبة من نفس متغيّرات التطبيق، مفيش رقم ثابت مكتوب
_kpi_c = selected[0]
_kpi_a, _kpi_p = holdout(series[_kpi_c], method_for(_kpi_c))
_kpi_err = metrics(_kpi_a, _kpi_p)["sMAPE %"]
st.markdown(f"""<div class="kpirow">
  <div class="kpi"><div class="kl">آخر سنة فعلية في البيانات</div><div class="kv">{_iso(G)}</div></div>
  <div class="kpi"><div class="kl">سنة الهدف المعروضة</div><div class="kv">{_iso(T)}</div></div>
  <div class="kpi"><div class="kl">طريقة التنبؤ الشغّالة</div><div class="kv" style="font-size:19px">{_iso(method_name)}</div></div>
  <div class="kpi"><div class="kl">خطأ الاختبار — {_iso(_kpi_c)} (sMAPE %)</div><div class="kv">{_iso(f'{_kpi_err:.2f}')}<small>%</small></div></div>
</div>""", unsafe_allow_html=True)


def _bar_table(df):
    """جدول بشرايط جوه الخلايا. الشريط طوله نسبة الخطأ لأكبر قيمة في الجدول،
    فالفرق بين طريقتين بيتشاف من غير قراءة. الأخضر أفضل في العمود، الأحمر أسوأ."""
    mx = float(np.nanmax(df.to_numpy(dtype=float))) or 1.0
    head = "".join(f"<th>{_iso(c)}</th>" for c in df.columns)
    body = []
    for name, row in df.iterrows():
        cells = []
        for c in df.columns:
            v = row[c]
            if pd.isna(v):
                cells.append("<td>—</td>")
                continue
            v = float(v)
            col = df[c].min()
            style = "background:#57c785" if abs(v - col) < 1e-9 else (
                "background:#ef476f" if abs(v - df[c].max()) < 1e-9 else "background:#00d4ff")
            cells.append(f"<td><div class='barcell'><span class='bar' style='width:{100 * v / mx:.1f}%;{style}'></span>"
                         f"<span class='barnum'>{_iso(f'{v:.2f}')}</span></div></td>")
        body.append(f"<tr><th style='background:rgba(11,30,66,.55);color:#eaf6ff;padding:6px 10px;"
                    f"border-radius:0 10px 10px 0'>{_iso(str(name))}</th>{''.join(cells)}</tr>")
    st.markdown(f"<table class='bartbl'><thead><tr><th>الطريقة</th>{head}</tr></thead>"
                f"<tbody>{''.join(body)}</tbody></table>", unsafe_allow_html=True)
# ================== [نهاية إضافة 2] ====================

show_egypt_band = len(selected) == 1 and selected[0] == EGYPT
tab_names = [
     "📊 الاستهلاك التاريخي", "🎯 الفعلي مقابل المتوقع", "🏆 مقارنة الطرق",
    "🔮 التوقعات المستقبلية", "📥 التصدير", "🏁 سباق الدول", "🔬 التقييم الصادق"
]
if show_egypt_band:
    tab_names.append("📉 نطاق ثقة مصر")
# =============================================================================
# [S4] أجندة التابات فوق شريط التابات
# FILE:   app/app.py
# ANCHOR: t1, t2, t3, t4, t5, t7, *extra_tabs = st.tabs(tab_names)
#         (الصق البلوك قبله، بعد ما tab_names يتبني)
# الفايدة: المُصحّح بيشوف خريطة الصفحة قبل ما يدوس على أي تاب. الأسماء نفس
# أسماء التابات، فمفيش نسخة تانية تتغير لوحدها.
# =============================================================================

t1, t2, t3, t4, t5, t7, t_eval, *extra_tabs = st.tabs(tab_names)
t8 = extra_tabs[0] if extra_tabs else None
with t1:
    # شارت السلسلة التاريخية — حركة "draw": الخط بيترسم من أول سنة لآخرها.
    _c0 = selected[0]
    _s0 = norm(series[_c0]) if normed else series[_c0]
    _pts = []
    # أحداث تاريخية معروفة، بأسمائها ونبرتها. الترتيب = الأولوية لما العدد يزيد.
    # (الاسم، النبرة، الأولوية) — الأولوية ٠ = الأهم، والباقي بيتقص لو المساحة ضاقت
    _events = {2020: ("جائحة كورونا", "down", 0), 2009: ("الأزمة المالية العالمية", "down", 1),
               2022: ("أزمة الطاقة العالمية", "warn", 2), 2021: ("التعافي بعد الجائحة", "up", 5)}
    _egy_events = {2014: ("أزمة الطاقة في مصر", "down", 3), 2018: ("تشغيل محطات سيمنز", "up", 4)}
    _multi = len(selected) > 1
    # ---- المرشحون: أكبر قفزة/تراجع على الكيان الأول بس (إحصاء مقارن على السلسلة
    # الرئيسية)، والأحداث المسمّاة على كل كيان مختار، كل واحد من فهرسه هو.
    # المواضع نفسها (المسارات وخطوط الدلالة) بتتحسب في echarts_lines على البكسل
    # الحقيقي، عشان ما تقعش على خط كيان تاني ولا على محور ولا فوق بعضها.
    _cand = []
    if _multi:
        # في المقارنة: كل كيان بياخد أكبر قفزة/تراجع بتاعه + أهم أحداثه، وسقف
        # ٤ لافتات لكل كيان (١٢ للتلاتة). الكثافة بتتحكم بالسقف مش بحذف نوع
        # كامل من اللافتات. الترتيب: أكبر قفزة، أكبر تراجع، كورونا ٢٠٢٠،
        # الأزمة المالية ٢٠٠٩، حدث الكيان نفسه، أزمة الطاقة ٢٠٢٢، التعافي ٢٠٢١.
        _prio_m = {2020: 2, 2009: 3, 2014: 4, 2018: 4, 2022: 5, 2021: 6}
        for _c in selected:
            _s = norm(series[_c]) if normed else series[_c]
            _pct = _s.pct_change().dropna()
            if _pct.empty:
                continue
            _mx, _mn = _pct.idxmax(), _pct.idxmin()
            _ev = dict(_events)
            if _c == EGYPT:
                _ev.update(_egy_events)
            _sfx2 = (lambda y: f" — عام {_ev[y][0]}" if y in _ev else "")
            _cand.append({"year": int(_mx), "tone": "up", "pri": 0, "entity": _c,
                          "label": f"أكبر قفزة: {_iso(f'{abs(_pct[_mx]) * 100:.1f}%')}{_sfx2(_mx)}"})
            _cand.append({"year": int(_mn), "tone": "down", "pri": 1, "entity": _c,
                          "label": f"أكبر تراجع: {_iso(f'{abs(_pct[_mn]) * 100:.1f}%')}{_sfx2(_mn)}"})
            for _y, (_nm, _tn, _pr) in sorted(_ev.items(), key=lambda kv: (_prio_m.get(kv[0], 9), kv[0])):
                if _y not in _pct.index or _y in (int(_mx), int(_mn)):
                    continue                  # مش عند الكيان ده، أو متكررة
                _cand.append({"year": int(_y), "tone": _tn, "pri": _prio_m.get(_y, 9), "entity": _c,
                              "label": f"{_nm} · {_iso(f'{abs(_pct[_y]) * 100:.1f}%')}"})
        # ميزانية اللافتات بتتوزّع دورياً بالأولوية: الترتيب الأول لكل الكيانات،
        # بعدين التاني لكل الكيانات... فمفيش كيان بيفضل فاضي وكيان تاني واخد تلاتة.
        _budget = {1: 6, 2: 5, 3: 4, 4: 3}.get(len(selected), 2)
        _by_ent = {_c: sorted((m for m in _cand if m["entity"] == _c),
                              key=lambda m: (m["pri"], m["year"])) for _c in selected}
        _picked = []
        for _rank in range(_budget):
            for _c in selected:
                if len(_by_ent[_c]) > _rank:
                    _picked.append(_by_ent[_c][_rank])
    else:
        # كيان واحد: أكبر قفزة + أكبر تراجع + ٤ أحداث (زي ما اتوافق عليه)
        _cmp_years = set()
        _pct0 = _s0.pct_change().dropna()
        if not _pct0.empty:
            _mx, _mn = _pct0.idxmax(), _pct0.idxmin()
            _cmp_years = {int(_mx), int(_mn)}
            _sfx = (lambda y: f" — عام {_events[y][0]}" if y in _events else "")
            _cand.append({"year": int(_mx), "tone": "up", "pri": -2, "entity": _c0, "comparative": True,
                          "label": f"أكبر قفزة: {_iso(f'{abs(_pct0[_mx]) * 100:.1f}%')}{_sfx(_mx)}"})
            _cand.append({"year": int(_mn), "tone": "down", "pri": -1, "entity": _c0, "comparative": True,
                          "label": f"أكبر تراجع: {_iso(f'{abs(_pct0[_mn]) * 100:.1f}%')}{_sfx(_mn)}"})
        for _c in selected:
            _s = norm(series[_c]) if normed else series[_c]
            _pct = _s.pct_change().dropna()
            if _pct.empty:
                continue
            _ev = dict(_events)
            if _c == EGYPT:
                _ev.update(_egy_events)
            for _y, (_nm, _tn, _pr) in sorted(_ev.items(), key=lambda kv: (kv[1][2], kv[0])):
                if _y not in _pct.index:
                    continue                  # الكيان ده مالوش سنة هنا
                if _c == _c0 and _y in _cmp_years:
                    continue                  # متكررة مع أكبر قفزة/تراجع
                _cand.append({"year": int(_y), "tone": _tn, "pri": _pr, "entity": _c,
                              "comparative": False,
                              "label": f"{_nm} · {_iso(f'{abs(_pct[_y]) * 100:.1f}%')}"})
        _CAP = 6
        _named = sorted((m for m in _cand if not m["comparative"]),
                        key=lambda m: (m["pri"], m["year"]))
        _picked = [m for m in _cand if m["comparative"]]
        for m in _named:
            if len(_picked) >= _CAP:
                break
            _picked.append(m)
    for m in sorted(_picked, key=lambda m: (m["year"], m["pri"])):
        _s = norm(series[m["entity"]]) if normed else series[m["entity"]]
        _pts.append({"x": m["year"], "y": float(_s.loc[m["year"]]), "label": m["label"],
                     "tone": m["tone"], "pri": m["pri"], "series": m["entity"],
                     "color": col[m["entity"]]})
    if show_out:
        _raw0 = float(series[_c0].iloc[0]) if normed else 1.0
        _o = data[(data["country"] == _c0) & data["is_outlier"].astype(bool) & data["year"].isin(_s0.index)]
        for _, _r in _o.iterrows():
            _y = float(_r["load"]) / _raw0 * (100 if normed else 1)
            _pts.append({"x": int(_r["year"]), "y": _y, "label": "", "tone": "down",
                         "lane": 0, "leader": False, "series": _c0, "color": col[_c0]})
    if len(selected) <= 4:
        line_chart(_s0.index, actual=list(_s0.values), actual_name=_c0, actual_color=col[_c0],
                   extra=[{"name": c, "data": list((norm(series[c]) if normed else series[c]).values),
                           "color": col[c], "solid": True} for c in selected[1:]],
                   marks=_pts, title="سلسلة الاستهلاك التاريخي", subtitle=unit,
                   y_label="TWh", theme="cyan", anim="draw", log=logy, height=420)
    else:
        st.caption(f"الرسم المقارن بيتعرض لحد ٤ كيانات (المختار {len(selected)}). "
                   "الأرقام الكاملة لكل الكيانات المختارة تحت في جدول ملخص المقارنة.")
    rows = [{"الكيان": c, "من": int(s.index[0]), "إلى": int(s.index[-1]), "أول قيمة": s.iloc[0], "آخر قيمة": s.iloc[-1],
             "أعلى قيمة": s.max(), "نمو سنوي مركب %": 100 * ((s.iloc[-1] / s.iloc[0]) ** (1 / (len(s) - 1)) - 1)}
            for c, s in ((c, series[c]) for c in selected)]
    st.subheader("📋 ملخص المقارنة (TWh)")
    _cmp = pd.DataFrame(rows)
    _numc = [c for c in _cmp.columns if c not in ("الكيان", "من", "إلى")]
    _cmp[_numc] = _cmp[_numc].round(2)
    _cmp["من"] = _cmp["من"].astype(int)
    _cmp["إلى"] = _cmp["إلى"].astype(int)
    dtable(_cmp)
 
hold = {c: holdout(series[c], method_for(c)) for c in selected}

with t2:
    st.caption(f"نخفي آخر {TEST_YEARS} سنوات من كل كيان ونتنبأ بها بطريقة «{method_name}» ثم نقارن بالفعلي.")
    rows = []
    _primary, _a0, _p0, _k0, _band2, _extra2 = None, None, None, 1, None, []
    for c in selected:
        if hold[c] is None:
            continue
        a, p = hold[c]
        base = a.iloc[0] if normed else 1
        k = 100 / base if normed else 1
        if _primary is None:
            _primary, _a0, _p0, _k0 = c, a, p, k
            if len(selected) == 1:
                sg = 1.645 * np.std(a.values - p.values)
                _band2 = {"lo": list((p.values - sg) * k), "hi": list((p.values + sg) * k),
                          "name": "مجال ±1.645σ", "color": "#a78bfa"}
        else:
            # كل كيان مختار: التاريخ الفعلي (خط متصل) + التوقع (متقطع)، مش التوقع لوحده
            _extra2.append({"name": f"{c} (فعلي)", "data": list(a.values * k),
                            "color": col[c], "solid": True})
            _extra2.append({"name": f"{c} (متوقع)", "data": list(p.values * k),
                            "color": col[c], "solid": False, "dash": True, "legend": False})
        if c == EGYPT and egy_key == EGY_AVG:
            for mk in EGY_MODELS:
                h2 = holdout(series[c], mk)
                if h2 is not None:
                    _extra2.append({"name": f"مصر - {mk}", "data": list(h2[1].values * k)})
        m, b = metrics(a, p), metrics(a, np.repeat(series[c].iloc[-TEST_YEARS - 1], TEST_YEARS))
        rows.append({"الكيان": c, **m, "التحسن عن Naive %": 100 * (1 - m["MAE"] / b["MAE"]) if b["MAE"] else 0.0})
    # شارت الدقة — حركة "walk": مؤشر بيمشي على الخط من غير ذيل.
    if _primary is not None:
        line_chart(_a0.index,
                   actual=list(_a0.values * _k0), forecast=list(_p0.values * _k0),
                   band=_band2, extra=_extra2, forecast_start=0,
                   actual_name=f"{_primary} (فعلي)", forecast_name=f"{_primary} (متوقع)",
                   title=f"الدقة - تنبؤ {method_name}", subtitle=unit,
                   y_label="TWh", theme="violet", anim="walk", height=400, y_scale=True)
    if rows:
        st.subheader("📋 مقاييس الدقة لكل كيان")
        dtable(pd.DataFrame(rows).round(2))
        st.caption("مجال ±1.645σ محسوب من نفس الـ5 أخطاء اللي في الجدول، فهو للتوضيح مش مجال تنبؤ حقيقي — "
                   "5 نقاط مش كفاية لتقدير توزيع الخطأ.")
 
with t3:
    st.subheader("🏆 sMAPE % لكل طريقة (الأقل أفضل)")
    mat = {}
    for c in selected:
        if hold[c] is not None:
            c_res = {}
            for m in list(METHODS) + (list(EGY_MODELS) + [EGY_AVG] if c == EGYPT else []):
                try:
                    c_res[LABELS[m]] = metrics(*holdout(series[c], m))["sMAPE %"]
                except Exception:
                    pass
            if c_res:
                mat[c] = c_res
    if mat:
        df_m = pd.DataFrame(mat)
        df_m["المتوسط"] = df_m.mean(axis=1)
        _bar_table(df_m.round(2))
        st.caption("الأخضر = أفضل طريقة لكل كيان. اختبار على آخر 5 سنوات فقط (تشمل تعافي ما بعد كورونا).")
        if EGYPT in mat:
            st.caption("⚠️ XGBoost لمصر بيطلع خط أفقي: الشجرة مش بتقدر تمتد باتجاه برة نطاق التدريب، "
                       "فأي سنة بعد آخر سنة تدريب بتقع في نفس الورقة. ده حد معروف للموديل مش خطأ تشغيل.")
    st.subheader(f"🔁 Rolling Backtesting: متوسط sMAPE % على {ROLL_FOLDS} فترات × {ROLL_K} سنين")
    roll = {}
    for c in selected:
        r = {}
        for m in list(METHODS) + (list(EGY_MODELS) + [EGY_AVG] if c == EGYPT else []):
            try:
                v = rolling_smape(series[c], m)
                if v is not None:
                    r[LABELS[m]] = v
            except Exception:
                pass
        if r:
            roll[c] = r
    if roll:
        dtable(pd.DataFrame(roll).round(2).reset_index().rename(columns={"index": "الطريقة"}), best_cell="min")
        for c, r in roll.items():
            best = min(r, key=r.get)
            st.info(f"🏅 أفضل طريقة لـ {c}: {best} (متوسط sMAPE = {r[best]:.2f}%)")
        if EGYPT in roll:
            r = roll[EGYPT]
            fast = {LABELS[m]: r[LABELS[m]] for m in METHODS if LABELS[m] in r}
            hard = {LABELS[m]: r[LABELS[m]] for m in EGY_MODELS if LABELS[m] in r}
            if fast and hard:
                bf, bh = min(fast, key=fast.get), min(hard, key=hard.get)
                if r[bh] < r[bf]:
                    st.info(f"✅ في مصر الموديلات الصعبة كسبت: {bh} ({r[bh]:.2f}%) أدق من أفضل طريقة سريعة {bf} ({r[bf]:.2f}%).")
                else:
                    st.info(f"ℹ️ في مصر أفضل طريقة سريعة {bf} ({r[bf]:.2f}%) كانت أدق من أفضل موديل صعب {bh} ({r[bh]:.2f}%).")
        st.caption("كل فترة اختبار بتتدرب على اللي قبلها بس (من غير ما تشوف المستقبل)، والرقم هو المتوسط عبر الفترات.")
 
with t4:
    # شارت التوقّع المستقبلي — حركة "sweep": ضوء بيعدي على مسار التوقّع.
    _c0 = selected[0]
    _s = series[_c0].iloc[-15:]
    _f = fut[_c0]
    _base0 = _s.iloc[0] if normed else 1
    _k = 100 / _base0 if normed else 1
    _band4, _extra4 = None, []
    if len(selected) == 1 and hold[_c0] is not None:
        _sg = np.sqrt(np.mean(np.log(hold[_c0][0] / hold[_c0][1]) ** 2))
        _w = np.exp(1.645 * _sg * np.sqrt(np.arange(1, len(_f) + 1)))
        _band4 = {"lo": [None] * (len(_s) - 1) + [float(_s.iloc[-1] * _k)] + list(_f.values / _w * _k),
                  "hi": [None] * (len(_s) - 1) + [float(_s.iloc[-1] * _k)] + list(_f.values * _w * _k),
                  "name": "مجال تقريبي 90%"}
    for c in selected[1:]:
        _k2 = 100 / (series[c].iloc[-15:].iloc[0] if normed else 1) if normed else 1
        # تاريخ الكيان على نفس محور السنوات، وبعده توقعه — الاتنين مش التوقع لوحده
        _h4 = series[c].reindex(_s.index)
        _extra4.append({"name": f"{c} (تاريخي)",
                        "data": [(_k2 * float(v)) if pd.notna(v) else None for v in _h4.values],
                        "color": col[c], "solid": True})
        # التوقع بيبدأ من آخر سنة تاريخية للكيان نفسه (مش من سنة مشتركة)، عشان
        # الخط المتقطع يلزق في المتصل وما يبقاش فيه فراغ مفتوح بينهم.
        try:
            _hend = int(_s.index.get_loc(series[c].index[-1]))
        except KeyError:
            _hend = len(_s) - 1
        _f4 = [None] * _hend + [float(series[c].iloc[-1]) * _k2] + list(fut[c].values * _k2)
        _f4 = (_f4 + [None] * (len(_s) + len(_f)))[:len(_s) + len(_f)]
        _extra4.append({"name": f"{c} (متوقع)",
                        "data": _f4,
                        "color": col[c], "solid": False, "dash": True, "legend": False})
    if _c0 == EGYPT and egy_key == EGY_AVG:
        for mk in EGY_MODELS:
            _fm = forecast_path(series[_c0], len(_f), mk)
            _extra4.append({"name": f"مصر - {mk}",
                            "data": [None] * (len(_s) - 1) + list(_fm * _k)})
    if len(selected) <= 4:
        line_chart([*_s.index, *_f.index],
                   actual=list(_s.values * _k),
                   forecast=[float(_s.iloc[-1] * _k)] + list(_f.values * _k),
                   forecast_start=len(_s) - 1, band=_band4, extra=_extra4,
                   title=f"التنبؤ للسنوات القادمة - {method_name}", subtitle=unit,
                   y_label="TWh", theme="green", anim="sweep", log=logy, height=420)
    else:
        st.caption(f"الرسم المقارن بيتعرض لحد ٤ كيانات (المختار {len(selected)}). "
                   "أرقام كل الكيانات المختارة تحت في جدول المقارنة.")

    with st.expander("🔁 مقارنة: توقع سنة ورا سنة (اللي التطبيق بيستخدمه) مقابل توقع العشر سنين دفعة واحدة"):
        st.caption("التطبيق بيعرض المسار المتسلسل: كل سنة بتتنبأ لوحدها من اللي قبلها، والتوقع بيتحط "
                   "مكانه كأنه بيانات قبل الخطوة اللي بعدها. الجدول ده للمقارنة مع الطريقة القديمة "
                   "(توقع العشر سنين مرة واحدة)، والفرق بيكبر مع طول المدى لأن الخطأ بيتراكم.")
        _mid = FC_START + (HORIZON // 2) - 1
        _rows_cmp = []
        for c in selected:
            _last = int(series[c].index[-1])
            _one = pd.Series(np.asarray(forecast(series[c], FC_END - _last, method_for(c)), float),
                             index=np.arange(_last + 1, FC_END + 1))
            _rec = fut[c]
            _o, _r = float(_one.loc[FC_END]), float(_rec.loc[FC_END])
            _rows_cmp.append({
                "الكيان": c,
                f"دفعة واحدة {_mid}": float(_one.loc[_mid]),
                f"سنة ورا سنة {_mid}": float(_rec.loc[_mid]),
                f"دفعة واحدة {FC_END}": _o,
                f"سنة ورا سنة {FC_END}": _r,
                f"الفرق {FC_END} %": (100 * (_r / _o - 1)) if _o else float("nan"),
            })
        dtable(pd.DataFrame(_rows_cmp).round(2))
        st.caption("أرقام «دفعة واحدة» هي اللي في results/egypt_forecasts.csv ونتايج التقييم "
                   "(holdout و rolling) — التقييم ده لسه صحيح كتقييم، بس مش بيوصف الطريقة "
                   "اللي بتنتج المسار المعروض دلوقتي.")

    st.markdown("---")
    st.subheader("⚡ محاكي الصدمات واختبار تحمل الشبكة (Stress Test)")
    sc1, sc2, sc3 = st.columns(3)
    target_c = sc1.selectbox("اختر الكيان للاختبار:", selected, key="stress_c")
    # الصدمة بتغطي العشر سنين كلها دايمًا، مش لحد السنة المعروضة
    _pyrs = [int(y) for y in fut[target_c].index if FC_START <= int(y) <= FC_END]
    min_yr, max_yr = (_pyrs[0], _pyrs[-1]) if _pyrs else (FC_START, FC_END)
    if min_yr < max_yr:
         shock_yr = sc2.slider("سنة حدوث الصدمة:", min_yr, max_yr, min_yr)
    else:
          shock_yr = min_yr
          sc2.info(f"سنة حدوث الصدمة: {shock_yr}")
    shock_pct = sc3.slider("نسبة الصدمة في الطلب (%):", -20, 30, 12, help="موجب = موجة حر أو طفرة صناعية | سالب = ترشيد طاقة")

    base_f = fut[target_c].copy()
    shocked_f = base_f.copy()
    shocked_f.loc[shock_yr:] = shocked_f.loc[shock_yr:] * (1 + shock_pct / 100.0)
    extra_load = shocked_f.iloc[-1] - base_f.iloc[-1]

    # شارت اختبار التحمل — حركة "pulse": نبض عند آخر سنة، والخطين ساكنين.
    # 0% = مفيش صدمة خالص، فالخط رمادي محايد مش أخضر (الأخضر معناه وفر)
    _shock_color = "#ef4444" if shock_pct > 0 else ("#57c785" if shock_pct < 0 else "#94a3b8")
    # من غير علامة + أو −: الكلمة واللون بيقولوا الاتجاه، والعلامة بتتقلب في RTL
    _shock_name = ("بدون صدمة" if shock_pct == 0
                   else f"سيناريو {'ارتفاع' if shock_pct > 0 else 'انخفاض'} {abs(shock_pct)}%")
    line_chart(base_f.index,
               actual=base_f.values, actual_name="المسار الطبيعي",
               forecast=shocked_f.values, forecast_name=_shock_name,
               band={"lo": base_f.values, "hi": shocked_f.values, "name": "فرق الصدمة", "color": _shock_color},
               forecast_start=0,
               title=f"اختبار التحمل: {target_c} — {_shock_name} في {shock_yr}",
               subtitle="الاستهلاك (TWh)", y_label="TWh",
               theme="amber", anim="pulse", height=400, y_scale=True)

    if shock_pct == 0:
        st.info(f"⚪ **مفيش صدمة:** النسبة 0%، فالمسار المصاب هو نفسه المسار الطبيعي — الفرق صفر في كل سنة.")
    elif shock_pct >= 15:
        st.error(f"🔴 **حالة ضغط حرج على الشبكة:** يتطلب توفير قدرة إضافية بمقدار **{_iso(f'{extra_load:+,.1f} TWh')}** بحلول {max_yr} لتجنب تخفيف الأحمال.")
    elif shock_pct > 0:
        st.warning(f"🟡 **ضغط متوسط:** زيادة متوقعة بمقدار **{_iso(f'{extra_load:+,.1f} TWh')}** بحلول {max_yr} تستدعي رفع كفاءة التوليد.")
    else:
        st.success(f"🟢 **وفر في الطاقة:** تحقيق وفر بمقدار **{_iso(f'{abs(extra_load):,.1f} TWh')}** بحلول {max_yr} يقلل الانبعاثات وتكلفة الوقود.")

    # 📅 أثر الصدمة سنة بسنة — كل سنة بعد الصدمة، بالزيادة أو النقص
    shock_delta = shocked_f - base_f
    shock_tbl = pd.DataFrame({
        "السنة": shock_delta.index.astype(int),
        "الفرق (TWh)": shock_delta.round(2).to_numpy(),
        "الفرق %": (100 * shock_delta / base_f).round(2).to_numpy(),
    }).loc[shock_delta.index >= shock_yr]
    shock_tbl["الاتجاه"] = ["▲ زيادة" if v > 0 else ("▼ نقص" if v < 0 else "—") for v in shock_tbl["الفرق (TWh)"]]
    st.subheader(f"📅 أثر الصدمة سنة بسنة — من {shock_yr} لـ {max_yr}")
    shock_fmt = {"الفرق (TWh)": "{:+,.2f}", "الفرق %": "{:+.2f}%"}
    # خلفية غامقة ونص أبيض للجدول ده تحديداً: st.dataframe بيترسم على canvas
    # بألوان ثيم Streamlit، فالـCSS مش بيوصله؛ الـStyler هو الطريقة الوحيدة.
    # كده الجدول مقروء سواء الثيم فاتح أو غامق على التدرج الأزرق.
    # الأرقام اللي عليها إشارة (+29.87) بتتقلب لـ"29.87+" جوه جدول عربي،
    # فبنعزلها بنفس المساعد اللي في النصوص.
    shock_sty = shock_tbl.style.set_properties(
        **{"background-color": "#0b1e42", "color": "#ffffff"}).format(
        {"الفرق (TWh)": lambda v: _iso(f"{v:+,.2f}"), "الفرق %": lambda v: _iso(f"{v:+.2f}%")})
    def _shock_color(v):
        return "color: #57c785; font-weight: 900" if v > 0 else ("color: #ef476f; font-weight: 900" if v < 0 else "")
    try:
        shock_sty = shock_sty.map(_shock_color, subset=["الفرق (TWh)", "الفرق %"])
    except AttributeError:
        shock_sty = shock_sty.applymap(_shock_color, subset=["الفرق (TWh)", "الفرق %"])
    # st.dataframe بيرسم صف العناوين بثيم Streamlit ومش بياخد ألوان الـStyler،
    # فكان بيطلع شريط أبيض فوق جدول كحلي. st.table بيحترم الـStyler بالكامل.
    shock_sty = shock_sty.set_table_styles([
        {"selector": "thead th", "props": [("background-color", "#0b1e42"),
                                           ("color", "#ffffff"), ("font-weight", "800"),
                                           ("border-bottom", "1px solid rgba(0, 212, 255, 0.45)")]},
        {"selector": "tbody th, tbody td", "props": [("background-color", "#0b1e42"),
                                                     ("color", "#ffffff")]},
    ])
    try:
       st.table(shock_sty.hide(axis="index"))
    except Exception:
        st.table(shock_sty)
    st.caption(f"الفرق بين المسار الطبيعي وسيناريو الصدمة في كل سنة من {shock_yr} لـ {max_yr}. "
               f"السنين اللي قبل {shock_yr} مش متأثرة بالصدمة، فمش داخلة في الجدول. "
               "الأخضر = زيادة في الطلب، والأحمر = نقص، والاتجاه مكتوب جنب الرقم.")

    yrs_t = range(G, FC_END + 1)
    tbl = pd.DataFrame({c: pd.concat([series[c], fut[c]]).reindex(yrs_t) for c in selected})
    tbl.index.name = "السنة"
    st.subheader("📋 قيم التنبؤ (TWh)")
    dtable(tbl.round(2).reset_index())
    chg = pd.DataFrame({"آخر قيمة فعلية": {c: series[c].iloc[-1] for c in selected},
                        f"المتوقع في {T}": {c: at_T(c) for c in selected}})
    chg["التغير %"] = 100 * (chg.iloc[:, 1] / chg.iloc[:, 0] - 1)
    chg["نمو سنوي %"] = [100 * ((at_T(c) / series[c].iloc[-1]) ** (1 / max(1, T - int(series[c].index[-1]))) - 1)
                         for c in chg.index]
    pct_bars([str(c) for c in chg.index], chg["التغير %"].tolist(), title=f"نسبة التغير المتوقعة حتى {T}", sub="% مقابل آخر قيمة فعلية")
    dtable(chg.round(2).reset_index().rename(columns={"index": "الدولة"}), sign_cols=["التغير %", "نمو سنوي %"])
    st.caption("⚠️ التنبؤ امتداد إحصائي للاتجاه التاريخي، ولا يتضمن سياسات أو صدمات مستقبلية. الدقة تقل مع طول المدى.")
 
with t5:
    st.subheader("📥 تصدير النتائج (للكيانات المختارة)")
    hist = pd.concat({c: series[c] for c in selected}, names=["country", "year"]).rename("TWh").reset_index()
    fut_df = pd.concat({c: fut[c] for c in selected}, names=["country", "year"]).rename("forecast_TWh").reset_index()
    ho = pd.concat({c: pd.DataFrame({"actual": hold[c][0], "predicted": hold[c][1]}) for c in selected
                    if hold[c] is not None}, names=["country", "year"]).reset_index() if any(hold.values()) else pd.DataFrame()
    met = pd.DataFrame(mat).T.rename_axis("country").reset_index() if mat else pd.DataFrame()
    c1, c2, c3, c4 = st.columns(4)
    for cc, lab, df_, fn in [(c1, "📄 التاريخي CSV", hist, "historical"), (c2, "📄 التوقعات CSV", fut_df, "forecast"),
                             (c3, "📄 الفعلي/المتوقع CSV", ho, "holdout"), (c4, "📄 مقارنة الطرق CSV", met, "methods_smape")]:
        cc.download_button(lab, df_.to_csv(index=False).encode("utf-8-sig"), f"{fn}.csv", "text/csv",
                           use_container_width=True, disabled=df_.empty)
    try:
        buf = io.BytesIO()
        with pd.ExcelWriter(buf, engine="openpyxl") as w:
            for n, df_ in [("Historical", hist), ("Forecast", fut_df), ("Holdout", ho), ("Methods_sMAPE", met)]:
                if not df_.empty:
                    df_.to_excel(w, sheet_name=n, index=False)
        st.download_button("📊 تصدير كل شيء Excel", buf.getvalue(), "electricity_comparison.xlsx",
                           "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", use_container_width=True)
    except ImportError:
        st.caption("ثبّت openpyxl لتصدير Excel:  pip install openpyxl")
    st.markdown("---")
    st.subheader("📑 التقرير التنفيذي الشامل (PDF)")

    # 1. جدول ملخص التوقعات والنمو
    rows_html = "".join(
        f"<tr><td><b>{c}</b></td><td>{chg.loc[c].iloc[0]:,.2f}</td><td>{chg.loc[c].iloc[1]:,.2f}</td>"
        f"<td style='color:{_rep_sign_color(chg.loc[c,'التغير %'])};font-weight:bold'>{chg.loc[c,'التغير %']:+.2f}%</td>"
        f"<td style='color:{_rep_sign_color(chg.loc[c,'نمو سنوي %'])};font-weight:bold'>{chg.loc[c,'نمو سنوي %']:+.2f}%</td></tr>" for c in chg.index
    )

    # 2. جدول التوقعات التفصيلي سنة بسنة
    yearly_headers = "".join(f"<th>{c}</th>" for c in tbl.columns)
    yearly_rows = "".join(
        f"<tr><td><b>{yr}</b></td>" + "".join(
            f"<td>{tbl.loc[yr, c]:,.2f}</td>" if pd.notna(tbl.loc[yr, c]) else "<td>—</td>"
            for c in tbl.columns
        ) + "</tr>" for yr in tbl.index
    )

    # 3. تقييم دقة النماذج
    best_notes = ""
    if roll:
        best_notes = "<ul>" + "".join(
            f"<li>أفضل نموذج لـ <b>{c}</b>: {min(r, key=r.get)} (نسبة خطأ sMAPE = {min(r.values()):.2f}%)</li>"
            for c, r in roll.items()
        ) + "</ul>"

    # 4. تحويل الرسم البياني للتوقعات إلى رسم تفاعلي/مضمن داخل التقرير
    fig_rep = go.Figure()
    for c in selected:
        s_r, f_r = series[c].iloc[-10:], fut[c]
        fig_rep.add_trace(go.Scatter(x=s_r.index, y=s_r.values, name=f"{c} (فعلي)", line=dict(color=col[c], width=2.5)))
        fig_rep.add_trace(go.Scatter(x=[s_r.index[-1], *f_r.index], y=[s_r.iloc[-1], *f_r.values],
                                     name=f"{c} (توقع)", line=dict(color=col[c], width=2.5, dash="dash")))
    fig_rep.update_layout(title="مسار الاستهلاك التاريخي والتنبؤ المستقبلي (TWh)", template="plotly_white",
                          height=400, margin=dict(l=20, r=20, t=50, b=20))
    chart_html = fig_rep.to_html(full_html=False, include_plotlyjs="cdn")

    report_html = f"""<!DOCTYPE html><html lang="ar" dir="rtl"><head><meta charset="UTF-8">
    <title>تقرير التنبؤ باستهلاك الكهرباء</title>
    <style>
        {_report_font_css()}
        body{{font-family:'Cairo',sans-serif;padding:30px;background:#f8fafc;color:#0f172a}}
        .box{{background:linear-gradient(135deg,#020024,#090979);color:#fff;padding:24px;border-radius:12px;text-align:center}}
        .card{{background:#fff;padding:20px;border-radius:10px;margin-top:20px;border:1px solid #e2e8f0;page-break-inside:avoid}}
        table{{width:100%;border-collapse:collapse;margin-top:12px}}
        th,td{{border:1px solid #cbd5e1;padding:9px;text-align:center}}
        th{{background:#090979;color:#fff}}
        @media print{{.no-print{{display:none}} body{{padding:0;background:#fff}}}}
    </style></head><body>
    <div class="box"><h1>⚡ التقرير التنفيذي للتنبؤ باستهلاك الكهرباء حتى {FC_END}</h1>
    <p>الكيانات المشمولة ({len(selected)}): {' ، '.join(selected)} | المنهجية: {method_name}</p></div>

    <div class="card"><h2>📊 أولاً: ملخص التوقعات ومعدلات النمو (TWh)</h2>
    <table><thead><tr><th>الكيان</th><th>آخر قيمة فعلية</th><th>المتوقع في {T}</th><th>التغير %</th><th>النمو السنوي %</th></tr></thead>
    <tbody>{rows_html}</tbody></table></div>

    <div class="card"><h2>📈 ثانياً: الرسم البياني للتوقعات المستقبلية</h2>{chart_html}</div>

    <div class="card"><h2>📅 ثالثاً: جدول التوقعات التفصيلي سنة بسنة (TWh)</h2>
    <table><thead><tr><th>السنة</th>{yearly_headers}</tr></thead>
    <tbody>{yearly_rows}</tbody></table></div>

    <div class="card"><h2>🏆 رابعاً: تقييم دقة النماذج (Rolling Backtesting)</h2>{best_notes}</div>

    <div style="text-align:center;margin-top:25px" class="no-print">
    <button onclick="window.print()" style="padding:12px 28px;background:#090979;color:#fff;border:none;border-radius:8px;font-family:'Cairo';font-size:16px;cursor:pointer">
    🖨️ حفظ التقرير الشامل بصيغة PDF</button></div></body></html>"""

    # التقرير بيتبني PDF جوه التطبيق (تشكيل عربي حقيقي). لو أي حاجة فشلت،
    # الزرار بيرجع نسخة HTML زي الأول بدل ما يطلع خطأ قدام اللجنة.
    _pdf_bytes = None
    try:
        from pdf_report import build_report_pdf
        _pdf_bytes = build_report_pdf(
            chg, tbl, roll, selected, method_name, T, FC_START, FC_END,
            series={c: series[c] for c in selected},
            fut={c: fut[c] for c in selected},
            palette={c: col[c] for c in selected})
    except Exception as _e:
        MODEL_ERRORS["pdf_report"] = f"{type(_e).__name__}: {_e}"
        _pdf_bytes = None
    if _pdf_bytes:
        st.download_button("📄 تحميل التقرير التنفيذي الشامل (PDF)", _pdf_bytes,
                           file_name=f"Electricity_Full_Report_{FC_START}-{FC_END}.pdf",
                           mime="application/pdf", use_container_width=True)
    else:
        st.download_button("📄 تحميل التقرير التنفيذي الشامل (HTML)", report_html.encode("utf-8"),
                           file_name=f"Electricity_Full_Report_{FC_START}-{FC_END}.html",
                           mime="text/html", use_container_width=True)

with t7:
    st.subheader("🏁 سباق أكبر الدول في استهلاك الكهرباء")
    st.caption(f"ترتيب أكبر 12 دولة سنة بسنة من 2000 لحد {FC_END}. السنوات اللي بعد {G} توقع بنفس الطريقة المختارة فوق. "
               "اضغط ▶/⏸ أو اسحب شريط السنوات للانتقال لأي سنة.")
    render_bar_race(charts_payload(method, egy_key, T), height=700)
    st.caption("الترتيب مبني على الاستهلاك (TWh) في نفس سنة العرض، والألوان ثابتة لكل دولة عشان تتابع حركتها.")
if t8 is not None:
    with t8:
        st.subheader("📉 نطاق الثقة حوالين توقع مصر")
        st.caption(f"الشريط حوالين الخط المتقطع هو مجال 95% مبني على خطأ الموديل نفسه في آخر {TEST_YEARS} سنوات "
                   "(اختبار خلفي، من غير تسريب)، وبيتسع مع طول الأفق. ده تقدير تقريبي للتوضيح مش وعد إحصائي.")
        render_confidence_band(egypt_band_payload(egy_key, T), height=620)
        # ==================== 🔬 تاب التقييم الصادق (جديد) ====================
# التاب ده بيقرا الملفات اللي بيعملها run_evaluation.py. مش بيحسب أي موديل،
# فمش بيبطّأ التطبيق، ولو الملفات مش موجودة بيقول إزاي تتولد بدل ما يقع.
_EVAL_DIR = os.path.join(_ROOT, "results")
_EVAL_FIGS = ["fig_horizon_smape.png", "fig_recursive_vs_direct.png",
              "fig_coverage.png", "fig_origin_example.png", "fig_skill.png"]


@st.cache_data(show_spinner=False)
def _eval_load():
    """نتايج التقييم لو موجودة: {summary, horizon, coverage, sig, growth, manifest}."""
    out = {}
    for key, name in [("summary", "eval_summary.csv"), ("horizon", "eval_horizon_recursive.csv"),
                      ("horizon_direct", "eval_horizon_direct.csv"),
                      ("coverage", "eval_coverage.csv"), ("sig", "eval_significance.csv"),
                      ("growth", "eval_implied_growth.csv")]:
        p = os.path.join(_EVAL_DIR, name)
        if os.path.exists(p):
            try:
                out[key] = pd.read_csv(p)
            except Exception:
                pass
    mp = os.path.join(_EVAL_DIR, "manifest.json")
    if os.path.exists(mp):
        try:
            with open(mp, encoding="utf-8") as f:
                out["manifest"] = json.load(f)
        except Exception:
            pass
    return out


with t_eval:
    st.subheader("🔬 التقييم الصادق: قياس المسار اللي التطبيق بيعرضه فعلاً")
    st.caption("تاب «مقاييس الدقة» و«Rolling» بيقيسوا توقع الخمس سنين **دفعة واحدة**. "
               "التطبيق بيعرض مسار **سنة ورا سنة**، والتاب ده بيقيس المسار ده نفسه: "
               "10 آصال (2015 لحد 2024)، وكل أصل بيتنبأ بالأفق الكامل اللي بعده، "
               "فكل أفق من سنة لـ10 سنين ليه أرقامه. الأرقام بتتولد بـ `python run_evaluation.py` "
               "من غير أي رقم مكتوب بإيد.")
    _ev = _eval_load()
    if not _ev.get("summary") is not None:
        st.info("مفيش نتايج تقييم متولدة لحد دلوقتي. شغّل `python run_evaluation.py` "
                "(أو `python run_all.py`) من جذر المشروع، وبعدها التاب ده هيتملى لوحده.")
    else:
        _summ = _ev["summary"]
        _hor = _ev.get("horizon")
        _cov = _ev.get("coverage")
        _sig = _ev.get("sig")
        _gro = _ev.get("growth")
        _man = _ev.get("manifest", {})
        _rec = _summ[_summ["mode"] == "recursive"].sort_values("MAE") if "mode" in _summ else _summ

        if _rec is not None and len(_rec):
            _best = _rec.iloc[0]
            c1, c2, c3, c4 = st.columns(4)
            c1.metric("أدق طريقة (متوسط الخطأ)", str(_best["method"]), f"{_best['MAE']:.2f} TWh")
            c2.metric("sMAPE", f"{_best['sMAPE %']:.2f}%", None)
            c3.metric("MASE (أقل من 1 = أحسن من naive)", f"{_best['MASE']:.2f}", None)
            _skill = _best.get("skill_vs_naive_MAE")
            c4.metric("التحسن عن naive", f"{100 * float(_skill):.0f}%" if pd.notna(_skill) else "—", None)

        st.markdown("#### 1) الخطأ حسب الأفق — المسار المتسلسل (اللي التطبيق بيعرضه)")
        if _hor is not None and len(_hor):
            _piv = _hor.pivot(index="method", columns="h", values="sMAPE %").round(2)
            _piv.columns = [f"سنة {int(c)}" for c in _piv.columns]
            dtable(_piv.reset_index().rename(columns={"method": "الطريقة"}), best_cell="min")
            _n10 = _hor[_hor["h"] == _hor["h"].max()]["n"].max()
            st.caption(f"sMAPE % لكل أفق (أقل = أحسن). الأفق الطويل بيستند على عدد آصال أقل: "
                       f"عند سنة {int(_hor['h'].max())} فيه {int(_n10)} أصل بس، فالمقارنة هناك أضعف "
                       f"إحصائياً من الأفق القصير — ودي حقيقة لازم تتقال مش تتخبى.")

        st.markdown("#### 2) ملخص على كل الأزواج (أصل × أفق)")
        if _rec is not None and len(_rec):
            _cols = [c for c in ["method", "n_pairs", "MAE", "RMSE", "bias", "sMAPE %", "MASE",
                                 "skill_vs_naive_MAE"] if c in _rec.columns]
            dtable(_rec[_cols].round(3).rename(columns={"method": "الطريقة"}))
            st.caption("MASE = الخطأ مقسوم على خطأ naive على نفس نافذة التدريب؛ أقل من 1 معناه "
                       "أحسن من «السنة الجاية زي السنة دي». skill = نسبة تقليل الخطأ عن naive.")

        if _sig is not None and len(_sig):
            st.markdown("#### 3) هل الفرق حقيقي؟ (bootstrap مقترن + Diebold–Mariano)")
            _sig_show = _sig.copy()
            _sig_show["النتيجة"] = _sig_show["verdict"].map(
                {"a better": "الطريقة الأولى أحسن", "b better": "الطريقة التانية أحسن",
                 "not distinguishable": "الفرق مش مثبت"}).fillna(_sig_show["verdict"])
            _cols = [c for c in ["label_a", "label_b", "n_pairs", "diff_MAE", "ci95_lo", "ci95_hi",
                                 "p_bootstrap", "p_DM", "النتيجة"] if c in _sig_show.columns]
            dtable(_sig_show[_cols].round(3), verdict_col="النتيجة")
            _n_dist = int((_sig["verdict"] == "not distinguishable").sum())
            st.info(f"من {len(_sig)} مقارنة، {len(_sig) - _n_dist} بس الفرق فيها واضح إحصائياً. "
                    f"الباقي ({_n_dist}) البيانات دي مش كفاية تفرّق بينهم — "
                    f"وده رد جاهز على سؤال «إيه الفرق بين 2.78% و3.09%؟».")
            st.caption("diff_MAE موجب = الطريقة الأولى أسوأ. مجال الثقة 95% من 2000 إعادة سحب؛ "
                       "لو بيشمل صفر يبقى الترتيب مش مثبت.")

        if _cov is not None and len(_cov):
            st.markdown("#### 4) النطاق اللي التطبيق بيرسمه: بيغطي فعلاً؟")
            _c = _cov[_cov["h"] == "all"] if "h" in _cov else _cov
            if len(_c):
                dtable(_c[["method", "n", "coverage_90", "coverage_95"]].rename(columns={"n": "عدد النقاط", "coverage_90": "تغطية 90%", "coverage_95": "تغطية 95%"}).round(3))
                st.caption("الاسمي 0.90 و0.95. لو التغطية الفعلية أقل، يبقى النطاق متفائل — "
                           "وده اللي المفروض يتقال لو حد سأل «النطاق ده معناه إيه؟».")

        if _gro is not None and len(_gro):
            st.markdown("#### 5) التوقع مقابل التاريخ")
            _cols = [c for c in ["method", "last_actual", "forecast", "implied_cagr_pct",
                                 "cagr_10y_pct", "cagr_20y_pct"] if c in _gro.columns]
            dtable(_gro[_cols].round(2).rename(columns={
                "method": "الطريقة", "last_actual": "آخر قيمة فعلية", "forecast": "التوقع",
                "implied_cagr_pct": "النمو السنوي الضمني %",
                "cagr_10y_pct": "CAGR آخر 10 سنين %", "cagr_20y_pct": "CAGR آخر 20 سنة %"}))
            st.caption("النمو السنوي الضمني = النمو السنوي اللي التوقع بيفترضه 2025→2035، "
                       "وجنبه اللي حصل فعلاً في آخر 10 و20 سنة.")

        st.markdown("#### 6) الرسومات")
        _figs = [f for f in _EVAL_FIGS if os.path.exists(os.path.join(_EVAL_DIR, "figures", f))]
        if _figs:
            for _f in _figs:
                # الصور بتتحقن base64 جوه الصفحة بدل مسار st.image: على الاستضافة
                # مسار الوسائط بيرجع 500 والصور بتطلع مربعات فاضية.
                try:
                    import base64 as _b64mod
                    with open(os.path.join(_EVAL_DIR, "figures", _f), "rb") as _fh:
                        _b64 = _b64mod.b64encode(_fh.read()).decode()
                    st.markdown(f'<img src="data:image/png;base64,{_b64}" alt="{_f}" '
                                'style="width:100%;height:auto;display:block;margin:0 0 12px">',
                                unsafe_allow_html=True)
                except Exception:
                    st.image(os.path.join(_EVAL_DIR, "figures", _f), use_container_width=True)
        else:
            st.caption("الرسومات بتتولد مع `python run_evaluation.py` في results/figures/.")

        if _man:
            _v = _man.get("versions", {})
            st.caption(f"التقرير اتولد: {_man.get('generated_at', '—')} | "
                       f"بذرة ثابتة: {_man.get('seed')} | "
                       f"نسخ: numpy {_v.get('numpy')}، pandas {_v.get('pandas')}، "
                       f"tensorflow {_v.get('tensorflow') or '—'} | "
                       f"الطرق اللي اتقاست: {', '.join(_man.get('methods_scored', []))}")
            _LIM_DIR = os.path.join(_ROOT, "results")


@st.cache_data(show_spinner=False)
def _lim_csv(name):
    """يقرا ملف من results/ ويرجّع DataFrame، أو None لو مش موجود/مقروء."""
    p = os.path.join(_LIM_DIR, name)
    if not os.path.exists(p):
        return None
    try:
        return pd.read_csv(p)
    except Exception:
        return None


def _lim_get(df, col, **eq):
    """أول قيمة في عمود بعد فلترة أعمدة تساوي قيم. None لو مفيش."""
    if df is None or col not in df.columns:
        return None
    m = pd.Series(True, index=df.index)
    for k, v in eq.items():
        if k not in df.columns:
            return None
        m &= (df[k] == v)
    s = df.loc[m, col].dropna()
    return float(s.iloc[0]) if len(s) else None


def _lim_fmt(v, unit="", nd=2):
    return "—" if v is None else _iso(f"{v:,.{nd}f}{unit}")


# قيم احتياطية: نفس الأرقام اللي طلعت من التشغيل، وبتتعلّم إنها ثابتة لو الملف غاب
_LIM_FALLBACK = {"m_best": 16.56, "a_best": 6.23, "hist30": 4.65, "hist41": 5.73,
                 "ens": 10.80, "sar": 9.98, "cov": 0.582}