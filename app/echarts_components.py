"""مكوّنات ECharts التفاعلية: خريطة العالم، سباق الدول، ونطاق الثقة لمصر.

كل حاجة محلية: مكتبة ECharts وملف الخريطة (GeoJSON) موجودين جوه المشروع في
app/static، فالمكوّنات بتشتغل من غير إنترنت وقت العرض.

الملفات بتتقدّم من Streamlit نفسه عبر «static file serving»
(مفعّل في .streamlit/config.toml). لو الإعداد ده مش مفعّل (مثلاً التطبيق
اتشغّل من فولدر تاني)، الكود بيرجع يحقن المكتبة والخريطة جوه الصفحة نفسها
عشان الرسوم تفضل شغالة.
"""
import json
import os

import streamlit as st
import streamlit.components.v1 as components

_HERE = os.path.dirname(os.path.abspath(__file__))
_STATIC = os.path.join(_HERE, "static")
BASE_URL = "/app/static"

with open(os.path.join(_HERE, "world_name_map.json"), encoding="utf-8") as _f:
    _WORLD_NAMES = json.load(_f)


def world_name(country):
    """اسم الدولة زي ما هو مكتوب في ملف الخريطة (world.json)، أو None لو مش موجودة فيه."""
    return _WORLD_NAMES.get(country)


def _read(*parts):
    with open(os.path.join(_STATIC, *parts), encoding="utf-8") as f:
        return f.read()


def _json(obj):
    # </ بينكسر لو جوه <script>، فبنهرّبه
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")


def _static_serving():
    return False


def _page(js_name, data, height):
    payload = _json(data)
    if _static_serving():
        head = f'<link rel="stylesheet" href="{BASE_URL}/css/charts.css">'
        scripts = (
            f'<script src="{BASE_URL}/vendor/echarts.min.js"></script>\n'
            f'<script>window.CHART_DATA={payload};window.ASSET_BASE="{BASE_URL}";</script>\n'
            f'<script src="{BASE_URL}/js/{js_name}"></script>'
        )
    else:
        # خطة بديلة: كل حاجة جوه الصفحة (أبطأ في التحميل، بس بتشتغل في أي إعداد)
        extra = ""
        if js_name == "world_map.js":
            extra = f"<script>window.WORLD_GEO={_read('vendor', 'world.json')};</script>\n"
        head = f"<style>{_read('css', 'charts.css')}</style>"
        scripts = (
            f"<script>{_read('vendor', 'echarts.min.js')}</script>\n"
            f"<script>window.CHART_DATA={payload};window.ASSET_BASE='';</script>\n"
            f"{extra}<script>{_read('js', js_name)}</script>"
        )
    return (
        '<!DOCTYPE html><html lang="ar" dir="rtl"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        f"{head}</head><body><div id=\"app\"></div>{scripts}</body></html>"
    )


def _render(js_name, data, height):
    components.html(_page(js_name, data, height), height=height, scrolling=False)


# خريطة العالم بقت مكوّن ثنائي الاتجاه (declare_component) بدل iframe ثابت:
# عشان الاختيار يروح ويجي بين القائمة في الصفحة والخريطة. المكوّن بيقرأ
# index.html من app/static/wmap، وبيقدر يبعت قيمة Python تسمعها.
_WMAP_DIR = os.path.join(_STATIC, "wmap")
_world_map_comp = components.declare_component("world_map", path=_WMAP_DIR)


def render_world_map(data, selection=None, height=1150, key="wmap"):
    """خريطة العالم: زوم وسحب ولمس، والضغط على دولة يفتح لوحة تفاصيلها.

    selection: الاختيار الحالي (قائمة أسماء دول/قارات) — الخريطة بتعرضه في
    خانات المقارنة. القيمة الراجعة: {"selection": [...]} بآخر اختيار
    المستخدم عمله على الخريطة (أو None أول مرة قبل أي تفاعل)."""
    return _world_map_comp(data=data, selection=list(selection or []), height=int(height),
                           key=key, default=None)


def render_bar_race(data, height=680):
    """سباق الدول: ترتيب أكبر الدول استهلاكاً سنة بسنة."""
    _render("bar_race.js", data, height)


def render_confidence_band(data, height=560):
    """نطاق الثقة حوالين توقع مصر."""
    _render("confidence_band.js", data, height)


