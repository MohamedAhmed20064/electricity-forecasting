/* تنسيق كل شرائح التمرير (st.slider) على ألوان التطبيق.
   الافتراضي: خط أحمر ثابت ونقطة حمرا صغيرة. المطلوب: الجزء الممتد من
   الأول لحد القيمة الحالية بلون السماوي #00d4ff، مقبض دايرة بحلقة بيضا،
   والقيمة فوق المقبض وقت السحب (موجودة أصلًا من Streamlit، بنلوّنها بس).

   مهم: ده تنسيق فقط. مفيش تغيير في القيم ولا المدى ولا السلوك.
   تدرّج المسار بيتبني من Streamlit نفسه وبيحمل نسبة الامتلاء؛ بنستبدل
   اللونين (أحمر ← سماوي، رمادي ← أبيض شفاف) ونسيب النسب زي ما هي،
   فالامتلاء بيفضل مطابق للقيمة بالظبط.

   مفيش selectors على أسماء كلاسات emotion (بتتغير مع نسخة Streamlit):
   بنلاقي المسار والمقبض من شكلهم المحسوب، وبنحط الأنماط inline بـimportant
   عشان تغلب كلاس المكتبة، وبنعيد التطبيق مع كل إعادة رسم. */
(function () {
  var W = window.parent, D = W.document;
  if (W.__sliderStyleOn) { return; }
  W.__sliderStyleOn = true;

  var CYAN = '#00d4ff';
  var AMBER = '#f59e0b';
  var CYAN_RGB = 'rgb(0, 212, 255)';
  var AMBER_RGB = 'rgb(245, 158, 11)';
  var GREY_NEW = 'rgba(255, 255, 255, 0.30)';

  function set(el, prop, val) { el.style.setProperty(prop, val, 'important'); }

  /* المسار = العنصر اللي شايل تدرّج وعرضه بعرض الشريط.
     المقبض = مربع صغير مدوّر بلون مش شفاف. */
  function findTrackThumb(sl) {
    var all = sl.querySelectorAll('div'), i, c, cs, r, track = null, thumb = null;
    for (i = 0; i < all.length; i++) {
      c = all[i];
      cs = W.getComputedStyle(c);
      r = c.getBoundingClientRect();
      if (!track && r.width > 50 && r.height > 0 && r.height <= 14 &&
          cs.backgroundImage && cs.backgroundImage.indexOf('gradient') >= 0) {
        track = c;
      }
      if (!thumb && r.width >= 6 && r.width <= 24 && r.height >= 6 && r.height <= 24 &&
          parseFloat(cs.borderRadius) >= 6 &&
          cs.backgroundColor && cs.backgroundColor !== 'rgba(0, 0, 0, 0)') {
        thumb = c;
      }
      if (track && thumb) { break; }
    }
    return { track: track, thumb: thumb };
  }

  /* نسبة الامتلاء بتتقري من مكان المقبض نفسه (left) مش من نص التدرّج:
     لو قرينا التدرّج هنقرا قيمتنا القديمة اللي حطيناها بـimportant،
     فالامتلاء يجمّد عند أول قيمة. المقبض بيتحرك مع كل تغيير، فهو المصدر. */
  function fillPercent(track, thumb) {
    var left = thumb.style.left || '', pct, m;
    if (left.indexOf('%') >= 0) { return parseFloat(left); }
    m = left.match(/-?[\d.]+px/);
    if (m) {
      var tw = track.getBoundingClientRect().width || 1;
      return 100 * parseFloat(m[0]) / tw;
    }
    return null;
  }

  /* نطاق الإشارة: أول وآخر رقم في شريط التدريج تحت الشريط.
     لو النطاق فيه سالب (زي -20 .. 30) الشريط ده بيتلوّن بالاتجاه:
     كهرماني تحت الصفر، سماوي فوقه، والامتلاء بيطلع من نقطة الصفر. */
  function signedRange(sl) {
    var bar = sl.querySelector('[data-testid="stSliderTickBar"]');
    if (!bar) { return null; }
    var ps = bar.querySelectorAll('p');
    if (ps.length < 2) { return null; }
    var a = parseFloat((ps[0].textContent || '').replace(/[^\d.\-]/g, ''));
    var b = parseFloat((ps[ps.length - 1].textContent || '').replace(/[^\d.\-]/g, ''));
    if (!isFinite(a) || !isFinite(b) || b <= a || !(a < 0 && b > 0)) { return null; }
    return { min: a, max: b, zero: 100 * (0 - a) / (b - a) };
  }

  function paintOne(sl, p) {
    var pct, rng, val, col, colRGB, a, b, next, mirror, pv, pa, pb, ip, vn, mn, mx, pv0;
    if (!p.track) { return; }
    set(p.track, 'height', '6px');
    set(p.track, 'border-radius', '999px');
    set(p.track, 'box-shadow', 'inset 0 0 0 1px rgba(0,0,0,0.45)');
    pct = p.thumb ? fillPercent(p.track, p.thumb) : null;
    if (pct === null || !isFinite(pct)) { return; }
    pct = Math.max(0, Math.min(100, pct));

    /* محور القيمة: React Aria بيقلب مكان المقبض (left) لما لغة المتصفح RTL،
       ومن غير أي dir على الصفحة، فمفيش حاجة في الـDOM تتقرا. بنعرف الاتجاه من
       القيمة نفسها: بنقارن مكان المقبض بالنسبة المتوقعة من قيمة الـinput، ولو
       الأقرب هو المعكوس يبقى المحور مقلوب، وساعتها بنقيس من اليمين. */
    mirror = false;
    ip = sl.querySelector('input[type=range]');
    if (ip) {
      vn = parseFloat(ip.value); mn = parseFloat(ip.min); mx = parseFloat(ip.max);
      if (isFinite(vn) && isFinite(mn) && isFinite(mx) && mx > mn) {
        pv0 = 100 * (vn - mn) / (mx - mn);
        mirror = Math.abs(pct - (100 - pv0)) < Math.abs(pct - pv0);
      }
    }
    pv = mirror ? (100 - pct) : pct;      // نسبة القيمة على محور القيمة (0 = الأصغر)

    rng = signedRange(sl);
    if (rng) {
      val = rng.min + (pv / 100) * (rng.max - rng.min);
      col = val < 0 ? AMBER : CYAN;
      colRGB = val < 0 ? AMBER_RGB : CYAN_RGB;
      a = Math.min(pv, rng.zero);
      b = Math.max(pv, rng.zero);
      if (b - a < 0.001) {
        next = 'linear-gradient(to right, ' + GREY_NEW + ' 0%, ' + GREY_NEW + ' 100%)';
      } else {
        // التدرّج بيتكتب بإحداثيات الشمال، فبنرجّع الحدود لو المحور مقلوب
        pa = mirror ? (100 - b) : a;
        pb = mirror ? (100 - a) : b;
        next = 'linear-gradient(to right, ' + GREY_NEW + ' 0%, ' + GREY_NEW + ' ' + pa + '%, ' +
               colRGB + ' ' + pa + '%, ' + colRGB + ' ' + pb + '%, ' +
               GREY_NEW + ' ' + pb + '%, ' + GREY_NEW + ' 100%)';
      }
      set(p.track, 'background-image', next);
      if (p.thumb) {
        set(p.thumb, 'background-color', col);
        set(p.thumb, 'box-shadow', '0 0 0 1px rgba(0,0,0,0.35), 0 0 0 5px ' +
            (val < 0 ? 'rgba(245,158,11,0.22)' : 'rgba(0,212,255,0.22)') + ', 0 2px 6px rgba(0,0,0,0.45)');
      }
    } else {
      pa = mirror ? pct : 0;
      pb = mirror ? 100 : pct;
      next = 'linear-gradient(to right, ' + CYAN_RGB + ' ' + pa + '%, ' + CYAN_RGB + ' ' + pb + '%, ' +
             GREY_NEW + ' ' + pb + '%, ' + GREY_NEW + ' 100%)';
      set(p.track, 'background-image', next);
      if (p.thumb) {
        set(p.thumb, 'background-color', CYAN);
        set(p.thumb, 'box-shadow', '0 0 0 1px rgba(0,0,0,0.35), 0 0 0 5px rgba(0,212,255,0.22), 0 2px 6px rgba(0,0,0,0.45)');
      }
    }
    if (p.thumb) {
      set(p.thumb, 'width', '16px');
      set(p.thumb, 'height', '16px');
      set(p.thumb, 'box-sizing', 'content-box');
      set(p.thumb, 'border', '2px solid #ffffff');
      set(p.thumb, 'cursor', 'grab');
    }
  }

  function paint() {
    var sl = D.querySelectorAll('[data-testid="stSlider"]'), i, j, ps;
    for (i = 0; i < sl.length; i++) {
      paintOne(sl[i], findTrackThumb(sl[i]));
      ps = sl[i].querySelectorAll('[data-testid="stSliderThumbValue"] p, [data-testid="stSliderTickBar"] p');
      for (j = 0; j < ps.length; j++) {
        if (ps[j].closest('[data-testid="stSliderThumbValue"]')) {
          set(ps[j], 'color', '#ffffff');
          set(ps[j], 'font-weight', '800');
          set(ps[j], 'text-shadow', '0 1px 3px rgba(0,0,0,0.65)');
        } else {
          set(ps[j], 'color', 'rgba(255,255,255,0.72)');
        }
      }
    }
  }

  // أي خطأ جوه paint مينفعش يوقف الجدولة، وإلا التنسيق يفضل ناقص من غير ما نعرف
  function safePaint() {
    try { paint(); } catch (e) { if (W.console && W.console.warn) { W.console.warn('slider_style:', e && e.message); } }
  }
  var t = null;
  function later() { if (t) { return; } t = W.setTimeout(function () { t = null; safePaint(); }, 50); }
  try { new W.MutationObserver(later).observe(D.body, { subtree: true, childList: true, attributes: true, attributeFilter: ['style'] }); }
  catch (e) { /* بدون مراقب: الـinterval تحت لوحده كفاية */ }
  W.addEventListener('resize', later);
  safePaint();
  W.setTimeout(safePaint, 300);
  W.setTimeout(safePaint, 1200);
  // شبكة أمان: Streamlit بيعيد رسم الشرائح، والـinline styles بتتمسح مع كل rerun
  W.setInterval(safePaint, 800);
})();
