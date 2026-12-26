# -*- coding: utf-8 -*-
"""ستايل الداشبورد: جداول الشريط جوه الخلية + شارت «% التغيّر حتى ٢٠٣٥».

ملف واحد بس. مفيش أي حاجة تتعمل غير:

    from ui_style import dtable, pct_bars

وبعد كده بدل كل `st.dataframe(df)` اكتب `dtable(df)`.
الـ CSS بيتحطّ لوحده أول مرة تستخدم أي دالة.

الترتيب: الرقم هو البطل. الرقم أبيض غامق 13.5px بأرقام جدولية (tabular)،
وعلى اليمين في كل خلية بنفس الحجم والمحاذاة. الشريط بقى شريط خلفي هادي:
لون العمود الترتيبي بيمسك الخلية كلها بشفافية خفيفة، والجزء اللي بطول القيمة
أغمق شوية وبينتهي بتدرّج مش بحد حاد — فاللون بيقول الترتيب من غير ما يزاحم
الأرقام. الطول واللون بيتحسبوا من الأرقام نفسها وقت الرسم.

الاتجاه: غيّر STYLE في أول الملف
    "b"  جسور (الافتراضي): كارت، أشرطة مشبعة، رأس غامق
    "q"  هادي: خطوط منقّطة، أشرطة غامقة، من غير كارت
    "s"  سلك ونقطة: مسار رفيع والنقطة على القيمة، من غير كارت ولا خطوط صفوف

الوضع بيتحدد من شكل الجدول نفسه، مش من اختيارك:
    شبكة  : ٨ أعمدة رقمية أو أكتر، أو ٦+ وملفيش عمود نص
            خلفية حرارية + الرقم عادي + حلقة خضراء على أحسن خلية في كل عمود
    صفوف  : من ١ لـ ٧ أعمدة رقمية، وعمود نص واحد على الأكثر، و١٢ صف أو أقل
            الشريط جوه الخلية، وترتيب كل عمود أخضر/أحمر
    عادي  : أي حاجة تانية (جداول طويلة، نص بس)
            تايبوجرافي بس، من غير أشرطة ولا ألوان ترتيب

تفاصيل الجدول:
    dtable(df)                          # الشريط بيتفعّل لوحده
    dtable(df, best_row="min")          # يعلّم أفضل صف (محسوب من القيم)
    dtable(df, best_row=3)              # أو صف بعينه (0-based)
    dtable(df, best_cell="min")         # يعلّم أحسن خلية في كل عمود رقمي
    dtable(df, verdict_col="النتيجة")   # يلوّن عمود النتيجة العربي
    dtable(df, sign_cols=["التغيّر %"]) # أرقام ملوّنة بالموجب/السالب، من غير شريط
    dtable(df, digits=2)                # عدد الأرقام العشرية
    dtable(df, best_color="cyan")       # علّم الأفضل بالسماوي بدل الأخضر

العمود الأول نص (اسم الكيان/الطريقة)، وباقي الأعمدة أرقام أو نص.
الأرقام بتتكتب LTR تلقائيًا، والأسماء الطويلة بتاخد سطرين وبتظهر كاملة
في tooltip، وآخر عمود مش بيتقص في RTL.

تفاصيل الشارت:
    pct_bars(["Egypt", "India", ...], [96, 78, ...])
    pct_bars(["Canada"], [62])           # كيان واحد: عمود واحد كبير
    pct_bars(labels, values, title="...", sub="...", chip="...")
"""

AUTO_BEST = True     # يعلّم أفضل صف تلقائيًا في جداول المقارنة (عمودين رقم وأكتر)
BAR_MODES = ("q", "b", "s")   # الاتجاهات اللي بترسم الشريط/المسار جوه الخلية
STYLE = "b"          # الاتجاه: "b" جسور (افتراضي) | "q" هادي

import html

try:
    import pandas as pd
except Exception:          # pragma: no cover
    pd = None

try:
    import streamlit as _st
except Exception:          # pragma: no cover
    _st = None