# ---------------------------------------------------------------------------
# عدّاد أرقام الكروت (st.metric) لما سنة العرض تتغيّر.
# مش بنستبدل st.metric ولا بنلمس قيمته: بنراقب النص اللي Streamlit كتبه بنفسه،
# وبنعدّ من الرقم القديم للجديد، وآخر فريم بيكتب النص الأصلي بالحرف زي ما هو.
# أي نص مش رقم بيتساب زي ما هو، وأول تحميل مش بيتحرك، ولو النظام طالب تقليل
# الحركة (prefers-reduced-motion) مفيش أي حاجة بتحصل.
_COUNTER_HTML = r"""<!DOCTYPE html><html><head><meta charset="utf-8"></head><body>
<script>
(function () {
  var W = window.parent, D = W.document;
  try { if (W.matchMedia && W.matchMedia('(prefers-reduced-motion: reduce)').matches) { return; } } catch (e) { return; }
  var SEL = '[data-testid="stMetricValue"] p';
  var seen = new WeakMap();

  function parse(t) {
    var m = /^([+-]?)([0-9][0-9,]*(?:\.[0-9]+)?)([\s\S]*)$/.exec((t || '').trim());
    if (!m) { return null; }
    var dec = (m[2].split('.')[1] || '').length;
    var val = parseFloat(m[2].replace(/,/g, ''));
    if (!isFinite(val)) { return null; }
    return { sign: m[1], val: val, dec: dec, suffix: m[3], comma: m[2].indexOf(',') >= 0 };
  }
  function fmt(v, p) {
    var s = v.toFixed(p.dec);
    if (p.comma) { var parts = s.split('.'); parts[0] = parts[0].replace(/\B(?=(\d{3})+(?!\d))/g, ','); s = parts.join('.'); }
    return p.sign + s + p.suffix;
  }

  function scan() {
    var els = D.querySelectorAll(SEL);
    for (var i = 0; i < els.length; i++) {
      var el = els[i], txt = el.textContent, st = seen.get(el);
      if (!st) { seen.set(el, { target: txt }); continue; }     // أول مرة: مفيش أنيميشن
      if (txt === st.target || el.__anim) { continue; }
      var to = parse(txt), from = parse(st.target);
      seen.set(el, { target: txt });
      if (!to || !from) { continue; }                            // مش رقم: سيبها
      el.__anim = true;
      // البادج (نسبة التغيير) مش بيتحرك مع الرقم، فلو سبناه ظاهر بيبقى الرقم
      // في نص العد والبادج على قيمته النهائية: في فيديو ده يبان كأنه جليتش.
      // بنخفيه بشفافية (مش display) عشان مكانه مايتزحلقش، ونرجعه بعد ما العد يخلص.
      var card = el.closest ? el.closest('[data-testid="stMetric"]') : null;
      var dl = card ? card.querySelector('[data-testid="stMetricDelta"]') : null;
      if (dl) { dl.style.opacity = '0'; }
      var t0 = null, dur = 480;
      // بنمرّر كائن الصيغة جوه الـclosure: لو استخدمنا to من بره، آخر كارت في
      // اللوب بيفرض صيغته على كل الكروت (ده اللي طلّع "+306.80%" بدل "306.8 TWh").
      (function (node, a, b, target, p, badge) {
        function step(ts) {
          if (t0 === null) { t0 = ts; }
          var k = Math.min(1, (ts - t0) / dur), e = 1 - Math.pow(1 - k, 3);
          node.textContent = fmt(a + (b - a) * e, p);
          if (k < 1) { W.requestAnimationFrame(step); }
          else { node.textContent = target; node.__anim = false; if (badge) { badge.style.opacity = ''; } }
        }
        W.requestAnimationFrame(step);
      })(el, from.val, to.val, txt, to, dl);
    }
  }

  // رسم خطوط الرسم البياني: كل خط ظاهر بيترسم مرة واحدة لما يتعمل، بنفس لغة
  // حركة العدّاد (600ms، ease-out، من غير ارتداد). الخطوط المتقطعة بتتساب
  // زي ما هي (الـdash بتاعتها هي اللي بتفرّقها)، والتعليقات بتظهر في آخر
  // الرسم عشان ما تسبقش الخط. لو النظام طالب تقليل الحركة، المكوّن كله
  // بيرجع من أول سطر، فالصفحة بتظهر جاهزة زي ما هي.
  var drawnLines = new WeakSet();
  function drawIn() {
    var lines = D.querySelectorAll('[data-testid="stMain"] .js-line');
    for (var i = 0; i < lines.length; i++) {
      var p = lines[i];
      if (drawnLines.has(p) || p.__drawing) { continue; }
      if (p.getAttribute('stroke-dasharray')) { continue; }
      var r = p.getBoundingClientRect();
      if (!r.width) { continue; }
      var L = 0;
      try { L = p.getTotalLength(); } catch (e) { L = 0; }
      if (!L) { continue; }
      drawnLines.add(p);
      p.__drawing = true;
      p.style.strokeDasharray = L + ' ' + L;
      p.style.strokeDashoffset = String(L);
      (function (node, len) {
        var t0 = null, dur = 600;
        function step(ts) {
          if (t0 === null) { t0 = ts; }
          var k = Math.min(1, (ts - t0) / dur), e = 1 - Math.pow(1 - k, 3);
          node.style.strokeDashoffset = String(len * (1 - e));
          if (k < 1) { W.requestAnimationFrame(step); }
          else {
            node.style.strokeDasharray = '';
            node.style.strokeDashoffset = '';
            node.__drawing = false;
          }
        }
        W.requestAnimationFrame(step);
      })(p, L);
    }
    var anns = D.querySelectorAll('[data-testid="stMain"] .annotation');
    for (var j = 0; j < anns.length; j++) {
      var a = anns[j];
      if (a.__faded || !a.getBoundingClientRect().width) { continue; }
      a.__faded = true;
      a.style.opacity = '0';
      a.style.transition = 'opacity 200ms ease-out 380ms';
      (function (n) {
        W.requestAnimationFrame(function () { n.style.opacity = '1'; });
      })(a);
    }
  }

  var obs = new W.MutationObserver(function () { scan(); drawIn(); });
  try { obs.observe(D.body, { subtree: true, childList: true, characterData: true }); } catch (e) { return; }
  scan();
})();
</script></body></html>"""


