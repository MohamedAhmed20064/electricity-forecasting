/* ألوان الإشارة في كروت st.metric: زيادة = أخضر، نقص = أحمر.
   اللون مش شايل الإشارة لوحده: سهم Streamlit (↑ / ↓) بيفضل زي ما هو،
   وعلامة +/- في النص نفسه زي ما هي.

   الخلفية تدرّج أفقي: #020024 عند 0% ← #090979 عند 35% ← #00D4FF عند 100%.
   درجة واحدة مش بتشتغل على الطرفين (الأخضر الفاتح بيغيب على السماوي،
   والغامق بيغيب على الكحلي)، فبنحسب لون الخلفية تحت العنصر نفسه بالمكان
   اللي هو واقف فيه، وبنختار من درجتين الدرجة اللي تباينها أعلى (WCAG). */
(function () {
  var W = window.parent, D = W.document;

  // نفس محطات تدرّج .stApp في app.py
  var STOPS = [[0.00, 2, 0, 36], [0.35, 9, 9, 121], [1.00, 0, 212, 255]];
  var GREEN = { bright: '#4ade80', deep: '#084a25' };
  var RED = { bright: '#ff8a8a', deep: '#7a1010' };
  var SEL_DELTA = '[data-testid="stMetricDelta"]';
  var SEL_VALUE = '[data-testid="stMetricValue"] p';

  function lin(c) {
    c = c / 255;
    return c <= 0.03928 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4);
  }
  function lum(r, g, b) { return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b); }
  function ratio(l1, l2) {
    var a = Math.max(l1, l2), b = Math.min(l1, l2);
    return (a + 0.05) / (b + 0.05);
  }
  function hexRGB(h) {
    return [parseInt(h.slice(1, 3), 16), parseInt(h.slice(3, 5), 16), parseInt(h.slice(5, 7), 16)];
  }
  // لون التدرّج عند نسبة أفقية معيّنة (0..1)
  function gradAt(t) {
    t = Math.max(0, Math.min(1, t));
    for (var i = 1; i < STOPS.length; i++) {
      if (t <= STOPS[i][0]) {
        var a = STOPS[i - 1], b = STOPS[i];
        var k = (t - a[0]) / (b[0] - a[0] || 1);
        return [a[1] + (b[1] - a[1]) * k, a[2] + (b[2] - a[2]) * k, a[3] + (b[3] - a[3]) * k];
      }
    }
    return STOPS[STOPS.length - 1].slice(1);
  }
  // خلفية العنصر: بنقيس مكانه جوه .stApp (التدرّج ممتد على عرضها كله)
  function backdrop(el) {
    var app = D.querySelector('.stApp') || D.body;
    var r = el.getBoundingClientRect(), ar = app.getBoundingClientRect();
    if (!ar.width) { return [2, 0, 36]; }
    var t = ((r.left + r.right) / 2 - ar.left) / ar.width;
    return gradAt(t);
  }
  // الإشارة: سهم، أو + / - قبل رقم. بنشيل علامات الاتجاه المخفية الأول.
  function signOf(txt) {
    var s = (txt || '').replace(/[\u200e\u200f\u2066-\u2069\u202a-\u202e]/g, '').trim();
    if (/[\u2193\u25bc]/.test(s)) { return -1; }
    if (/[\u2191\u25b2]/.test(s)) { return 1; }
    var m = /^([+-])\s*\d/.exec(s);
    if (m) { return m[1] === '-' ? -1 : 1; }
    var m2 = /([+-])\s*\d/.exec(s);
    if (m2) { return m2[1] === '-' ? -1 : 1; }
    return 0;
  }
  function pick(sign, bg) {
    var pal = sign > 0 ? GREEN : RED;
    var bl = lum(bg[0], bg[1], bg[2]);
    var rb = hexRGB(pal.bright), rd = hexRGB(pal.deep);
    var cb = ratio(lum(rb[0], rb[1], rb[2]), bl);
    var cd = ratio(lum(rd[0], rd[1], rd[2]), bl);
    // لو أفضل تباين متاح أقل من 3:1 (ده بيحصل في وسط التدرج الأزرق)، الدرجة
    // الغامقة بتتقرأ كأنها سودا مش حمرا — الفاتحة بتفضل تتقرأ لون.
    if (Math.max(cb, cd) < 3) { return pal.bright; }
    return cb >= cd ? pal.bright : pal.deep;
  }
  function paint(el) {
    var sg = signOf(el.textContent);
    if (!sg) {
      if (el.dataset.sgcol) {
        var all = [el].concat([].slice.call(el.querySelectorAll('*')));
        for (var j = 0; j < all.length; j++) {
          all[j].style.removeProperty('color');
          all[j].style.removeProperty('-webkit-text-fill-color');
        }
        delete el.dataset.sgcol;
      }
      return;
    }
    var col = pick(sg, backdrop(el));
    if (el.dataset.sgcol !== col) {
      // مهم: القواعد العامة في app.py بتحط -webkit-text-fill-color: #f8fafc
      // على كروت المؤشرات بـ!important، ودي اللي بترسم الحبر فعلياً — لون
      // color لوحده بيبان في getComputedStyle ومش بيتغير على الشاشة.
      // البادج مش عنصر واحد: جواه <p> للنص و<svg> للسهم، وكل واحد منهم عليه
      // قاعدة بـ!important من app.py، فالوراثة من الأب مش بتوصل للحبر.
      // بنلوّن العنصر وكل اللي جواه بـcolor بس: الـsvg معرّف fill="currentColor"
      // فبياخد اللون لوحده. ممنوع fill على الـpath — ده بيحوّل السهم لمربع مليان.
      var nodes = [el].concat([].slice.call(el.querySelectorAll('*')));
      for (var i = 0; i < nodes.length; i++) {
        var n = nodes[i];
        n.style.setProperty('color', col, 'important');
        n.style.setProperty('-webkit-text-fill-color', col, 'important');
      }
      el.dataset.sgcol = col;
    }
  }
  function scan() {
    var i, els = D.querySelectorAll(SEL_DELTA);
    for (i = 0; i < els.length; i++) { paint(els[i]); }
    els = D.querySelectorAll(SEL_VALUE);
    for (i = 0; i < els.length; i++) { paint(els[i]); }
  }

  var t = null;
  function later() { if (t) { return; } t = W.setTimeout(function () { t = null; scan(); }, 60); }
  var obs = new W.MutationObserver(later);
  try { obs.observe(D.body, { subtree: true, childList: true, characterData: true }); } catch (e) { return; }
  W.addEventListener('resize', later);
  scan();
})();