# ============================================================
# 1) الـ CSS
# ============================================================
CSS = """
<style>
/* ================= جداول: ٣ اتجاهات ================= */
/* STYLE = "a" | "b" | "c" في أول الملف بيختار الاتجاه. كلهم بنفس HTML. */
@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Sans+Arabic:wght@400;500;600;700&family=IBM+Plex+Mono:wght@400;500;600&family=Noto+Naskh+Arabic:wght@400;600;700&display=swap');

.sbx-scroll{
  overflow-x:auto;margin:2px 0 6px;
  font-family:"IBM Plex Sans Arabic","Noto Sans Arabic","Cairo","Tajawal",
    system-ui,-apple-system,"Segoe UI",sans-serif;
  -webkit-font-smoothing:antialiased;-moz-osx-font-smoothing:grayscale;
}
/* من غير overflow:hidden هنا: الجدول الأوسع من الشاشة لازم يتسحب جوه
   .sbx-scroll، ولو الحاوية الداخلية قصّته مش هيبان منه حاجة غير أول عمود. */
.sbx-grid{direction:rtl;background:rgba(6,12,30,.50);}
.sbx-grid table{
  width:100%;border-collapse:separate;border-spacing:0;direction:rtl;
  table-layout:fixed;margin:0;
}
/* سطر واحد لكل خلية: مفيش أي رقم بيتقسم حرف حرف ولا اسم دولة بيتقص في نص
   الكلمة. الاسم الطويل بياخد «…» وآخره ظاهر في tooltip، والجدول اللي أعرض من
   الشاشة بيتسحب أفقي جوه .sbx-scroll بدل ما يتضغط. */
.sbx-grid th,.sbx-grid td{white-space:nowrap;}
.sbx-grid .sbx-label{
  display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;
}
.sbx-grid .c{text-align:center;}
.sbx-grid .sbx-num,.sbx-grid .sbx-ci{
  direction:ltr;unicode-bidi:isolate;
  font-family:"IBM Plex Mono","Roboto Mono",ui-monospace,"DejaVu Sans Mono",monospace;
  font-variant-numeric:tabular-nums;font-feature-settings:"tnum" 1,"zero" 1;
  letter-spacing:-.01em;
}
.sbx-grid .sbx-ci{display:inline-block;}
.sbx-grid .sbx-v{font-weight:700;white-space:nowrap;}

/* ===== الأفضل: أخضر صريح (الافتراضي) ===== */
.sbx-grid tr.sbx-best td{background:rgba(87,199,133,.06);}
.sbx-grid tr.sbx-best .sbx-label{font-weight:700;}
.sbx-grid tr.sbx-best .sbx-num{font-weight:600;}
/* وضع الشبكة: حلقة على أحسن خلية في كل عمود */
.sbx-grid td.sbx-ring{box-shadow:inset 0 0 0 1.5px rgba(87,199,133,.95);}
.sbx-grid td.sbx-ring .sbx-num{color:#eafff2;font-weight:700;}

.sbx-grid .sbx-num.sbx-bc{
  background:var(--sbx-g);color:var(--sbx-ink)!important;font-weight:700;
  border-radius:4px;padding:1px 7px;
}
/* اختياري: best_color="cyan" يرجّع التظليل السماوي القديم */
.sbx-cyan tr.sbx-best td{background:rgba(53,200,255,.10);}
.sbx-cyan tr.sbx-best .sbx-label{color:#5fd8ff!important;font-weight:700;}
.sbx-cyan tr.sbx-best .sbx-num,
.sbx-cyan tr.sbx-best .sbx-txt,
.sbx-cyan tr.sbx-best .sbx-ci,
.sbx-cyan tr.sbx-best .sbx-v{color:#eaf2ff!important;}
.sbx-cyan .sbx-num.sbx-bc{background:rgba(53,200,255,.13);color:#7fe0ff!important;}
.sbx-grid .sbx-num.sbx-up{color:#4ade80!important;}
.sbx-grid .sbx-num.sbx-dn{color:#ff8f8f!important;}

/* ================= شريط داخل الخلية (الاتجاهان q و b) ================= */
/* الرقم هو البطل: الشريط بقى شريط خلفي هادي، والرقم فوقه */
.sbx-bar{
  position:relative;display:block;width:100%;box-sizing:border-box;
  padding:3px 9px;border-radius:0;
  background:rgba(255,255,255,.022);
  text-align:right;line-height:1.4;
  font-family:"IBM Plex Mono","Roboto Mono",ui-monospace,"DejaVu Sans Mono",monospace;
  font-variant-numeric:tabular-nums;font-feature-settings:"tnum" 1,"zero" 1;
  font-size:13px;font-weight:600;letter-spacing:-.01em;
  color:#f6faff;direction:ltr;unicode-bidi:isolate;
}
.sbx-bar:before{
  content:"";position:absolute;top:0;bottom:0;right:0;left:auto;
  width:calc(var(--f) * 100%);border-radius:0;
  -webkit-mask-image:linear-gradient(270deg,#000 60%,rgba(0,0,0,.35) 84%,rgba(0,0,0,0) 100%);
  mask-image:linear-gradient(270deg,#000 60%,rgba(0,0,0,.35) 84%,rgba(0,0,0,0) 100%);
  transition:width .5s cubic-bezier(.2,.8,.2,1);
}
.sbx-bar .sbx-val{position:relative;z-index:1;display:block;font-weight:700;}

/* ---------- q) هادي: خطوط منقّطة، شريط متوسط اللون ---------- */
.sbx-v-q{--sbx-g:#57c785;--sbx-ink:#06210f;}
.sbx-v-q .sbx-grid{
  border:0;border-radius:0;background:transparent;
  border-top:1px solid rgba(255,255,255,.22);
  border-bottom:1px solid rgba(255,255,255,.18);
}
.sbx-v-q .sbx-grid thead th{
  background:transparent;border-bottom:1px solid rgba(255,255,255,.18);
  box-shadow:0 3px 0 -2px rgba(255,255,255,.09);
  padding:13px 16px 11px;font-size:9.5px;font-weight:600;letter-spacing:.18em;
  text-transform:uppercase;color:#7d92b4;text-align:right;white-space:nowrap;
}
.sbx-v-q .sbx-grid thead th.ar{
  letter-spacing:0;text-transform:none;font-size:12.5px;color:#c2d1e8;
}
.sbx-v-q .sbx-grid tbody td{
  padding:6px 10px;border-bottom:1px dotted rgba(255,255,255,.13);
  font-size:12.5px;color:#c6d5ea;text-align:right;vertical-align:middle;
}
.sbx-v-q .sbx-grid tbody tr:last-child td{border-bottom:0;}
.sbx-v-q .sbx-grid th + th,.sbx-v-q .sbx-grid td + td{border-left:0;}
.sbx-v-q .sbx-grid .sbx-rowhead{background:transparent;padding:10px 14px;}
.sbx-v-q .sbx-grid .sbx-label{font-size:13.5px;font-weight:600;color:#eef4ff;line-height:1.4;}
.sbx-v-q .sbx-grid .sbx-txt{font-size:12.5px;color:#93a8c9;padding:10px 14px;}
.sbx-v-q .sbx-grid .sbx-v{font-size:12px;}






.sbx-v-q .sbx-bar{padding:3px 8px;background:rgba(255,255,255,.02);}
.sbx-v-q .sbx-bar.b0{background:rgba(46,148,100,.055);}
.sbx-v-q .sbx-bar.b1{background:rgba(44,122,134,.048);}
.sbx-v-q .sbx-bar.b2{background:rgba(43,100,132,.045);}
.sbx-v-q .sbx-bar.b3{background:rgba(63,95,134,.038);}
.sbx-v-q .sbx-bar.b4{background:rgba(156,69,92,.052);}
.sbx-v-q .sbx-bar:before{background:rgba(43,100,132,.20);}
.sbx-v-q .sbx-bar.b0:before{background:rgba(46,148,100,0.38);}
.sbx-v-q .sbx-bar.b1:before{background:rgba(44,122,134,0.33);}
.sbx-v-q .sbx-bar.b2:before{background:rgba(43,100,132,0.3);}
.sbx-v-q .sbx-bar.b3:before{background:rgba(63,95,134,0.25);}
.sbx-v-q .sbx-bar.b4:before{background:rgba(156,69,92,0.36);}


.sbx-v-q .sbx-grid tbody tr:hover td{background:rgba(255,255,255,.03);}
.sbx-v-q .sbx-grid tbody tr.sbx-best td{background:rgba(87,199,133,.055);}
.sbx-v-q .sbx-grid tbody tr.sbx-best .sbx-label{color:#8ff0bb;}
.sbx-v-q .sbx-grid tbody tr.sbx-best td:first-child{box-shadow:inset -3px 0 0 #57c785;}
.sbx-v-q .sbx-grid tbody tr.sbx-best .sbx-num,
.sbx-v-q .sbx-grid tbody tr.sbx-best .sbx-txt,
.sbx-v-q .sbx-grid tbody tr.sbx-best .sbx-ci,
.sbx-v-q .sbx-grid tbody tr.sbx-best .sbx-v{color:inherit!important;}

/* ---------- b) جسور: كارت، أشرطة مشبعة، حرارة لونية ---------- */
.sbx-v-b{--sbx-g:#57c785;--sbx-ink:#06210f;}
.sbx-v-b .sbx-grid{
  border:1px solid rgba(255,255,255,.09);border-radius:16px;
  background:linear-gradient(180deg,rgba(17,29,56,.95),rgba(9,17,36,.95));
  box-shadow:0 30px 70px -46px #000,inset 0 1px 0 rgba(255,255,255,.06);
  overflow:hidden;
}
.sbx-v-b .sbx-grid thead th{
  background:linear-gradient(180deg,rgba(255,255,255,.06),rgba(255,255,255,.02));
  border-bottom:1px solid rgba(255,255,255,.10);
  padding:14px 16px 12px;font-size:10px;font-weight:700;letter-spacing:.14em;
  text-transform:uppercase;color:#9fb3d4;text-align:right;white-space:nowrap;
}
.sbx-v-b .sbx-grid thead th.ar{letter-spacing:0;text-transform:none;font-size:12.5px;color:#dbe7fa;}
.sbx-v-b .sbx-grid tbody td{
  padding:7px 10px;border-bottom:1px solid rgba(255,255,255,.045);
  font-size:12.5px;color:#c9d8ee;text-align:right;vertical-align:middle;
}
.sbx-v-b .sbx-grid tbody tr:last-child td{border-bottom:0;}
.sbx-v-b .sbx-grid th + th,.sbx-v-b .sbx-grid td + td{border-left:0;}
.sbx-v-b .sbx-grid .sbx-rowhead{background:transparent;padding:12px 16px;}
.sbx-v-b .sbx-grid .sbx-label{font-size:13.5px;font-weight:600;color:#f2f7ff;line-height:1.4;}
.sbx-v-b .sbx-grid .sbx-txt{font-size:12.5px;color:#8fa4c6;padding:12px 16px;}
.sbx-v-b .sbx-grid .sbx-v{font-size:12px;}
.sbx-v-b .sbx-bar{
  height:27px;padding:4px 10px;border-radius:0;font-size:13.5px;font-weight:700;
  line-height:19px;color:#ffffff;background:transparent;
}
.sbx-v-b .sbx-bar{background:rgba(140,170,210,.045);}
.sbx-v-b .sbx-bar.b0{background:rgba(87,199,133,.075);}
.sbx-v-b .sbx-bar.b1{background:rgba(63,182,172,.065);}
.sbx-v-b .sbx-bar.b2{background:rgba(74,143,214,.060);}
.sbx-v-b .sbx-bar.b3{background:rgba(79,127,192,.050);}
.sbx-v-b .sbx-bar.b4{background:rgba(224,90,114,.070);}
.sbx-v-b .sbx-bar:before{background:rgba(140,170,210,.18);}
.sbx-v-b .sbx-bar.b0:before{background:rgba(87,199,133,0.36);}
.sbx-v-b .sbx-bar.b1:before{background:rgba(63,182,172,0.32);}
.sbx-v-b .sbx-bar.b2:before{background:rgba(74,143,214,0.3);}
.sbx-v-b .sbx-bar.b3:before{background:rgba(79,127,192,0.25);}
.sbx-v-b .sbx-bar.b4:before{background:rgba(224,90,114,0.34);}
.sbx-v-b .sbx-grid tbody tr.sbx-best .sbx-bar .sbx-val{color:#ffffff;}
.sbx-v-b .sbx-grid tbody tr:hover td{background:rgba(255,255,255,.035);}
.sbx-v-b .sbx-grid tbody tr.sbx-best td{background:rgba(87,199,133,.07);}
.sbx-v-b .sbx-grid tbody tr.sbx-best .sbx-label{color:#8ff0bb;font-weight:700;}
.sbx-v-b .sbx-grid tbody tr.sbx-best td:first-child{box-shadow:inset -4px 0 0 #57c785;}
.sbx-v-b .sbx-grid tbody tr.sbx-best .sbx-num,
.sbx-v-b .sbx-grid tbody tr.sbx-best .sbx-txt,
.sbx-v-b .sbx-grid tbody tr.sbx-best .sbx-ci,
.sbx-v-b .sbx-grid tbody tr.sbx-best .sbx-v{color:inherit!important;}

/* ---------- s) سلك ونقطة: مسار رفيع والنقطة على القيمة ---------- */
.sbx-v-s .sbx-grid{
  background:transparent;border:0;border-radius:0;
  border-top:1px solid rgba(255,255,255,.13);border-bottom:1px solid rgba(255,255,255,.13);
}
.sbx-v-s .sbx-grid thead th{
  background:transparent;border-bottom:1px solid rgba(255,255,255,.13);
  padding:12px 14px 10px;font-size:9.5px;font-weight:600;letter-spacing:.16em;
  text-transform:uppercase;color:#8ea3c4;text-align:right;white-space:nowrap;
}
.sbx-v-s .sbx-grid thead th.ar{letter-spacing:0;text-transform:none;font-size:12px;color:#cbd8ee;}
.sbx-v-s .sbx-grid tbody td{
  padding:9px 12px;border:0;font-size:12.5px;color:#c6d5ea;text-align:right;vertical-align:middle;
}
.sbx-v-s .sbx-grid .sbx-rowhead{background:transparent;padding:9px 14px;}
.sbx-v-s .sbx-grid .sbx-label{font-size:13.5px;font-weight:600;color:#eef4ff;line-height:1.35;}
.sbx-v-s .sbx-grid .sbx-txt{font-size:12.5px;color:#93a8c9;padding:9px 14px;}
.sbx-v-s .sbx-rl{display:flex;align-items:center;gap:12px;width:100%;}
.sbx-v-s .sbx-rail{position:relative;flex:1 1 auto;height:12px;min-width:36px;direction:ltr;}
.sbx-v-s .sbx-rail:before{content:"";position:absolute;top:50%;left:0;right:0;height:1px;
  margin-top:-.5px;background:rgba(255,255,255,.10);}
.sbx-v-s .sbx-rail i{position:absolute;top:50%;width:7px;height:7px;margin-top:-3.5px;
  border-radius:50%;left:calc(var(--p) * (100% - 7px));background:#3a6483;}
.sbx-v-s .sbx-rail i.b0{background:#4fbf80;box-shadow:0 0 0 3px rgba(87,199,133,.15);}
.sbx-v-s .sbx-rail i.b1{background:#379184;}
.sbx-v-s .sbx-rail i.b2{background:#4276ab;}
.sbx-v-s .sbx-rail i.b3{background:#526889;}
.sbx-v-s .sbx-rail i.b4{background:#cf687f;box-shadow:0 0 0 3px rgba(224,114,138,.13);}
.sbx-v-s .sbx-rl .sbx-num{flex:0 0 58px;text-align:left;direction:ltr;
  font-variant-numeric:tabular-nums;font-feature-settings:"tnum" 1,"zero" 1;
  font-size:13.5px;font-weight:700;letter-spacing:-.01em;color:#f2f7ff;}
.sbx-v-s .sbx-grid tbody tr.sbx-best td{background:transparent;}
.sbx-v-s .sbx-grid tbody tr.sbx-best .sbx-label{color:#8ff0bb;}
.sbx-v-s .sbx-grid tbody tr.sbx-best .sbx-rl .sbx-num{color:#ffffff;}
.sbx-v-s .sbx-grid tbody tr.sbx-best .sbx-rl .sbx-rail i.b0{box-shadow:0 0 0 5px rgba(87,199,133,.26);}
.sbx-v-s .sbx-grid tbody tr:hover td{background:rgba(255,255,255,.025);}

/* الجداول العادية (بيانات، مش مقارنة): صفوف أقصر من غير تعليم */
.sbx-scroll[data-mode="plain"] .sbx-grid tbody td{padding-top:6px;padding-bottom:6px;}
.sbx-scroll[data-mode="plain"] .sbx-grid tbody .sbx-label{font-weight:500;font-size:13px;}
.sbx-scroll[data-mode="plain"] .sbx-grid tbody .sbx-num{font-size:12.5px;color:#cfdcef;}

/* صف واحد بس؟ خليه يتنفس */
.sbx-grid tbody tr:only-child td{padding-top:20px;padding-bottom:20px;}
.sbx-grid tbody tr:only-child .sbx-label{font-size:15px;}
.sbx-grid tbody tr:only-child .sbx-num{font-size:13.5px;}

/* ================= شارت: % التغيّر ================= */
.sbx-bars{
  direction:rtl;background:linear-gradient(180deg,rgba(255,255,255,.052),rgba(255,255,255,.016));
  border:1px solid rgba(53,200,255,.15);border-radius:18px;
  padding:18px 22px 16px;margin:2px 0 6px;
  box-shadow:0 34px 70px -46px #000;
}
.sbx-bars .sbx-bh{display:flex;align-items:center;justify-content:space-between;gap:14px;}
.sbx-bars .sbx-bt{font-size:14px;font-weight:700;color:#dbe7ff;}
.sbx-bars .sbx-bt small{display:inline-block;unicode-bidi:isolate;
  font-size:11.5px;font-weight:400;color:#7f95bd;margin-inline-start:10px;}
.sbx-bars .sbx-chip{
  font-size:11px;color:#9fc4e8;background:rgba(53,200,255,.10);
  border:1px solid rgba(53,200,255,.26);padding:4px 11px;border-radius:999px;
  white-space:nowrap;
}
.sbx-bars .sbx-prog{
  height:2px;border-radius:2px;background:rgba(255,255,255,.06);
  overflow:hidden;margin:12px 0 22px;
}
.sbx-bars .sbx-prog i{
  display:block;height:100%;width:0;
  background:linear-gradient(90deg,#1e5cff,#35c8ff);
  animation:sbxScan 1.15s cubic-bezier(.4,0,.2,1) both;
}
@keyframes sbxScan{to{width:100%}}
.sbx-bars .sbx-chart{display:flex;align-items:flex-end;margin-bottom:34px;}
.sbx-bars .sbx-yaxis{width:44px;height:250px;position:relative;flex:0 0 44px;}
.sbx-bars .sbx-yaxis span{
  position:absolute;left:0;transform:translateY(50%);font-size:10.5px;color:#5d7099;
  font-family:ui-monospace,"DejaVu Sans Mono",monospace;
  direction:ltr;unicode-bidi:isolate;
}
.sbx-bars .sbx-plot{
  flex:1;display:grid;align-items:stretch;height:250px;position:relative;
  border-bottom:1px solid rgba(53,200,255,.30);padding:0 6px;
}
.sbx-bars .sbx-gl{position:absolute;left:0;right:0;height:1px;background:rgba(255,255,255,.05);}
.sbx-bars .sbx-zero{position:absolute;left:0;right:0;height:1px;background:rgba(53,200,255,.35);}
.sbx-bars .sbx-col{position:relative;height:100%;}
.sbx-bars .sbx-bar{
  position:absolute;left:50%;transform:translateX(-50%);width:100%;max-width:46px;
  bottom:var(--b);height:var(--h);border-radius:7px 7px 2px 2px;
  background:linear-gradient(180deg,#5fd8ff,#1e5cff 82%);
  box-shadow:0 0 26px -8px rgba(53,200,255,.8);
  transform-origin:bottom;
  animation:sbxGrow .8s cubic-bezier(.18,.85,.24,1) both;animation-delay:var(--d);
}
.sbx-bars .sbx-bar.neg{
  border-radius:2px 2px 7px 7px;
  background:linear-gradient(180deg,#c97a7a,#8f4a4a 82%);
  box-shadow:0 0 26px -8px rgba(201,122,122,.6);
  transform-origin:top;
}
@keyframes sbxGrow{from{transform:translateX(-50%) scaleY(0);opacity:.55}
                   to{transform:translateX(-50%) scaleY(1);opacity:1}}
.sbx-bars .sbx-val{
  position:absolute;left:0;right:0;text-align:center;bottom:var(--v);
  font-size:12.5px;font-weight:700;color:#9fe8ff;direction:ltr;
  font-variant-numeric:tabular-nums;opacity:0;
  animation:sbxPop .4s ease both;animation-delay:calc(var(--d) + .55s);
}
@keyframes sbxPop{to{opacity:1}}
.sbx-bars .sbx-name{
  position:absolute;bottom:-26px;left:-14px;right:-14px;text-align:center;
  font-size:11px;color:#93a8c9;white-space:nowrap;opacity:0;overflow:hidden;
  text-overflow:ellipsis;
  animation:sbxPop .4s ease both;animation-delay:calc(var(--d) + .1s);
}
.sbx-bars .sbx-legend{margin-top:14px;font-size:11.5px;color:#6f86ae;}
/* كيان واحد */
.sbx-bars.sbx-single .sbx-plot{grid-template-columns:1fr;}
.sbx-bars.sbx-single .sbx-bar{max-width:96px;}
.sbx-bars.sbx-single .sbx-val{font-size:30px;color:#7fe0ff;}
.sbx-bars.sbx-single .sbx-name{font-size:13px;color:#c6d4ee;}
</style>
"""