def render_metric_counter():
    """تركيب عدّاد الكروت مرة واحدة (iframe بارتفاع صفر)."""
    components.html(_COUNTER_HTML, height=0, scrolling=False)


_UI_TEXT_HTML = r"""<!DOCTYPE html><html><head><meta charset="utf-8"></head><body>
<script>
(function () {
  // كلمتين Streamlit بيجيبهم إنجليزي جوه واجهة عربية: خيار «Select all» في قائمة
  // اختيار الدول، ورسالة الحد الأقصى لما تحاول تختار حادية عشر. بنستبدل النص
  // بس — نفس العنصر ونفس المكان ونفس الوظيفة، مفيش أي تغيير في السلوك.
  var W = window.parent, D = W.document;
  var RULES = [
    [/^\s*Select all\s*$/, function () { return 'تحديد الكل'; }],
    [/^\s*You can only select up to (\d+) options?\.?\s*Remove an option first\.?\s*$/,
     function (m) { return 'أقصى عدد ' + m[1] + ' اختيارات — امسح واحد الأول.'; }]
  ];
  var timer = null;
  function scan() {
    // «Select all» عنصر div جوه قائمة الاختيار، ورسالة الحد الأقصى جوه مربع
    // الاختيار نفسه، فبنفتش في الشجرتين دول بس (صغيرين) مش الصفحة كلها.
    var els = D.querySelectorAll('[data-baseweb="popover"] *, [data-testid="stMultiSelect"] *, [role="alert"], li[role="option"], [role="option"]');
    for (var i = 0; i < els.length; i++) {
      var el = els[i];
      if (el.childElementCount) { continue; }
      var t = el.textContent;
      if (!t || t.length > 90) { continue; }
      for (var j = 0; j < RULES.length; j++) {
        var m = RULES[j][0].exec(t);
        if (m) { el.textContent = RULES[j][1](m); break; }
      }
    }
  }
  function later() {
    if (timer) { return; }
    timer = W.setTimeout(function () { timer = null; scan(); }, 80);
  }
  try { new W.MutationObserver(later).observe(D.body, { subtree: true, childList: true, characterData: true }); }
  catch (e) { return; }
  scan();
})();
</script></body></html>"""


def render_ui_text():
    """تعريب الكلمتين اللي جايين من Streamlit نفسه (Select all + رسالة الحد الأقصى)."""
    components.html(_UI_TEXT_HTML, height=0, scrolling=False)


def render_slider_style():
    """تنسيق شرائح التمرير على ألوان التطبيق (سماوي + مقبض دايرة)."""
    components.html(
        '<!DOCTYPE html><html><head><meta charset="utf-8"></head><body>'
        f"<script>{_read('js', 'slider_style.js')}</script></body></html>",
        height=0, scrolling=False)


def render_sign_colors():
    """تركيب ألوان الإشارة (أخضر زيادة / أحمر نقص) على كروت st.metric مرة واحدة."""
    components.html(
        '<!DOCTYPE html><html><head><meta charset="utf-8"></head><body>'
        f"<script>{_read('js', 'sign_colors.js')}</script></body></html>",
        height=0, scrolling=False)