_VERD = {
    "أفضل": "#6fda9b", "جيد": "#8ec9d8", "مقبول": "#93a8c9",
    "ضعيف": "#d9a05b", "أضعف": "#e0728a", "أسوأ": "#e0728a",
    "الطريقة الأولى أحسن": "#6fda9b", "الفرق مش مثبت": "#93a8c9",
}


# ============================================================
# 2) أدوات داخلية
# ============================================================
def _md(h):
    """أول رسم في الجلسة بياخد الـ CSS معاه، فمفيش عنصر زيادة ولا فراغ."""
    if _st is None:
        return h
    if not _st.session_state.get("_sbx_css"):
        h = CSS + h
        _st.session_state["_sbx_css"] = True
    _st.markdown(h, unsafe_allow_html=True)
    return h


def _is_num(v):
    try:
        float(v)
        return True
    except (TypeError, ValueError):
        return False


def _col_is_num(s):
    try:
        return str(s.dtype).startswith(("int", "float"))
    except Exception:
        return bool(len(s)) and all(_is_num(v) for v in s)


def _fmt(v, digits):
    if isinstance(v, str):
        return html.escape(v)
    try:
        return f"{float(v):,.{digits}f}"
    except (TypeError, ValueError):
        return html.escape(str(v))


def _txt(v, col, verdict_col):
    raw = str(v)
    if verdict_col is not None and col == verdict_col:
        return (f'<span class="sbx-v" style="color:{_VERD.get(raw, "#9fc4e8")}">'
                f'{html.escape(raw)}</span>')
    if raw.strip().startswith("["):
        return f'<span class="sbx-ci">{html.escape(raw)}</span>'
    return html.escape(raw)


# ============================================================
# 3) الجدول
# ============================================================
def _is_green(v):
    """best_color='green' يرجّع التظليل الأخضر القديم؛ أي حاجة تانية = الافتراضي."""
    return str(v).strip().lower() in ("green", "أخضر", "اخضر")


def _rank_best(df, num_cols, mode="min"):
    """أفضل صف محسوب من القيم نفسها: مجموع ترتيب الصف في كل عمود رقمي."""
    if not num_cols or len(df) == 0:
        return None
    ranks = []
    for c in num_cols:
        vals = []
        for v in df[c]:
            try:
                vals.append(float(v))
            except (TypeError, ValueError):
                vals.append(float("inf"))
        order = sorted(range(len(vals)), key=lambda i: vals[i], reverse=(mode == "max"))
        r = [0] * len(vals)
        for pos, i in enumerate(order):
            r[i] = pos
        ranks.append(r)
    tot = [sum(col) for col in zip(*ranks)]
    return df.index[min(range(len(tot)), key=lambda i: tot[i])]


def _bars(df, num_cols, sign_set):
    """طول الشريط + موضعه + لونه لكل خلية رقمية، محسوب من القيم نفسها وقت الرسم."""
    out = {}
    n = len(df)
    for c in num_cols:
        if c in sign_set:
            continue
        vals = []
        for v in df[c]:
            try:
                vals.append(float(v))
            except (TypeError, ValueError):
                vals.append(None)
        real = [v for v in vals if v is not None]
        if not real:
            continue
        lo, hi = min(real), max(real)
        span = (hi - lo) or 0.0
        order = sorted(range(n), key=lambda i: (vals[i] is None, vals[i]))
        rank = {idx: pos for pos, idx in enumerate(order)}
        for pos_i, i in enumerate(df.index):
            v = vals[pos_i]
            if v is None:
                continue
            p = 0.5 if span == 0 else (v - lo) / span
            f = 0.34 + 0.66 * p
            pos = rank.get(pos_i, 0)
            b = 0 if pos == 0 else (4 if pos == n - 1 else 1 + int(round((pos - 1) / max(n - 2, 1) * 2)))
            out[(i, c)] = (max(0.30, min(1.0, f)), b, p)
    return out


_HEAT = {"b": (0.05, 0.30), "q": (0.04, 0.24), "s": (0.03, 0.19)}


def _heat(df, num_cols, sign_set):
    """خلفية حرارية للشبكة: أخضر عند أقل قيمة في العمود، أحمر عند أعلاها."""
    lo_a, hi_a = _HEAT.get(STYLE, (0.05, 0.30))
    out = {}
    for c in num_cols:
        if c in sign_set:
            continue
        vals = []
        for v in df[c]:
            try:
                vals.append(float(v))
            except (TypeError, ValueError):
                vals.append(None)
        real = [v for v in vals if v is not None]
        if not real:
            continue
        lo, hi = min(real), max(real)
        span = (hi - lo) or 0.0
        for pos_i, i in enumerate(df.index):
            v = vals[pos_i]
            if v is None:
                continue
            p = 0.5 if span == 0 else (v - lo) / span
            a = lo_a + (hi_a - lo_a) * abs(p - 0.5) * 2
            rgb = "87,199,133" if p < 0.5 else "224,90,114"
            out[(i, c)] = f"rgba({rgb},{a:.3f})"
    return out


def _is_year_col(s):
    try:
        vals = [float(v) for v in s]
    except (TypeError, ValueError):
        return False
    if not vals:
        return False
    return all(v.is_integer() and 1900 <= v <= 2100 for v in vals)

def _mode(df, num_cols, txt_cols):
    """الوضع بيتحدد من شكل الجدول نفسه، مش من اختيار المستخدم.

    شبكة  : ٨ أعمدة رقمية أو أكتر، أو ٦+ وملفيش عمود نص
    صفوف  : من ١ لـ ٧ أعمدة رقمية، وعمود نص واحد على الأكثر، و١٢ صف أو أقل
    عادي  : أي حاجة تانية
    """
    n_num, n_txt, n = len(num_cols), len(txt_cols), len(df)
    _c0 = list(df.columns)[0]
    if _is_year_col(df[_c0]) or any(_is_year_col(df[c]) for c in num_cols):
        return "plain"
    if n_num >= 8:
        return "grid"
    if 1 <= n_num <= 7 and n_txt <= 1 and n <= 12:
        return "rank"
    return "plain"


def _numcell(i, c, v, digits, bc, scls, bars=None, heat=None, ring=False, mode="rank"):
    txt = _fmt(v, digits)
    if mode == "rank" and bars is not None and (i, c) in bars:
        f, b, p = bars[(i, c)]
        if STYLE == "s":
            return (f'<td class="c"><span class="sbx-rl">'
                    f'<span class="sbx-rail" style="--p:{1.0 - p:.3f}"><i class="b{b}"></i></span>'
                    f'<span class="sbx-num">{txt}</span></span></td>')
        return (f'<td class="c"><span class="sbx-bar b{b}" style="--f:{f:.3f}">'
                f'<span class="sbx-val">{txt}</span></span></td>')
    if mode == "grid":
        h = (heat or {}).get((i, c))
        style = f' style="background:{h}"' if h else ""
        cls = "c" + (" sbx-ring" if ring else "")
        return f'<td class="{cls}"{style}><span class="sbx-num">{txt}</span></td>'
    return (f'<td class="c"><span class="sbx-num{" sbx-bc" if (i, c) in bc else ""}{scls}">'
            f'{txt}</span></td>')


def dtable(df, best_row=None, best_cell=None, verdict_col=None,
           digits=2, num_width=None, text_width=280, show=True,
           best_color=None, sign_cols=None):
    """جدول الداشبورد. بيرجّع HTML ويرسمه في Streamlit (show=False يرجّع بس)."""
    cols = list(df.columns)
    rest = cols[1:]
    num_cols = [c for c in rest if _col_is_num(df[c])]
    txt_cols = [c for c in rest if c not in num_cols]
    mode = _mode(df, num_cols, txt_cols)
    _auto_nw = num_width is None
    if num_width is None:
        n = len(num_cols)
        num_width = 128 if n <= 4 else (112 if n <= 7 else 96)
    # أشرطة: خُد نسبة من العرض عشان الشريط يبان، والباقي للعمود النصّي
    _nw = f'{num_width}px'
    if _auto_nw and num_cols:
        _n = len(num_cols)
        if mode == "grid":
            _nw = '8%' if _n >= 8 else '10%'
        elif mode == "rank":
            if STYLE == "s":
                _pct = 22 if _n <= 2 else (18 if _n == 3 else (15 if _n == 4 else (12 if _n <= 7 else 9)))
            else:
                _pct = 20 if _n <= 2 else (15 if _n == 3 else (13 if _n == 4 else (10 if _n <= 7 else 8)))
            _nw = f'{_pct}%'

    def _tw(c):
        try:
            m = max(len(str(v)) for v in df[c])
        except Exception:
            m = 8
        return int(min(text_width, max(88, 8.6 * m + 26)))

    if mode == "plain":
        # جدول بيانات عادي: العمود الأول نصّي بعرض محدود، والباقي بيتوزّع بالتساوي
        _k = len(txt_cols) + len(num_cols)
        _lab = 40 if _k <= 2 else (34 if _k <= 4 else 28)
        _oth = round((100 - _lab) / max(_k, 1), 2)
        cg = (f'<colgroup><col style="width:{_lab}%">'
              + "".join(f'<col style="width:{_oth}%">' for _ in range(_k))
              + "</colgroup>")
    else:
        cg = ('<colgroup><col style="width:auto">'
              + "".join(f'<col style="width:{_tw(c)}px">' for c in txt_cols)
              + "".join(f'<col style="width:{_nw}">' for _ in num_cols)
              + "</colgroup>")
    head = ('<thead><tr><th class="ar">' + html.escape(str(cols[0])) + "</th>"
            + "".join(f'<th>{html.escape(str(c))}</th>' for c in txt_cols)
            + "".join(f'<th class="c">{html.escape(str(c))}</th>' for c in num_cols)
            + "</tr></thead>")

    # أفضل صف: لو جاي كنص ("min"/"max"/"auto") بنحسبه من القيم لحظة الرسم،
    # ولو مفيش best_row ومفيش best_cell بنعلّم أفضل صف تلقائيًا في جداول المقارنة بس.
    if isinstance(best_row, str):
        _m = best_row.strip().lower()
        if _m in ("min", "max", "auto"):
            best_row = _rank_best(df, num_cols, "max" if _m == "max" else "min")
    elif best_row is None and best_cell is None and AUTO_BEST and mode == "rank" \
            and len(num_cols) >= 2 and len(df) >= 3:
        best_row = _rank_best(df, num_cols, "min")

    bc = set()
    if best_cell in ("min", "max"):
        for c in num_cols:
            vals = [float(v) for v in df[c]]
            j = vals.index(min(vals) if best_cell == "min" else max(vals))
            bc.add((df.index[j], c))

    # وضع الشبكة: حلقة خضراء على أحسن خلية في كل عمود، من غير أي تعليم تاني
    rings = set()
    if mode == "grid":
        for c in num_cols:
            try:
                vals = [float(v) for v in df[c]]
            except (TypeError, ValueError):
                continue
            if vals:
                rings.add((df.index[vals.index(min(vals))], c))

    _sign = set(sign_cols or [])
    _bmap = _bars(df, num_cols, _sign) if (mode == "rank" and STYLE in BAR_MODES) else None
    _hmap = _heat(df, num_cols, _sign) if mode == "grid" else None

    body = ""

    def _scls(v, c):
        if c in _sign:
            try:
                f = float(v)
            except (TypeError, ValueError):
                return ""
            if f > 0:
                return " sbx-up"
            if f < 0:
                return " sbx-dn"
        return ""

    for i, row in df.iterrows():
        cls = ' class="sbx-best"' if best_row is not None and i == best_row else ""
        label = str(row[cols[0]])
        cells = "".join(
            f'<td class="sbx-txt">{_txt(row[c], c, verdict_col)}</td>' for c in txt_cols
        ) + "".join(_numcell(i, c, row[c], digits, bc, _scls(row[c], c),
                             _bmap, _hmap, (i, c) in rings, mode)
                    for c in num_cols)
        body += (f'<tr{cls}><td class="sbx-rowhead" title="{html.escape(label)}">'
                 f'<span class="sbx-label">{html.escape(label)}</span></td>{cells}</tr>')

    # أقل عرض للجدول: ١٠٨px لكل عمود رقمي (رقم في سطر واحد) و١٢٠px لكل عمود
    # نصي، زيادة على عمود الأسماء. أقل من كده — زي شاشة موبايل ٣٩٠px — الأرقام
    # كانت بتتقسم حرف حرف. العرض ده بيسيب الشكل على اللاب توب زي ما هو، وعلى
    # الموبايل بيخلّي الجدول يتسحب أفقي بدل ما يتضغط.
    _minw = 150 + 108 * len(num_cols) + 120 * len(txt_cols)
    out = (f'<div class="sbx-scroll sbx-v-{STYLE}" data-mode="{mode}">'
           f'<div class="sbx-grid"><table style="min-width:{_minw}px">{cg}{head}<tbody>{body}</tbody></table></div></div>')
    if str(best_color).strip().lower() in ("cyan", "سماوي", "ازرق", "أزرق"):
        out = out.replace('class="sbx-scroll', 'class="sbx-scroll sbx-cyan', 1)
    return _md(out) if show else out


# ============================================================
# 4) شارت % التغيّر
# ============================================================
def _nice(v):
    import math
    if v <= 0:
        return 1.0
    e = math.floor(math.log10(v))
    f = v / (10 ** e)
    for m in (1, 2, 2.5, 5, 10):
        if f <= m:
            return m * (10 ** e)
    return 10 ** (e + 1)


def _ticks(lo, hi, n=4):
    step = _nice((hi - lo) / n)
    a = int(lo // step) * step
    b = a
    out = []
    while b < hi - 1e-9:
        out.append(b)
        b += step
    out.append(b)
    return out


def pct_bars(labels, values, title="التغيّر المتوقع في الاستهلاك حتى ٢٠٣٥",
             sub="% مقابل ٢٠٢٥", chip=None, show=True):
    """شارت أعمدة متحرك: labels أسماء، values نسب التغيّر (بتقبل السالب)."""
    labels = list(labels)
    vals = [float(v) for v in values]
    if not vals:
        return "" if not show else None

    hi = max(max(vals), 0.0)
    lo = min(min(vals), 0.0)
    ticks = _ticks(lo, hi)
    tlo, thi = ticks[0], ticks[-1]
    span = (thi - tlo) or 1.0
    zero = (0 - tlo) / span * 100.0

    if chip is None:
        chip = f"{len(vals)} كيان" if len(vals) > 1 else (labels[0] if labels else "")
    single = " sbx-single" if len(vals) == 1 else ""

    grid = ""
    for t in ticks:
        grid += f'<div class="sbx-gl" style="bottom:{(t - tlo) / span * 100:.2f}%"></div>'
    yax = "".join(
        f'<span style="bottom:{(t - tlo) / span * 100:.2f}%">{t:g}</span>' for t in ticks)
    zero_line = (f'<div class="sbx-zero" style="bottom:{zero:.2f}%"></div>'
                 if lo < 0 < hi else "")

    cols = ""
    for i, (n, v) in enumerate(zip(labels, vals)):
        h = abs(v) / span * 100.0
        base = zero if v >= 0 else zero - h
        d = 0.055 * i
        if v >= 0:
            vpos = base + h
            voff = "6px"
        else:
            vpos = base
            voff = "-22px"
        cols += (
            f'<div class="sbx-col" style="--d:{d:.3f}s">'
            f'<div class="sbx-bar{" neg" if v < 0 else ""}" '
            f'style="--b:{base:.2f}%;--h:{h:.2f}%;--d:{d:.3f}s"></div>'
            f'<div class="sbx-val" style="--v:calc({vpos:.2f}% + {voff});--d:{d:.3f}s">'
            f'{v:+.0f}%</div>'
            f'<div class="sbx-name" style="--d:{d:.3f}s">{html.escape(str(n))}</div></div>'
        )

    out = f'''<div class="sbx-bars{single}">
  <div class="sbx-bh"><div class="sbx-bt">{html.escape(title)}<small>{html.escape(sub)}</small></div>
  <div class="sbx-chip">{html.escape(chip)}</div></div>
  <div class="sbx-prog"><i></i></div>
  <div class="sbx-chart">
    <div class="sbx-yaxis">{yax}</div>
    <div class="sbx-plot" style="grid-template-columns:repeat({len(vals)},1fr)">
      {grid}{zero_line}{cols}
    </div>
  </div>
</div>'''
    return _md(out) if show else out


# اختصار اختياري لو حبّ يكتب أقل
def inject_css(force=False):
    """يحطّ الـ CSS لوحده. مش محتاجها في تطبيق صفحة واحدة.

    لو التطبيق فيه أكتر من صفحة (multipage) نادي inject_css(force=True)
    في أول كل صفحة، لأن الـ CSS بيتمسح مع تغيير الصفحة.
    """
    if _st is not None and (force or not _st.session_state.get("_sbx_css")):
        _st.markdown(CSS, unsafe_allow_html=True)
        _st.session_state["_sbx_css"] = True
