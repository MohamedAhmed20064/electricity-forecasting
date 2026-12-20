/* الخريطة العالمية: choropleth تفاعلي (زوم/سحب/لمس) + لوحة تفاصيل الدولة
   + مقارنة لحد 4 مختارين (دولة أو قارة أو إقليم) على رسم واحد */
(function () {
  var BASE = '/app/static';
  // البيانات بتيجي من Streamlit في رسالة render (مكوّن ثنائي الاتجاه)، مش من
  // متغيّر عالمي محقون في الصفحة. boot() هي اللي بتملأ المتغيّرات دي.
  var D = null, T = 0, LAST = 0, FCEND = 0;
  var SLOT_MAX = 4;
  var SLOT_COLORS = ['#00d4ff', '#ffd166', '#57c785', '#ef476f'];
  // قارة كل دولة بكود ISO — الضغطة المطوّلة على دولة بتضيف قارتها للمقارنة.
  // التصنيف على أساس UN M49: أمريكا الشمالية = شمال أمريكا + وسط أمريكا + الكاريبي.
  var CONTINENT = {
    /* Africa */ AGO: 'Africa', BDI: 'Africa', BEN: 'Africa', BFA: 'Africa', BWA: 'Africa', CAF: 'Africa', CIV: 'Africa', CMR: 'Africa', COD: 'Africa', COG: 'Africa', COM: 'Africa', CPV: 'Africa', DJI: 'Africa', DZA: 'Africa', EGY: 'Africa', ERI: 'Africa', ESH: 'Africa', ETH: 'Africa', GAB: 'Africa', GHA: 'Africa', GIN: 'Africa', GMB: 'Africa', GNB: 'Africa', GNQ: 'Africa', KEN: 'Africa', LBR: 'Africa', LBY: 'Africa', LSO: 'Africa', MAR: 'Africa', MDG: 'Africa', MLI: 'Africa', MOZ: 'Africa', MRT: 'Africa', MUS: 'Africa', MWI: 'Africa', NAM: 'Africa', NER: 'Africa', NGA: 'Africa', REU: 'Africa', RWA: 'Africa', SDN: 'Africa', SEN: 'Africa', SHN: 'Africa', SLE: 'Africa', SOM: 'Africa', SSD: 'Africa', STP: 'Africa', SWZ: 'Africa', SYC: 'Africa', TCD: 'Africa', TGO: 'Africa', TUN: 'Africa', TZA: 'Africa', UGA: 'Africa', ZAF: 'Africa', ZMB: 'Africa', ZWE: 'Africa',
    /* Asia */ TWN: 'Asia', AFG: 'Asia', ARE: 'Asia', ARM: 'Asia', AZE: 'Asia', BGD: 'Asia', BHR: 'Asia', BRN: 'Asia', BTN: 'Asia', CHN: 'Asia', CYP: 'Asia', GEO: 'Asia', HKG: 'Asia', IDN: 'Asia', IND: 'Asia', IRN: 'Asia', IRQ: 'Asia', ISR: 'Asia', JOR: 'Asia', JPN: 'Asia', KAZ: 'Asia', KGZ: 'Asia', KHM: 'Asia', KOR: 'Asia', KWT: 'Asia', LAO: 'Asia', LBN: 'Asia', LKA: 'Asia', MAC: 'Asia', MDV: 'Asia', MMR: 'Asia', MNG: 'Asia', MYS: 'Asia', NPL: 'Asia', OMN: 'Asia', PAK: 'Asia', PHL: 'Asia', PRK: 'Asia', PSE: 'Asia', QAT: 'Asia', SAU: 'Asia', SGP: 'Asia', SYR: 'Asia', THA: 'Asia', TJK: 'Asia', TKM: 'Asia', TLS: 'Asia', TUR: 'Asia', UZB: 'Asia', VNM: 'Asia', YEM: 'Asia',
    /* Europe */ ALB: 'Europe', AUT: 'Europe', BEL: 'Europe', BGR: 'Europe', BIH: 'Europe', BLR: 'Europe', CHE: 'Europe', CZE: 'Europe', DEU: 'Europe', DNK: 'Europe', ESP: 'Europe', EST: 'Europe', FIN: 'Europe', FRA: 'Europe', FRO: 'Europe', GBR: 'Europe', GIB: 'Europe', GRC: 'Europe', HRV: 'Europe', HUN: 'Europe', IRL: 'Europe', ISL: 'Europe', ITA: 'Europe', LTU: 'Europe', LUX: 'Europe', LVA: 'Europe', MDA: 'Europe', MKD: 'Europe', MLT: 'Europe', MNE: 'Europe', NLD: 'Europe', NOR: 'Europe', POL: 'Europe', PRT: 'Europe', ROU: 'Europe', RUS: 'Europe', SRB: 'Europe', SVK: 'Europe', SVN: 'Europe', SWE: 'Europe', UKR: 'Europe',
    /* North America */ ABW: 'North America', ARG: 'South America', ATG: 'North America', BHS: 'North America', BLZ: 'North America', BMU: 'North America', BOL: 'South America', BRA: 'South America', BRB: 'North America', CAN: 'North America', CHL: 'South America', COL: 'South America', CRI: 'North America', CUB: 'North America', CYM: 'North America', DMA: 'North America', DOM: 'North America', ECU: 'South America', FLK: 'South America', GLP: 'North America', GRD: 'North America', GRL: 'North America', GTM: 'North America', GUF: 'South America', GUY: 'South America', HND: 'North America', HTI: 'North America', JAM: 'North America', KNA: 'North America', LCA: 'North America', MEX: 'North America', MSR: 'North America', MTQ: 'North America', NIC: 'North America', PAN: 'North America', PER: 'South America', PRI: 'North America', PRY: 'South America', SLV: 'North America', SPM: 'North America', SUR: 'South America', TCA: 'North America', TTO: 'North America', URY: 'South America', USA: 'North America', VCT: 'North America', VEN: 'South America', VGB: 'North America', VIR: 'North America',
    /* South America */ 
    /* Oceania */ ASM: 'Oceania', AUS: 'Oceania', COK: 'Oceania', FJI: 'Oceania', GUM: 'Oceania', KIR: 'Oceania', NCL: 'Oceania', NIU: 'Oceania', NRU: 'Oceania', NZL: 'Oceania', PNG: 'Oceania', PYF: 'Oceania', SLB: 'Oceania', TON: 'Oceania', VUT: 'Oceania', WSM: 'Oceania',
  };
  var slots = [];   // [{key, label, kind, data}]

  var byMap = {}, byName = {};
  function indexCountries() {
    byMap = {};
    byName = {};
    D.countries.forEach(function (c) { if (c.map) { byMap[c.map] = c; } });
    D.countries.forEach(function (c) { byName[c.name] = c; });
  }

  var root = document.getElementById('app');
  root.innerHTML = [
    '<div class="hdr">',
    '  <div><h2>خريطة استهلاك الكهرباء في العالم</h2>',
    '  <p class="sub">المس أي دولة: تطلع لك بالاسم، والاستهلاك الحالي، والتوقع، والتغير — وكل ضغطة بتضيفها للمقارنة (٤ بالكتير). ضغطة مطوّلة على الدولة بتضيف قارتها.</p></div>',
    '  <div class="btns">',
    '    <button id="v-2d" class="on" title="خريطة مسطّحة">2D</button>',
    '    <button id="v-3d" title="خريطة مجسّمة — لفّها بصباعك">3D</button>',
    '    <button id="v-globe" title="كرة أرضية — لفّها بصباعك">Globe</button>',
    '    <button id="m-now" class="on">الاستهلاك الحالي</button>',
    '    <button id="m-fc">التوقع</button>',
    '    <button id="z-in" class="ic" title="تكبير">+</button>',
    '    <button id="z-out" class="ic" title="تصغير">−</button>',
    '    <button id="z-reset" class="ic" title="إرجاع">⟲</button>',
    '  </div>',
    '</div>',
    '<div class="tl">',
    '  <button id="tl-play" class="ic" title="شغّل السنين">▶</button>',
    '  <div class="tlyear"><b id="tl-y">2025</b><span id="tl-kind" class="chip">فعلي</span></div>',
    '  <input type="range" id="tl-range" min="1996" max="2035" value="2025" step="1" aria-label="السنة">',
    '  <span class="sub tlhint">السنين اللي بعد 2025 توقع — بتتعلم بالبرتقالي</span>',
    '</div>',
    '<div class="stage">',
    '  <div class="mapcol">',
    '    <div id="map"></div>',
    '    <div id="map3d"></div>',
    '    <div id="globe"></div>',
    '    <div class="mapnote" id="mapnote"></div>',
    '    <div class="regionbar" id="regionbar"><span class="sub">أضف قارة للمقارنة:</span>',
    '      <div class="btns" id="rbtns"></div></div>',
    '    <div class="picker" id="picker"><span class="sub" id="offlab"></span>',
    '      <select id="offsel" aria-label="دول مش مرسومة على الخريطة أو صغيرة على الضغط"><option value="">— اختار دولة —</option></select></div>',
    '  </div>',
    '  <aside id="panel">',
    '    <div id="pname"><span class="hint">المس دولة على الخريطة لعرض تفاصيلها</span></div>',
    '    <div class="kpis">',
    '      <div class="kpi"><span id="kl-now">الاستهلاك الآن</span><b id="k-now">—</b></div>',
    '      <div class="kpi"><span id="kl-fc">التوقع</span><b id="k-fc">—</b></div>',
    '      <div class="kpi"><span>التغير</span><b id="k-ch">—</b></div>',
    '    </div>',
    '    <div id="pchart"></div>',
    '    <div id="ptable">',
    '      <div class="ptcap"><b>بيانات الدولة سنة بسنة</b><span class="sub" id="ptmeta"></span></div>',
    '      <div class="ptwrap" id="ptwrap"><table class="ptab">',
    '        <thead><tr><th>السنة</th><th>القيمة (TWh)</th><th>النوع</th></tr></thead>',
    '        <tbody id="ptbody"></tbody>',
    '      </table></div>',
    '    </div>',
    '    <div id="pnote"></div>',
    '  </aside>',
    '</div>',
    '<div class="cmp">',
    '  <div class="cmphead"><b>مقارنة المختارين (حتى ٤)</b>',
    '    <span class="sub" id="cmpmsg"></span></div>',
    '  <div class="btns" id="slots"></div>',
    '  <div id="cchart"></div>',
    '</div>'
  ].join('');

  // فئات لون الخريطة: الحدود والألوان والليبلز في مكان واحد. اللون اللي
  // بيتحسب للدولة المختارة بيجي من نفس الجداول دي، فمفيش نسختين من الأرقام.
  // (ECharts بيرتّب الفئات من الأصغر للأكبر ويدّيها ألوان inRange بالترتيب ده،
  //  والليبلز بتتعرض من الأكبر للأصغر عشان القراءة.)
  var BAND_EDGES = [10, 50, 150, 500, 1500];
  var BAND_COLORS = ['#123a6b', '#16679c', '#1f9fc4', '#39d0c4', '#ffd166', '#ef476f'];
  var BAND_LABELS = ['أقل من 10', '10 – 50', '50 – 150', '150 – 500', '500 – 1500', 'أكثر من 1500'];

  function bandColor(v) {
    if (v === null || v === undefined || isNaN(v)) { return null; }
    var i = 0;
    while (i < BAND_EDGES.length && v >= BAND_EDGES[i]) { i++; }
    return BAND_COLORS[i];
  }

  function bandPieces() {
    var out = [];
    for (var i = BAND_LABELS.length - 1; i >= 0; i--) {
      var p = { label: BAND_LABELS[i] };
      if (i > 0) { p.gte = BAND_EDGES[i - 1]; }
      if (i < BAND_EDGES.length) { p.lt = BAND_EDGES[i]; }
      out.push(p);
    }
    return out;
  }

  var mapEl = document.getElementById('map');
  var chart = echarts.init(mapEl, null, { renderer: 'canvas' });
  var pchart = echarts.init(document.getElementById('pchart'), null, { renderer: 'canvas' });
  var cchart = echarts.init(document.getElementById('cchart'), null, { renderer: 'canvas' });
  var mode = 'now';
  var zoomLevel = 1;
  var mapReady = false;

  // ---------------------- العرض المجسّم (3D) ----------------------
  // مكتبة echarts-gl (~640 كيلو) مش بتتحمّل مع الصفحة: بتتجاب من الملف المحلي
  // أول ما حد يدوس 3D بس، فاللي مش بيستخدم 3D مش بيدفع وزنها ولا بيستنى تحميلها.
  // ولو الملف مش متاح (وضع الـinline من غير static serving) بنقولها بصراحة
  // والخريطة المسطّحة بتفضل شغالة زي ما هي.
  var map3dEl = document.getElementById('map3d');
  var chart3d = null;
  var view3d = false;
  var glState = 'idle';        // idle | loading | ready | failed
  var glPromise = null;
  var GL_DIST = 80;            // مسافة الكاميرا الافتراضية
  var glDist = GL_DIST;

  // ---------------------- الكرة الأرضية (globe) ----------------------
  // وضع تالت مستقل عن 2D و 3D. نفس البيانات ونفس اللوحة ونفس فئات الألوان،
  // بس على كرة بتتلف. جلد الكرة صورة محلية اتولّدت من world.json نفسه
  // (app/make_globe_texture.py) — مفيش صورة من الإنترنت، ومفيش ألوان استهلاك
  // متحرقة في الجلد: ألوان الدول بتيجي من العلامات اللي فوق الكرة.
  var globeEl = document.getElementById('globe');
  var chartGlobe = null;
  var viewGlobe = false;
  var texState = 'idle';       // idle | loading | ready | failed
  var texPromise = null;
  var globeTex = '';
  var GL_DIST_G = 155;         // مسافة الكاميرا الافتراضية للكرة
  var globeDist = GL_DIST_G;
  var GL_HINT = 'الكرة: لفّها بصباعك. كل نقطة دولة — دوس عليها تفتح لوحتها بنفس الأرقام.';
  var globeFc = false;         // هل الكرة معروضة على سنة توقع؟ (لون الهالة)

  function note3d(text, warn) {
    var el = document.getElementById('mapnote');
    if (!el) { return; }
    el.textContent = text || '';
    el.style.display = text ? '' : 'none';
    el.className = 'mapnote' + (warn ? ' warn' : '');
  }

  function loadGL() {
    // لو echarts-gl محقونة في الصفحة (وضع الـiframe) مفيش داعي نحمّلها تاني.
    // المكتبة بتسجّل نفسها في window['echarts-gl']، مش في echarts.gl.
    if (window['echarts-gl'] || (window.echarts && window.echarts.gl)) { glState = 'ready'; return Promise.resolve(true); }
    if (glState === 'ready') { return Promise.resolve(true); }
    if (glState === 'loading') { return glPromise; }
    if (glState === 'failed') { return Promise.resolve(false); }
    glState = 'loading';
    glPromise = new Promise(function (resolve) {
      var s = document.createElement('script');
      s.src = BASE + '/vendor/echarts-gl.min.js';
      s.onload = function () {
        var ok = !!(window['echarts-gl'] || (window.echarts && echarts.gl));
        glState = ok ? 'ready' : 'failed';
        resolve(ok);
      };
      s.onerror = function () { glState = 'failed'; resolve(false); };
      document.head.appendChild(s);
    });
    return glPromise;
  }

  function fmt(v) {
    if (v === null || v === undefined || isNaN(v)) { return '—'; }
    return v.toLocaleString('en-US', { maximumFractionDigits: 1 });
  }
  function lastVal(c) { return c.hist.length ? c.hist[c.hist.length - 1][1] : null; }
  // قيمة التوقع للسنة المعروضة T — المسار نفسه بيمتد لآخر سنة توقع،
  // فمينفعش ناخد آخر عنصر ونسميه T.
  function fcVal(c) {
    for (var i = 0; i < c.fc.length; i++) { if (c.fc[i][0] === T) { return c.fc[i][1]; } }
    return c.fc.length ? c.fc[c.fc.length - 1][1] : null;
  }
  // اللبيل اللي بيتكتب على الدولة المختارة: كود ISO (٣ حروف) عشان مايزحمش
  // الخريطة ولا يتداخل مع اللي جنبه. الاسم الكامل في اللوحة وفي خانة المقارنة.
  function shortLabel(c) {
    var iso = String(c.iso || '').toUpperCase().slice(0, 3);
    if (iso.length === 3) { return iso; }
    var n = c.name || '';
    return n.length <= 6 ? n : n.slice(0, 6);
  }

  function pct(c) {
    var a = lastVal(c), b = fcVal(c);
    if (!a || !b) { return null; }
    return 100 * (b / a - 1);
  }

  // ---------------------------- المقارنة ----------------------------
  function slotIndex(key) {
    for (var i = 0; i < slots.length; i++) { if (slots[i].key === key) { return i; } }
    return -1;
  }

  function setMsg(text, warn) {
    var m = document.getElementById('cmpmsg');
    if (!m) { return; }
    m.textContent = text || (slots.length
      ? slots.length + ' من ' + SLOT_MAX + ' مختارين — دوس على أي واحد فوق تشيله'
      : 'اضغط دولة على الخريطة، أو زرار قارة تحت الخريطة');
    m.className = 'sub' + (warn ? ' warn' : '');
  }

  function toggleSlot(entry) {
    var i = slotIndex(entry.key);
    if (i >= 0) {
      slots.splice(i, 1);
      setMsg('', false);
    } else if (slots.length >= SLOT_MAX) {
      setMsg('فيه ' + SLOT_MAX + ' مختارين بالفعل — شيل واحد من فوق الأول عشان تضيف ' + entry.label, true);
      renderSlots();
      return false;
    } else {
      slots.push(entry);
      setMsg('', false);
    }
    renderSlots();
    drawCompare();
    syncMapSel();
    pushUp();
    return true;
  }

  function renderSlots() {
    var box = document.getElementById('slots');
    box.innerHTML = '';
    slots.forEach(function (s) {
      var b = document.createElement('button');
      b.type = 'button';
      b.className = 'on';
      b.title = 'شيل ' + s.label + ' من المقارنة';
      b.textContent = s.label + ' ✕';
      b.addEventListener('click', function () { toggleSlot(s); });
      box.appendChild(b);
    });
    // أزرار القارات بتفضل مضيئة لو القارة داخلة في المقارنة
    var rb = document.getElementById('rbtns');
    if (rb) {
      Array.prototype.forEach.call(rb.children, function (btn) {
        btn.className = 'cont' + (slotIndex('r:' + btn.getAttribute('data-name')) >= 0 ? ' on' : '');
      });
    }
  }

  function entryData(s) { return s.data; }

  // ------------------ الضغطة المطوّلة = قارة الدولة ------------------
  // دوسة عادية: تضيف/تشيل الدولة. ضغطة مطوّلة (٦٠٠ مللي من غير حركة):
  // تضيف قارة الدولة بدل الدولة نفسها. الإطار الأبيض بيفضل على الدولة
  // نفسها لأنها هي اللي اتداس عليها، والقارة بتظهر في خانات المقارنة.
  function continentOf(c) {
    if (!c) { return null; }
    if (c.name === 'Kosovo') { return 'Europe'; }
    var iso = String(c.iso || '').toUpperCase().slice(0, 3);
    return CONTINENT[iso] || null;
  }

  function addContinent(c) {
    var reg = continentOf(c);
    if (!reg) {
      setMsg('مش عارف قارة ' + c.name + ' — استخدم زراير القارات تحت الخريطة', true);
      return;
    }
    var data = null;
    (D.regions || []).forEach(function (r) { if (r.name === reg) { data = r; } });
    if (!data) {
      setMsg('قارة ' + reg + ' مش متاحة في المقارنة — استخدم زراير القارات تحت الخريطة', true);
      return;
    }
    if (slotIndex('r:' + reg) >= 0) {
      setMsg('قارة ' + reg + ' أصلاً في المقارنة', false);
      return;
    }
    if (slots.length >= SLOT_MAX) {
      setMsg('فيه ' + SLOT_MAX + ' مختارين بالفعل — شيل واحد من فوق الأول عشان تضيف ' + reg, true);
      return;
    }
    toggleSlot({ key: 'r:' + reg, label: reg, kind: 'region', data: data });
    setMsg('ضغطة مطوّلة على ' + c.name + ': ضفت قارة ' + reg + ' للمقارنة', false);
  }

  function drawCompare() {
    if (!slots.length) {
      cchart.clear();
      cchart.setOption({
        title: {
          text: 'اختار من الخريطة أو من أزرار القارات فوق',
          left: 'center', top: 'middle',
          textStyle: { color: '#9fc4e0', fontSize: 13, fontWeight: 700, fontFamily: 'Cairo, Tahoma, sans-serif' }
        }
      });
      return;
    }
    var seenYears = {};
    slots.forEach(function (s) {
      var d = entryData(s);
      d.hist.forEach(function (p) { seenYears[p[0]] = 1; });
      d.fc.forEach(function (p) { seenYears[p[0]] = 1; });
    });
    var xs = Object.keys(seenYears).map(Number).sort(function (a, b) { return a - b; });
    var pos = {};
    xs.forEach(function (y, i) { pos[y] = i; });

    var series = [];
    slots.forEach(function (s, i) {
      var d = entryData(s);
      var col = SLOT_COLORS[i % SLOT_COLORS.length];
      var hist = xs.map(function () { return null; });
      var fc = xs.map(function () { return null; });
      d.hist.forEach(function (p) { if (pos[p[0]] !== undefined) { hist[pos[p[0]]] = p[1]; } });
      d.fc.forEach(function (p) { if (pos[p[0]] !== undefined) { fc[pos[p[0]]] = p[1]; } });
      if (d.hist.length) {
        var ly = d.hist[d.hist.length - 1][0];
        if (pos[ly] !== undefined) { fc[pos[ly]] = d.hist[d.hist.length - 1][1]; }
      }
      series.push({
        name: s.label, type: 'line', data: hist, smooth: true, symbol: 'none',
        lineStyle: { width: 2.4, color: col }, itemStyle: { color: col }
      });
      series.push({
        name: s.label, type: 'line', data: fc, smooth: true, symbol: 'none',
        lineStyle: { width: 2.4, color: col, type: 'dashed' }, itemStyle: { color: col }
      });
    });

    cchart.setOption({
      backgroundColor: 'transparent',
      grid: { left: 54, right: 16, top: 34, bottom: 30 },
      legend: {
        top: 0, left: 'center', icon: 'roundRect', itemWidth: 14, itemHeight: 8, itemGap: 14,
        textStyle: { color: '#dff3ff', fontSize: 11.5, fontWeight: 'bold', fontFamily: 'Cairo, Tahoma, sans-serif' }
      },
      tooltip: {
        trigger: 'axis',
        backgroundColor: 'rgba(3,12,32,0.94)',
        borderColor: '#00d4ff',
        textStyle: { color: '#fff', fontFamily: 'Cairo, Tahoma, sans-serif', fontSize: 12 },
        valueFormatter: function (v) { return (v === null || v === undefined) ? '—' : fmt(v) + ' TWh'; }
      },
      xAxis: {
        type: 'category',
        data: xs,
        boundaryGap: false,
        axisLabel: { color: '#cfe9ff', fontSize: 10, interval: Math.max(1, Math.floor(xs.length / 8)) },
        axisLine: { lineStyle: { color: 'rgba(0,212,255,0.35)' } },
        splitLine: { show: false }
      },
      yAxis: {
        type: 'value',
        axisLabel: { color: '#cfe9ff', fontSize: 10 },
        splitLine: { lineStyle: { color: 'rgba(255,255,255,0.08)' } }
      },
      series: series
    }, true);
  }

  // ---------------------------- الخريطة ----------------------------
  function mapData() {
    var out = [];
    D.countries.forEach(function (c) {
      if (!c.map) { return; }
      var v = currentValue(c);
      if (v === null) { return; }
      var on = slotIndex('c:' + c.name) >= 0;
      var egy = c.name === EGYPT_NAME;
      var pk = pulseKeys[c.map];
      // المختار بيتعلّم بإطار أبيض عريض واسمه مكتوب عليه، ولونه (اللي بيحمل
      // قيمة الاستهلاك) بيفضل زي ما هو: مش بنحدد areaColor هنا خالص، فالدولة
      // بتاخد نفس لون فئتها من الـ visualMap.
      // ومش بنستخدم selected بتاعة ECharts، لأن حالتها الافتراضية بترسم طبقة
      // ذهبية فوق لون الدولة فبتغطي على قيمة الاستهلاك.
      //
      // ترتيب الأولوية للإطار: الاختيار (أبيض) ← مصر (سماوي دايم) ← نبض اتجاه
      // التوقع (أخضر/أحمر) ← الإطار العادي.
      var st;
      if (on) {
        st = { borderColor: '#ffffff', borderWidth: 2.6 };
      } else if (egy) {
        st = { borderColor: '#00d4ff', borderWidth: 2.2 };
      } else if (pk) {
        // الحلقة بتفضل موجودة وبتتنفس في السطوع، مش بتظهر وتختفي — حلقة بتقلب
        // على وميض بتتقري غلط.
        st = {
          borderColor: pk === 'up'
            ? (pulsePhase ? '#57c785' : 'rgba(87,199,133,0.38)')
            : (pulsePhase ? '#ef476f' : 'rgba(239,71,111,0.38)'),
          borderWidth: pulsePhase ? 2.6 : 1.5
        };
      } else {
        st = { borderColor: 'rgba(6,20,44,0.9)', borderWidth: 0.6 };
      }
      var item = {
        name: c.map,
        value: v,
        itemStyle: st,
        label: on
          ? {
            show: true, formatter: shortLabel(c), color: '#ffffff', fontWeight: 'bold',
            fontSize: window.innerWidth < 760 ? 10 : 11,
            textBorderColor: 'rgba(3,12,32,0.95)', textBorderWidth: 3
          }
          : { show: false }
      };
      out.push(item);
    });
    return out;
  }

  // حالة الاختيار على الخريطة بتتظبط من قائمة المقارنة نفسها (mapData)، مش من
  // حالة select بتاعة ECharts، عشان الضغطة الخامسة (لما الأربعة مليانين)
  // متسيبش الدولة محددة على الخريطة
  function syncMapSel() {
    if (!mapReady) { return; }
    var data = mapData();
    hideCollidingLabels(data);
    chart.setOption({ series: [{ id: 'world', data: data }] });
    if (view3d && chart3d) { chart3d.setOption({ series: [{ data: map3dItems() }] }); }
    if (viewGlobe && chartGlobe) { chartGlobe.setOption({ series: [{ data: globeItems() }] }); }
  }

  // ---------------------- الخريطة المجسّمة ----------------------
  // نفس الأرقام ونفس فئات الألوان بالظبط: القيمة بتتحوّل لون من نفس الـvisualMap
  // اللي فوق، فالدولة بتحافظ على لون استهلاكها زي العرض المسطّح.
  function map3dItems() {
    var out = [];
    D.countries.forEach(function (c) {
      if (!c.map) { return; }
      var v = currentValue(c);
      if (v === null) { return; }
      var item = { name: c.map, value: v };
      // في 3D المختار بيتعلّم بالكود اللي بيتكتب عليه. الإطار الأبيض بتاع 2D
      // مش بيترسم على الجسم المجسّم في map3D، ورفع الدولة (height) بيسيب
      // شراشر على دول تانية — عيب في echarts-gl، مش في بياناتنا.
      // ومصر بتاخد نفس المعاملة بلون سماوي دايم، عشان تتلاقى في كل وضع.
      if (slotIndex('c:' + c.name) >= 0) {
        item.label = { show: true };
      } else if (c.name === EGYPT_NAME) {
        item.label = { show: true, color: '#00d4ff' };
      }
      out.push(item);
    });
    return out;
  }

  function option3d() {
    return {
      backgroundColor: 'transparent',
      tooltip: {
        trigger: 'item',
        backgroundColor: 'rgba(3,12,32,0.94)',
        borderColor: '#00d4ff',
        borderWidth: 1,
        textStyle: { color: '#ffffff', fontFamily: 'Cairo, Tahoma, sans-serif' },
        formatter: tooltip
      },
      visualMap: {
        type: 'piecewise',
        left: 8,
        bottom: 8,
        itemWidth: 16,
        itemHeight: 11,
        itemGap: 4,
        textStyle: { color: '#dff3ff', fontSize: 11.5, fontFamily: 'Cairo, Tahoma, sans-serif', fontWeight: 'bold' },
        pieces: bandPieces(),
        inRange: { color: BAND_COLORS },
        outOfRange: { color: 'rgba(120,140,170,0.25)' }
      },
      series: [{
        id: 'world3d',
        type: 'map3D',
        map: 'world',
        regionHeight: 0.35,
        shading: 'lambert',
        boxWidth: 100,
        boxHeight: 4,
        boxDepth: 'auto',
        itemStyle: { color: 'rgba(120,140,170,0.28)', borderWidth: 0 },
        label: {
          show: false,
          color: '#ffffff',
          fontWeight: 'bold',
          fontSize: window.innerWidth < 760 ? 11 : 13,
          textBorderColor: 'rgba(3,12,32,0.95)',
          textBorderWidth: 3,
          formatter: function (p) {
            var c = byMap[p.name];
            return (c && (slotIndex('c:' + c.name) >= 0 || c.name === EGYPT_NAME)) ? shortLabel(c) : '';
          }
        },
        emphasis: { itemStyle: { color: '#00d4ff' }, label: { show: true, color: '#00121f' } },
        light: { main: { intensity: 0.75, shadow: false, alpha: 28, beta: 12 }, ambient: { intensity: 0.95 } },
        viewControl: {
          alpha: 40, beta: -6, distance: glDist, minAlpha: 5, maxAlpha: 89,
          rotateSensitivity: 1, zoomSensitivity: 1, panSensitivity: 1, autoRotate: false
        },
        data: map3dItems()
      }]
    };
  }

  // ---------------------- الكرة الأرضية: العلامات ----------------------
  // نقطة منتصف كل دولة هي نفس النقطة اللي بيستخدمها ليبيل الخريطة المسطّحة
  // (LABEL_AT)، فمفيش نسخة تانية من إحداثيات الدول. وكل علامة بتاخد قيمتها من
  // نفس الأرقام اللي الخريطة بترسمها، ولونها من نفس الـvisualMap اللي تحت.
  //
  // حلقة مصر: دايمة عشان مصر تتلاقى في أول لقطة من غير ما تلف الكرة، ولونها
  // سماوي عشان تتفرّق عن حلقة الاختيار البيضا. لو مصر نفسها مختارة، الأبيض
  // بتاع الاختيار بياخد مكانها (وهي ساعتها عليها اسمها، فمش بتضيع).
  var EGYPT_NAME = 'Egypt';
  var RING_EGYPT = { borderColor: '#00d4ff', borderWidth: 1.8, opacity: 1 };
  var RING_PICK = { borderColor: '#ffffff', borderWidth: 2.6, opacity: 1 };
  // إطار فاتح رفيع لكل العلامات: بيدي شكل للنقطة الغامقة فوق اليابس، فالدول
  // الصغيرة (أقل من ١٠ TWh) ما تختفيش في لون الأرض.
  var RING_PLAIN = { borderColor: 'rgba(206,232,250,0.55)', borderWidth: 0.7, opacity: 0.95 };
  var maxVal = 1;
  function updateMaxVal() {
    maxVal = 1;
    D.countries.forEach(function (c) {
      var a = lastVal(c), b = fcVal(c);
      if (a !== null && a > maxVal) { maxVal = a; }
      if (b !== null && b > maxVal) { maxVal = b; }
    });
  }
  // (updateMaxVal بتتنادى في boot بعد ما البيانات توصل من Streamlit)

  // حجم العلامة من القيمة: الجدر التربيعي عشان الصين ما تدوسش على الدنيا كلها
  function markerSize(v) {
    var r = Math.sqrt(Math.max(0, v || 0) / maxVal);
    return (window.innerWidth < 760 ? 4.5 : 5) + 9 * r;
  }

  function globeItems() {
    var out = [];
    D.countries.forEach(function (c) {
      if (!c.map) { return; }
      var at = LABEL_AT[c.map];
      if (!at) { return; }
      var v = currentValue(c);
      if (v === null || v === undefined) { return; }
      var on = slotIndex('c:' + c.name) >= 0;
      var egy = c.name === EGYPT_NAME;
      // اللون مش محدد هنا: بيجي من الـvisualMap بنفس فئات الخريطة. المختار
      // بيتعلم بإطار أبيض وكوده مكتوب جانبه، زي 2D و 3D.
      var item = {
        name: c.map,
        value: [at[0], at[1], v],
        itemStyle: on ? RING_PICK : (egy ? RING_EGYPT : RING_PLAIN)
      };
      if (egy) { item.symbolSize = markerSize(v) + 3; }
      if (on) {
        item.label = {
          show: true,
          formatter: shortLabel(c),
          color: '#ffffff',
          fontWeight: 'bold',
          fontSize: window.innerWidth < 760 ? 11 : 12,
          textBorderColor: 'rgba(3,12,32,0.95)',
          textBorderWidth: 3
        };
      }
      out.push(item);
    });
    return out;
  }

  function optionGlobe() {
    return {
      backgroundColor: 'transparent',
      tooltip: {
        trigger: 'item',
        backgroundColor: 'rgba(3,12,32,0.94)',
        borderColor: '#00d4ff',
        borderWidth: 1,
        textStyle: { color: '#ffffff', fontFamily: 'Cairo, Tahoma, sans-serif' },
        formatter: tooltip
      },
      // نفس شرايح اللون بالظبط زي 2D و 3D — عشان اللون يفضل معناة واحدة
      visualMap: {
        type: 'piecewise',
        left: 8,
        bottom: 8,
        itemWidth: 16,
        itemHeight: 11,
        itemGap: 4,
        dimension: 2,
        textStyle: { color: '#dff3ff', fontSize: 11.5, fontFamily: 'Cairo, Tahoma, sans-serif', fontWeight: 'bold' },
        pieces: bandPieces(),
        inRange: { color: BAND_COLORS },
        outOfRange: { color: 'rgba(120,140,170,0.25)' }
      },
      globe: {
        baseTexture: globeTex,
        // لون أساسي أبيض = الصورة تظهر بألوانها زي ما هي. لو حطينا كحلي هنا
        // بيتضرب في الصورة فالكرة تطلع سودة خالص. الكحلي بيتحسب بس لو
        // الصورة نفسها مش متاحة.
        baseColor: '#ffffff',
        shading: 'lambert',
        globeRadius: 100,
        globeOuterRadius: 112,
        environment: 'none',
        light: { ambient: { intensity: 1.0 }, main: { intensity: 0.45, alpha: 30, beta: 6 } },
        atmosphere: { show: true, offset: 2, color: '#1f9fc4', glowPower: 3, innerGlowPower: 1.5 },
        viewControl: {
          autoRotate: false,
          distance: globeDist,
          minDistance: 110,
          maxDistance: 380,
          alpha: 22,
          beta: 100,           // الكرة بتبدأ على إفريقيا والشرق الأوسط
          rotateSensitivity: 1,
          zoomSensitivity: 1,
          panSensitivity: 0
        },
        layers: []
      },
      series: [{
        id: 'worldGlobe',
        type: 'scatter3D',
        coordinateSystem: 'globe',
        symbolSize: function (val) { return markerSize(val[2]); },
        itemStyle: RING_PLAIN,
        emphasis: { itemStyle: { borderColor: '#ffffff', borderWidth: 2, opacity: 1 } },
        label: { show: false },
        data: globeItems()
      }]
    };
  }

  function showView(next) {
    view3d = next === '3d';
    viewGlobe = next === 'globe';
    document.getElementById('v-2d').className = next === '2d' ? 'on' : '';
    document.getElementById('v-3d').className = next === '3d' ? 'on' : '';
    document.getElementById('v-globe').className = next === 'globe' ? 'on' : '';
    mapEl.style.display = next === '2d' ? 'block' : 'none';
    map3dEl.style.display = next === '3d' ? 'block' : 'none';
    globeEl.style.display = next === 'globe' ? 'block' : 'none';
    if (view3d && chart3d) { chart3d.resize(); }
    if (viewGlobe && chartGlobe) { chartGlobe.resize(); }
  }

  function enter3d() {
    if (glState === 'ready') { showView('3d'); note3d(''); return; }
    note3d('بنجهّز العرض المجسّم...');
    loadGL().then(function (ok) {
      if (!ok) {
        note3d('العرض 3D محتاج ملف المكتبة المحلي (app/static/vendor/echarts-gl.min.js) ومش متاح في الوضع ده، '
          + 'فالخريطة المسطّحة هي اللي شغالة. (بيشتغل لما enableStaticServing يبقى مفعّل.)', true);
        showView('2d');
        return;
      }
      note3d('');
      showView('3d');
      if (!chart3d) {
        chart3d = echarts.init(map3dEl, null, { renderer: 'canvas' });
        chart3d.setOption(option3d());
        chart3d.on('click', onMapClick);
      } else {
        chart3d.resize();
      }
      syncMapSel();
    });
  }

  function setZoom3d(d) {
    glDist = Math.max(14, Math.min(240, d));
    if (chart3d) { chart3d.setOption({ series: [{ viewControl: { distance: glDist } }] }); }
  }

  // جلد الكرة (الصورة) بيتحمّل مع الكرة بس، أول مرة تدوس Globe — زي مكتبة 3D
  function loadTexture() {
    // جلد الكرة محقون كـdata URL في وضع الـiframe
    if (window.GLOBE_TEX) { texState = 'ready'; globeTex = window.GLOBE_TEX; return Promise.resolve(globeTex); }
    if (texState === 'ready') { return Promise.resolve(globeTex); }
    if (texState === 'loading') { return texPromise; }
    if (texState === 'failed') { return Promise.resolve(''); }
    texState = 'loading';
    texPromise = new Promise(function (resolve) {
      var img = new Image();
      img.onload = function () { texState = 'ready'; globeTex = img.src; resolve(globeTex); };
      img.onerror = function () { texState = 'failed'; resolve(''); };
      img.src = BASE + '/vendor/globe_earth.png';
    });
    return texPromise;
  }

  function enterGlobe() {
    if (glState === 'ready' && texState === 'ready') {
      showView('globe');
      note3d(GL_HINT, false);
      return;
    }
    note3d('بنجهّز الكرة الأرضية...');
    loadGL().then(function (ok) {
      if (!ok) {
        note3d('وضع الكرة محتاج ملف المكتبة المحلي (app/static/vendor/echarts-gl.min.js) ومش متاح في الوضع ده، '
          + 'فالخريطة المسطّحة هي اللي شغالة. (بيشتغل لما enableStaticServing يبقى مفعّل.)', true);
        showView('2d');
        return;
      }
      return loadTexture().then(function (tex) {
        globeTex = tex || '';
        showView('globe');
        note3d(globeTex
          ? GL_HINT
          : 'صورة سطح الكرة (app/static/vendor/globe_earth.png) مش متاحة، فالكرة بتظهر بلون واحد — شغّل app/make_globe_texture.py.', !globeTex);
        if (!chartGlobe) {
          chartGlobe = echarts.init(globeEl, null, { renderer: 'canvas' });
          chartGlobe.setOption(optionGlobe());
          chartGlobe.on('click', onMapClick);
        } else {
          chartGlobe.resize();
        }
        syncMapSel();
      });
    });
  }

  function setGlobeDist(d) {
    globeDist = Math.max(110, Math.min(380, d));
    if (chartGlobe) { chartGlobe.setOption({ globe: { viewControl: { distance: globeDist } } }); }
  }

  // ---------------------- شريط السنين (تشغيل سنة بسنة) ----------------------
  // وضع رابع مستقل: mode === 'year'. الخريطة بتترسم لسنة واحدة، والزرار
  // بيشغّل السنين من أول سنة في البيانات لآخر سنة توقع. اللي بعد آخر سنة فعلية
  // بيتعلم بحالتين مع بعض: شريط «توقع» برتقالي فوق، وخطوط قطرية برتقالية على
  // الخريطة — عشان محدش يفتكر إن دي أرقام مقاسة.
  var tl = { year: 0, playing: false, timer: null, min: 0, max: 0 };

  // قيمة الدولة في سنة معيّنة: من الفعلي لو موجود، وإلا من التوقع
  function valueAt(c, y) {
    if (!c._by) {
      var by = {};
      c.hist.forEach(function (p) { by[p[0]] = p[1]; });
      c.fc.forEach(function (p) { if (by[p[0]] === undefined) { by[p[0]] = p[1]; } });
      c._by = by;
    }
    var v = c._by[y];
    return v === undefined ? null : v;
  }

  // القيمة اللي الخريطة بتعرضها دلوقتي — مكان واحد لكل العروض التلاتة
  function currentValue(c) {
    if (mode === 'year') { return valueAt(c, tl.year); }
    return mode === 'now' ? lastVal(c) : fcVal(c);
  }

  function tlShownYear() {
    return mode === 'year' ? tl.year : (mode === 'fc' ? T : LAST);
  }

  function tlPaint() {
    var y = tlShownYear();
    var isFc = y > LAST;
    var lab = document.getElementById('tl-y');
    var kind = document.getElementById('tl-kind');
    var range = document.getElementById('tl-range');
    if (lab) { lab.textContent = y; lab.className = isFc ? 'fc' : ''; }
    if (kind) { kind.textContent = isFc ? 'توقع' : 'فعلي'; kind.className = 'chip' + (isFc ? ' fc' : ''); }
    if (range) { range.value = String(y); }
    // الخطوط القطرية بتظهر لما اللي معروض يبقى توقع (سنين السحب أو زرار التوقع)
    [mapEl, map3dEl, globeEl].forEach(function (el) {
      if (el) { el.className = isFc ? 'fcyear' : ''; }
    });
    // الكرة: مفيش خطوط فوقها (بتعتمها)، فحالة التوقع بتتعلم بلون الهالة
    if (chartGlobe && isFc !== globeFc) {
      globeFc = isFc;
      chartGlobe.setOption({
        globe: {
          atmosphere: {
            show: true, offset: 2, color: isFc ? '#ffd166' : '#1f9fc4',
            glowPower: 3, innerGlowPower: 1.5
          }
        }
      });
    }
  }

  function tlStop() {
    tl.playing = false;
    if (tl.timer) { clearInterval(tl.timer); tl.timer = null; }
    var b = document.getElementById('tl-play');
    if (b) { b.textContent = '▶'; b.className = 'ic'; b.title = 'شغّل السنين'; }
  }

  function tlGo(y) {
    tl.year = Math.max(tl.min, Math.min(FCEND, y));
    mode = 'year';
    document.getElementById('m-now').className = '';
    document.getElementById('m-fc').className = '';
    stopPulse();
    tlPaint();
    syncMapSel();
  }

  function tlPlay() {
    if (tl.playing) { tlStop(); return; }
    if (mode !== 'year' || tl.year >= FCEND) { tlGo(tl.min); }
    tl.playing = true;
    var b = document.getElementById('tl-play');
    if (b) { b.textContent = '⏸'; b.className = 'ic on'; b.title = 'إيقاف'; }
    tl.timer = setInterval(function () {
      if (tl.year >= FCEND) { tlStop(); return; }
      tlGo(tl.year + 1);
    }, 340);
  }

  // ---------------------- نبض اتجاه التوقع ----------------------
  // في عرض التوقع بس: أعلى ٤ دول زيادة وأعلى ٤ دول نقص (نسبة التغير، وبحد
  // أدنى ٥٪) حدودها بتنبض: أخضر لللي بيزيد، أحمر لللي بينقص. مش كل الدول —
  // كده الخريطة تبقى وميض ومفيش حد يقرأ منها حاجة. وبناخد من الاتجاهين عشان
  // اللونين يبانوا مع بعض؛ لو خدنا أعلى ٨ بالماقنيتيود ممكن يطلعوا كلهم زيادة.
  // التغير ده هو نفسه رقم «التغير» اللي في لوحة الدولة.
  var PULSE_MIN_PCT = 5, PULSE_EACH = 4;
  var pulsePhase = false, pulseTimer = null, pulseKeys = {};

  function computePulseKeys() {
    pulseKeys = {};
    if (mode !== 'fc') { return; }
    var ups = [], downs = [];
    D.countries.forEach(function (c) {
      if (!c.map) { return; }
      var p = pct(c);
      if (p === null || Math.abs(p) < PULSE_MIN_PCT) { return; }
      (p > 0 ? ups : downs).push({ name: c.map, p: p });
    });
    ups.sort(function (a, b) { return b.p - a.p; });
    downs.sort(function (a, b) { return a.p - b.p; });
    ups.slice(0, PULSE_EACH).forEach(function (o) { pulseKeys[o.name] = 'up'; });
    downs.slice(0, PULSE_EACH).forEach(function (o) { pulseKeys[o.name] = 'down'; });
  }

  function pulseStep() {
    pulsePhase = !pulsePhase;
    if (mode !== 'fc' || !mapReady) { return; }
    chart.setOption({ series: [{ id: 'world', data: mapData() }] });
  }

  function startPulse() {
    stopPulse();
    computePulseKeys();
    for (var k in pulseKeys) {
      if (Object.prototype.hasOwnProperty.call(pulseKeys, k)) {
        pulseTimer = setInterval(pulseStep, 950);
        return;
      }
    }
  }

  function stopPulse() {
    if (pulseTimer) { clearInterval(pulseTimer); pulseTimer = null; }
    pulseKeys = {};
    pulsePhase = false;
  }

  // ليبيلز المختارين: لو ليبيلين فوق بعض على الزوم الحالي، بنخفي اللي بيتداخل
  // والإطار الأبيض بيفضل على الدولة. أول خانة في المقارنة ليها الأولوية.
  var LABEL_AT = {};   // اسم الخريطة -> [lon, lat] لنقطة مناسبة للبيل

  function buildLabelAnchors(geoJson) {
    (geoJson.features || []).forEach(function (f) {
      var nm = f.properties && f.properties.name;
      if (!nm || !f.geometry) { return; }
      var polys = f.geometry.type === 'MultiPolygon' ? f.geometry.coordinates : [f.geometry.coordinates];
      var best = null, bestA = -1;
      polys.forEach(function (poly) {
        var ring = poly && poly[0];
        if (!ring || ring.length < 4) { return; }
        var a = 0, cx = 0, cy = 0;
        for (var i = 0; i < ring.length - 1; i++) {
          var cr = ring[i][0] * ring[i + 1][1] - ring[i + 1][0] * ring[i][1];
          a += cr;
          cx += (ring[i][0] + ring[i + 1][0]) * cr;
          cy += (ring[i][1] + ring[i + 1][1]) * cr;
        }
        a /= 2;
        if (a !== 0 && Math.abs(a) > bestA) { bestA = Math.abs(a); best = [cx / (6 * a), cy / (6 * a)]; }
      });
      if (best) { LABEL_AT[nm] = [best[0], best[1], bestA]; }
    });
  }

  function hideCollidingLabels(items) {
    var kept = [];
    // بنجرّب الليبيلز بالترتيب من الدولة الأكبر للأصغر، فالدولة اللي عندها مكان
    // للاسم هي اللي بيتكتب، والباقي بيتخفي — والإطار الأبيض بيفضل على الكل
    var pending = items.filter(function (it) { return it.label && it.label.show && LABEL_AT[it.name]; });
    pending.sort(function (a, b) { return (LABEL_AT[b.name][2] || 0) - (LABEL_AT[a.name][2] || 0); });
    pending.forEach(function (it) {
      var at = LABEL_AT[it.name];
      var p = null;
      try { p = chart.convertToPixel({ seriesIndex: 0 }, at); } catch (err) { p = null; }
      if (!p) { return; }
      var text = String(it.label.formatter || '');
      var w = text.length * 6.6 + 8;
      var h = 15;
      var box = { x0: p[0] - w / 2, x1: p[0] + w / 2, y0: p[1] - h / 2, y1: p[1] + h / 2 };
      for (var i = 0; i < kept.length; i++) {
        var k = kept[i];
        if (box.x0 < k.x1 && box.x1 > k.x0 && box.y0 < k.y1 && box.y1 > k.y0) {
          it.label.show = false;   // بيتخفي لو بيتداخل، والإطار بيفضل
          return;
        }
      }
      kept.push(box);
    });
  }

  function tooltip(p) {
    var c = byMap[p.name];
    if (!c) {
      return '<b>' + p.name + '</b><br/><span style="color:#9fc4e0">لا توجد بيانات لهذه الدولة في المشروع</span>';
    }
    var ch = pct(c);
    return '<div style="direction:rtl;font-family:Cairo,Tahoma,sans-serif">'
      + '<b style="font-size:14px">' + c.name + '</b><br/>'
      + 'الآن (' + LAST + '): <b dir="ltr">' + fmt(lastVal(c)) + ' TWh</b><br/>'
      + 'التوقع ' + T + ': <b dir="ltr">' + fmt(fcVal(c)) + ' TWh</b>'
      + (ch === null ? '' : '<br/>التغير: <b>' + (ch >= 0 ? '+' : '') + ch.toFixed(1) + '%</b>')
      + '<br/><span style="color:#9fc4e0;font-size:11px">المس لعرض التاريخ كامل</span></div>';
  }

  var option = null;
  function buildOption() {
  return {
    backgroundColor: 'transparent',
    tooltip: {
      trigger: 'item',
      backgroundColor: 'rgba(3,12,32,0.94)',
      borderColor: '#00d4ff',
      borderWidth: 1,
      textStyle: { color: '#ffffff', fontFamily: 'Cairo, Tahoma, sans-serif' },
      formatter: tooltip
    },
    visualMap: {
      type: 'piecewise',
      left: 8,
      bottom: 8,
      itemWidth: 16,
      itemHeight: 11,
      itemGap: 4,
      textStyle: { color: '#dff3ff', fontSize: 11.5, fontFamily: 'Cairo, Tahoma, sans-serif', fontWeight: 'bold' },
      pieces: bandPieces(),
      inRange: { color: BAND_COLORS },
      outOfRange: { color: 'rgba(120,140,170,0.25)' }
    },
    series: [{
      id: 'world',
      type: 'map',
      map: 'world',
      roam: true,
      scaleLimit: { min: 0.7, max: 12 },
      zoom: 1,
      layoutCenter: ['50%', '53%'],
      layoutSize: '112%',
      // الاختيار مش بيستخدم select بتاعة ECharts: لو استخدمناها بتغيّر لون
      // المساحة، واللون هنا هو اللي بيقول قيمة الاستهلاك. العلامة بتيجي من
      // itemStyle لكل دولة في mapData (إطار أبيض + هالة).
      selectedMode: false,
      label: { show: false },
      // لو اسمين مختارين فوق بعض، اللي ميفيتش بيتخفي — الإطار الأبيض بيفضل
      labelLayout: { hideOverlap: true },
      itemStyle: { areaColor: 'rgba(120,140,170,0.22)', borderColor: 'rgba(6,20,44,0.9)', borderWidth: 0.6 },
      emphasis: {
        label: { show: true, color: '#00121f', fontWeight: 'bold', fontSize: 11 },
        itemStyle: { areaColor: '#00d4ff', borderColor: '#ffffff', borderWidth: 1.6 }
      },
      data: mapData()
    }]
  };
  }

  // -------------------- جدول بيانات الدولة سنة بسنة --------------------
  // بلوك مستقل عشان يسهل تشيله أو تمدده: الجدول بيتحدد من c.hist (الفعلي)
  // و c.fc (التوقع)، وبينهم صف فصل بيقول آخر سنة فعلية. لو مش عايزه، امسح
  // الدالة دي + نداءها في renderPanel + بلوك #ptable من charts.css.
  function renderTable(c) {
    var body = document.getElementById('ptbody');
    if (!body) { return; }
    var box = document.getElementById('ptable');
    var wrap = document.getElementById('ptwrap');
    var metaEl = document.getElementById('ptmeta');
    body.innerHTML = '';
    if (!c) {
      if (box) { box.style.display = 'none'; }
      return;
    }
    if (box) { box.style.display = ''; }

    var lastHist = c.hist.length ? c.hist[c.hist.length - 1][0] : null;
    function row(year, val, cls) {
      var tr = document.createElement('tr');
      tr.className = cls;
      tr.innerHTML = '<td dir="ltr">' + year + '</td>'
        + '<td class="v" dir="ltr">' + fmt(val) + '</td>'
        + '<td class="t"><span class="dot"></span>' + (cls === 'fc' ? 'توقع' : 'فعلي') + '</td>';
      return tr;
    }

    c.hist.forEach(function (p) { body.appendChild(row(p[0], p[1], 'act')); });
    var sep = null;
    if (c.fc.length) {
      sep = document.createElement('tr');
      sep.className = 'sep';
      sep.innerHTML = '<td colspan="3">'
        + (lastHist === null ? 'التوقع' : 'آخر سنة فعلية: ' + lastHist + ' — اللي تحت توقع')
        + '</td>';
      body.appendChild(sep);
      c.fc.forEach(function (p) { body.appendChild(row(p[0], p[1], 'fc')); });
    }

    if (metaEl) {
      var hist = c.hist.length ? c.hist[0][0] + '–' + lastHist : '—';
      metaEl.textContent = c.fc.length
        ? 'فعلي ' + hist + ' · توقع ' + c.fc[0][0] + '–' + c.fc[c.fc.length - 1][0]
        : 'فعلي ' + hist;
    }

    // نفتح الجدول على نقطة الانتقال، عشان تشوف آخر أرقام فعلية وأول توقع
    // من غير ما تلف لتحت
    if (wrap) {
      wrap.scrollTop = 0;
      if (sep) {
        var top = sep.offsetTop - wrap.clientHeight * 0.55;
        wrap.scrollTop = top > 0 ? top : 0;
      }
    }
  }

  function renderPanel(c, label) {
    var nameEl = document.getElementById('pname');
    var kNow = document.getElementById('k-now'), kFc = document.getElementById('k-fc'), kCh = document.getElementById('k-ch');
    var kLab = document.getElementById('kl-now');
    var note = document.getElementById('pnote');

    if (!c) {
      nameEl.innerHTML = '<b>' + label + '</b>';
      kNow.textContent = kFc.textContent = kCh.textContent = '—';
      kLab.textContent = 'الاستهلاك الآن — ' + LAST + ' (TWh)';
      note.textContent = 'هذه الدولة مش موجودة في بيانات المشروع (بيانات OWID المفلترة)، فمفيش لها تاريخ ولا توقع.';
      pchart.clear();
      renderTable(null);
      return;
    }

    // آخر سنة فعلية للدولة نفسها (بعض الدول بياناتها بتقف قبل آخر سنة عامة)
    var yNow = c.hist.length ? c.hist[c.hist.length - 1][0] : LAST;
    nameEl.innerHTML = '<b>' + c.name + '</b>';
    kLab.textContent = 'الاستهلاك الآن — ' + yNow + ' (TWh)';
    kNow.textContent = fmt(lastVal(c));
    kFc.textContent = fmt(fcVal(c));
    var ch = pct(c);
    if (ch === null) {
      kCh.textContent = '—';
      kCh.className = '';
    } else {
      // LRI..PDI: علامة الموجب محايدة، فجوه حاوية rtl بتظهر في الآخر (25.6%+).
      kCh.textContent = '\u2066' + (ch >= 0 ? '+' : '') + ch.toFixed(1) + '%' + '\u2069';
      kCh.className = ch >= 0 ? 'up' : 'down';
    }
    note.textContent = 'المتصل: الفعلي ' + c.hist[0][0] + '–' + yNow
      + '. المتقطع: توقع بطريقة «' + D.methodLabel + '».';

    var xs = [], hist = [], fc = [], bridge = [];
    c.hist.forEach(function (p) { xs.push(p[0]); hist.push(p[1]); fc.push(null); });
    if (c.hist.length) { fc[fc.length - 1] = c.hist[c.hist.length - 1][1]; }
    c.fc.forEach(function (p) { xs.push(p[0]); hist.push(null); fc.push(p[1]); });

    pchart.setOption({
      backgroundColor: 'transparent',
      grid: { left: 46, right: 12, top: 16, bottom: 34 },
      tooltip: {
        trigger: 'axis',
        backgroundColor: 'rgba(3,12,32,0.94)',
        borderColor: '#00d4ff',
        textStyle: { color: '#fff', fontFamily: 'Cairo, Tahoma, sans-serif', fontSize: 12 },
        valueFormatter: function (v) { return v === null ? '—' : fmt(v) + ' TWh'; }
      },
      xAxis: {
        type: 'category',
        data: xs,
        boundaryGap: false,
        axisLabel: { color: '#cfe9ff', fontSize: 10, interval: Math.max(1, Math.floor(xs.length / 6)) },
        axisLine: { lineStyle: { color: 'rgba(0,212,255,0.35)' } },
        splitLine: { show: false }
      },
      yAxis: {
        type: 'value',
        axisLabel: { color: '#cfe9ff', fontSize: 10 },
        splitLine: { lineStyle: { color: 'rgba(255,255,255,0.08)' } }
      },
      series: [
        {
          name: 'فعلي', type: 'line', data: hist, smooth: true, symbol: 'none',
          lineStyle: { width: 2.4, color: '#00d4ff' },
          areaStyle: { color: 'rgba(0,212,255,0.12)' }
        },
        {
          name: 'توقع', type: 'line', data: fc, smooth: true, symbol: 'none',
          lineStyle: { width: 2.4, color: '#ffd166', type: 'dashed' },
          markLine: {
            silent: true, symbol: 'none',
            lineStyle: { color: 'rgba(255,255,255,0.45)', type: 'dotted' },
            label: { show: false },
            data: [{ xAxis: String(LAST) }]
          }
        }
      ]
    }, true);
    renderTable(c);
  }

  // دول مش مرسومة على الخريطة خالص، أو أشكالها أصغر من إن الصباع تلمسها على الزوم الافتراضي
  var SMALL_AREA = 0.05;   // درجة مربعة تقريبية

  function areaOf(geom) {
    if (!geom || !geom.coordinates) { return 0; }
    var polys = geom.type === 'MultiPolygon' ? geom.coordinates : [geom.coordinates];
    var A = 0;
    for (var i = 0; i < polys.length; i++) {
      var ring = polys[i] && polys[i][0];
      if (!ring || ring.length < 4) { continue; }
      var acc = 0;
      for (var j = 0; j < ring.length - 1; j++) {
        acc += ring[j][0] * ring[j + 1][1] - ring[j + 1][0] * ring[j][1];
      }
      A += Math.abs(acc) / 2;
    }
    return A;
  }

  function fillPicker(geo) {
    var areas = {};
    if (geo && geo.features) {
      geo.features.forEach(function (f) {
        var n = f.properties && f.properties.name;
        if (n) { areas[n] = areaOf(f.geometry); }
      });
    }
    var noShape = [], tiny = [];
    D.countries.forEach(function (c) {
      if (!c.map) { noShape.push(c); }
      else if (areas[c.map] !== undefined && areas[c.map] < SMALL_AREA) { tiny.push(c); }
    });
    var sel = document.getElementById('offsel');
    function group(label, list) {
      if (!list.length) { return; }
      var g = document.createElement('optgroup');
      g.label = label;
      list.forEach(function (c) { g.appendChild(new Option(c.name, c.name)); });
      sel.appendChild(g);
    }
    group('مش مرسومة على الخريطة', noShape);
    group('صغيرة جداً على الخريطة', tiny);
    var total = noShape.length + tiny.length;
    document.getElementById('offlab').textContent = total
      ? 'دول مش على الخريطة أو صغيرة على الضغط (' + total + '):' : '';
    document.getElementById('picker').style.display = total ? '' : 'none';
  }

  function showCountry(mapName) {
    var sel = document.getElementById('offsel');
    if (sel) { sel.value = ''; }
    renderPanel(byMap[mapName], mapName);
  }

  function showOffMap(name) {
    var c = byName[name];
    if (!c) { return; }
    toggleSlot({ key: 'c:' + c.name, label: c.name, kind: 'country', data: c });
    renderPanel(c, name);
  }

  document.getElementById('offsel').addEventListener('change', function () {
    if (this.value) { showOffMap(this.value); }
  });

  function flagEmoji(iso) {
    if (!iso || iso.length < 2) { return ''; }
    return iso.slice(0, 2).toUpperCase().replace(/./g, function (ch) {
      return String.fromCodePoint(127397 + ch.charCodeAt(0));
    });
  }

  function paintMode(next) {
    mode = next;
    tlStop();
    document.getElementById('m-now').className = next === 'now' ? 'on' : '';
    document.getElementById('m-fc').className = next === 'fc' ? 'on' : '';
    tlPaint();
    chart.setOption({ series: [{ data: mapData() }] });
    if (view3d && chart3d) { chart3d.setOption({ series: [{ data: map3dItems() }] }); }
    if (viewGlobe && chartGlobe) { chartGlobe.setOption({ series: [{ data: globeItems() }] }); }
    if (next === 'fc') { startPulse(); } else { stopPulse(); }
  }

  document.getElementById('m-now').onclick = function () { paintMode('now'); };
  document.getElementById('m-fc').onclick = function () { paintMode('fc'); };

  document.getElementById('tl-play').onclick = function () { tlPlay(); };
  document.getElementById('tl-range').addEventListener('input', function () {
    tlStop();
    tlGo(Number(this.value));
  });

  function setZoom(z) {
    zoomLevel = Math.max(0.7, Math.min(12, z));
    chart.setOption({ series: [{ zoom: zoomLevel }] });
  }
  document.getElementById('z-in').onclick = function () {
    if (view3d) { setZoom3d(glDist * 0.78); }
    else if (viewGlobe) { setGlobeDist(globeDist * 0.82); }
    else { setZoom(zoomLevel * 1.5); }
  };
  document.getElementById('z-out').onclick = function () {
    if (view3d) { setZoom3d(glDist / 0.78); }
    else if (viewGlobe) { setGlobeDist(globeDist / 0.82); }
    else { setZoom(zoomLevel / 1.5); }
  };
  document.getElementById('z-reset').onclick = function () {
    if (view3d) { setZoom3d(GL_DIST); return; }
    if (viewGlobe) { setGlobeDist(GL_DIST_G); return; }
    zoomLevel = 1;
    chart.setOption({ series: [{ zoom: 1, center: null }] });
  };

  document.getElementById('v-2d').onclick = function () { note3d(''); showView('2d'); };
  document.getElementById('v-3d').onclick = function () { if (!view3d) { enter3d(); } };
  document.getElementById('v-globe').onclick = function () { if (!viewGlobe) { enterGlobe(); } };

  var roamTimer = null;
  chart.on('georoam', function () {
    var o = chart.getOption();
    if (o.series && o.series[0] && o.series[0].zoom) { zoomLevel = o.series[0].zoom; }
    // الزوم بيغيّر أماكن الليبيلز، فبنعيد حساب التداخل بعد ما الحركة تهدا
    if (slots.length > 1) {
      if (roamTimer) { clearTimeout(roamTimer); }
      roamTimer = setTimeout(function () { roamTimer = null; syncMapSel(); }, 180);
    }
  });

  function onMapClick(p) {
    if (!(p && p.name && (p.componentType === 'series' || p.seriesType === 'map' || p.seriesType === 'map3D'))) { return; }
    var c = byMap[p.name];
    var wasLong = longFired;
    longFired = false;        // الضغطة المطوّلة بتتستهلك مرة واحدة
    if (wasLong) {
      // في 2D القارة اتضافت وقت ما الضغطة طالت. في 3D والكرة مفيش تحويل بكسل
      // لإحداثيات، فبنعرف مدة الضغط وقت الرفع وبنضيف القارة هنا.
      if ((view3d || viewGlobe) && c) { addContinent(c); }
      setTimeout(syncMapSel, 0);
      return;
    }
    if (c) {
      toggleSlot({ key: 'c:' + c.name, label: c.name, kind: 'country', data: c });
      // حالة الاختيار بقت جزء من mapData، فبنعيد رسمها بعد كل ضغطة عشان
      // الضغطة الخامسة (لما الأربعة مليانين) متسيبش الدولة معلّمة
      setTimeout(syncMapSel, 0);
    }
    showCountry(p.name);
  }

  chart.on('click', onMapClick);

  // الضغطة المطوّلة في 3D والكرة: map3D و globe مفيهمش تحويل من بكسل لإحداثيات،
  // فبنقيس مدة الضغط على الحاوية، ولما ECharts يبعت click بعد رفع الصباع بنبقى
  // عارفين الدولة من اسم الحدث ونضيف قارتها بدل الدولة نفسها.
  var press3d = null;
  [map3dEl, globeEl].forEach(function (el) {
    el.addEventListener('pointerdown', function (e) {
      if (e.pointerType === 'mouse' && e.button !== 0) { return; }
      press3d = { t: Date.now(), x: e.clientX, y: e.clientY, moved: false };
    });
    el.addEventListener('pointermove', function (e) {
      if (!press3d) { return; }
      if (Math.abs(e.clientX - press3d.x) > 12 || Math.abs(e.clientY - press3d.y) > 12) { press3d.moved = true; }
    });
    el.addEventListener('pointerup', function () {
      if (!press3d) { return; }
      if (!press3d.moved && Date.now() - press3d.t >= 600) { longFired = true; }
      press3d = null;
    });
    el.addEventListener('pointercancel', function () { press3d = null; });
    el.addEventListener('contextmenu', function (e) { e.preventDefault(); });
  });

  // ضغطة مطوّلة: بنحسب مدة الضغط على حاوية الخريطة. أي حركة أكبر من ١٢ بكسل
  // (زوم أو سحب) بتلغي الضغطة، وECharts بيبعت click بعد ما الصباع يتشال،
  // فبنستخدم العلم longFired عشان الدوسة العادية متنفذش بعد الضغطة المطوّلة.
  var LONG_MS = 600, PRESS_SLOP = 12;
  var pressTimer = null, pressFrom = null, longFired = false;

  function clearPress() {
    if (pressTimer) { clearTimeout(pressTimer); pressTimer = null; }
    pressFrom = null;
  }

  // الدولة اللي تحت صباع المستخدم: بنحوّل البكسل لإحداثيات، وبعدين نشوف
  // النقطة جوه شكل أنهي دولة في ملف الخريطة
  function inRing(x, y, ring) {
    var ins = false;
    for (var i = 0, j = ring.length - 1; i < ring.length; j = i++) {
      var xi = ring[i][0], yi = ring[i][1], xj = ring[j][0], yj = ring[j][1];
      if ((yi > y) !== (yj > y) && x < (xj - xi) * (y - yi) / (yj - yi) + xi) { ins = !ins; }
    }
    return ins;
  }

  function inFeature(x, y, geom) {
    if (!geom) { return false; }
    var polys = geom.type === 'MultiPolygon' ? geom.coordinates : [geom.coordinates];
    for (var p = 0; p < polys.length; p++) {
      if (polys[p] && polys[p][0] && inRing(x, y, polys[p][0])) { return true; }
    }
    return false;
  }

  function countryAt(clientX, clientY) {
    var rect = mapEl.getBoundingClientRect();
    var ll = chart.convertFromPixel({ seriesIndex: 0 }, [clientX - rect.left, clientY - rect.top]);
    if (!ll) { return null; }
    var mapInfo = echarts.getMap && echarts.getMap('world');
    var feats = mapInfo && mapInfo.geoJson && mapInfo.geoJson.features;
    if (!feats) { return null; }
    for (var i = 0; i < feats.length; i++) {
      var nm = feats[i].properties && feats[i].properties.name;
      if (nm && byMap[nm] && inFeature(ll[0], ll[1], feats[i].geometry)) { return byMap[nm]; }
    }
    return null;
  }

  mapEl.addEventListener('pointerdown', function (e) {
    longFired = false;
    if (e.pointerType === 'mouse' && e.button !== 0) { return; }
    pressFrom = { x: e.clientX, y: e.clientY };
    if (pressTimer) { clearTimeout(pressTimer); }
    pressTimer = setTimeout(function () {
      pressTimer = null;
      var c = pressFrom ? countryAt(pressFrom.x, pressFrom.y) : null;
      if (c) {
        longFired = true;     // الضغطة اللي جاية (لو جت) هتتطنش
        addContinent(c);
      }
    }, LONG_MS);
  });

  mapEl.addEventListener('pointermove', function (e) {
    if (!pressFrom || !pressTimer) { return; }
    if (Math.abs(e.clientX - pressFrom.x) > PRESS_SLOP || Math.abs(e.clientY - pressFrom.y) > PRESS_SLOP) {
      clearPress();
    }
  });

  mapEl.addEventListener('pointerup', clearPress);
  mapEl.addEventListener('pointercancel', clearPress);
  mapEl.addEventListener('pointerleave', clearPress);
  // على الموبايل الضغطة الطويلة بتفتح قائمة المتصفح، فبنقفلها على الخريطة
  mapEl.addEventListener('contextmenu', function (e) { e.preventDefault(); });

  // أيقونات القارات (مسارات SVG مبسّطة من Natural Earth) — أزرار القارات تحت الخريطة بالأيقونات بدل الأسماء
  var CONT_ICONS = {
    'Africa': 'M33.0 30.0L33.0 28.2L34.6 27.5L35.2 26.2L35.8 27.9L35.4 27.9L34.2 32.3L33.5 32.6L32.8 32.4L32.4 31.1L33.0 30.0ZM8.4 18.5L6.1 17.1L4.7 15.3L5.0 15.0L4.1 14.7L4.8 14.2L4.2 14.3L3.8 13.6L4.5 12.3L4.0 10.5L5.9 10.5L6.4 8.3L7.9 8.3L7.9 7.6L6.7 7.9L5.5 9.4L5.0 10.5L4.0 10.5L5.9 7.4L7.4 6.5L7.7 5.2L9.5 3.7L11.1 4.1L12.5 3.4L16.6 3.0L17.3 3.2L16.9 4.7L21.0 6.3L22.3 5.1L25.7 6.1L28.1 5.8L28.2 7.5L27.3 6.7L30.7 13.5L32.4 14.7L32.1 15.6L32.5 16.2L34.6 16.8L35.1 15.3L36.2 15.0L34.6 18.5L30.5 22.8L31.3 27.6L28.3 29.8L28.7 32.0L27.3 32.8L27.3 34.0L25.2 36.2L21.4 37.0L20.7 36.7L20.6 35.5L19.1 33.2L18.9 31.2L17.6 29.1L18.5 25.8L17.8 23.5L18.2 23.4L16.1 20.9L16.7 20.5L16.6 18.6L15.9 18.2L14.8 18.6L13.8 17.5L11.1 18.4L8.4 18.5Z',
    'Asia': 'M10.5 23.2L6.8 25.8L6.6 24.5L4.9 21.7L5.2 19.3L3.3 19.4L3.0 18.6L4.6 17.9L6.1 18.2L6.5 18.0L6.2 17.5L8.0 18.0L8.4 18.4L8.1 19.1L9.2 19.3L8.9 18.2L9.3 18.2L8.3 17.3L9.0 16.7L8.1 16.8L7.5 16.2L8.5 15.3L10.5 15.6L10.5 10.6L12.3 10.9L12.0 10.2L13.3 9.7L13.5 10.9L12.5 11.3L13.2 11.5L13.7 10.8L14.2 10.7L14.3 10.9L14.3 11.0L14.4 11.1L14.7 11.1L14.4 10.7L13.5 10.7L13.8 9.7L14.2 10.2L14.7 10.2L14.0 9.9L15.6 10.0L15.4 10.3L15.6 10.4L15.7 10.0L15.0 9.5L16.4 9.7L16.2 9.2L20.3 8.4L22.4 8.9L20.5 9.7L24.7 9.4L25.8 9.6L25.4 9.8L26.2 10.3L26.6 9.9L28.2 10.1L28.3 9.7L32.4 10.2L32.8 10.9L33.5 10.5L34.9 10.8L34.9 10.4L37.0 10.7L37.0 11.8L35.8 11.9L36.9 12.4L34.8 13.2L33.4 13.1L33.0 13.6L33.3 14.2L31.8 15.6L31.9 13.7L33.8 12.5L32.6 13.0L32.7 12.6L31.9 12.7L31.5 13.4L28.9 13.3L27.1 14.5L28.5 15.2L27.1 17.5L25.4 18.5L25.7 19.8L25.2 20.0L24.9 18.6L24.0 18.8L24.3 18.3L23.2 18.7L24.3 19.2L23.6 19.8L24.2 20.7L23.7 20.5L24.2 20.9L23.7 22.4L21.6 23.8L20.8 23.6L21.4 25.8L20.7 26.7L19.3 25.6L19.2 26.7L20.3 28.8L19.0 27.0L18.8 24.7L18.1 24.9L17.3 22.9L15.0 25.0L14.4 27.0L13.3 23.2L12.9 23.6L11.9 22.3L9.1 22.0L8.1 21.0L7.8 21.3L8.6 22.7L9.7 22.1L10.5 23.2Z',
    'Europe': 'M10.4 31.7L9.3 31.6L9.2 27.4L9.8 27.0L12.2 27.2L12.4 25.8L12.7 26.2L12.2 24.6L11.0 23.7L12.3 23.7L12.1 22.9L13.1 23.1L13.6 22.1L14.6 21.9L15.1 20.5L16.8 20.3L16.1 18.2L16.9 17.9L16.3 17.9L17.2 17.4L16.8 19.7L17.5 20.1L18.1 19.7L18.7 20.3L18.4 19.9L20.7 19.7L21.3 18.8L21.4 19.4L21.6 17.6L22.7 17.8L22.3 16.4L25.0 16.0L24.4 15.4L22.1 16.0L22.2 15.6L21.5 15.5L21.5 13.7L23.1 12.5L22.8 11.8L22.0 11.8L21.2 13.3L19.8 14.2L19.8 15.4L20.5 16.0L19.4 16.8L19.2 18.6L18.0 19.0L17.2 15.9L16.1 17.2L15.1 16.8L15.7 15.5L15.2 15.9L14.9 15.2L16.0 15.0L15.0 15.1L15.2 14.9L14.9 14.7L15.0 14.6L15.2 14.7L15.6 14.6L14.9 14.4L15.8 14.5L15.4 14.1L17.3 13.5L17.5 13.1L16.7 13.3L18.1 12.3L18.0 11.7L18.4 11.7L18.6 11.6L18.1 11.7L18.5 11.2L18.3 11.2L19.2 11.0L18.6 10.9L19.3 10.7L18.8 10.5L20.1 10.1L19.5 10.1L20.2 9.4L21.8 9.2L21.5 8.8L22.3 9.1L23.3 8.5L23.0 9.0L24.2 8.3L24.1 9.0L24.4 8.5L25.4 8.8L24.4 8.9L24.7 9.3L25.8 9.1L26.4 9.4L26.2 9.8L27.3 9.6L29.4 10.6L29.4 11.2L28.4 11.7L25.7 11.0L26.9 11.9L26.8 12.8L27.9 13.3L28.2 12.9L27.5 12.5L29.2 12.8L28.9 12.1L29.8 11.4L30.6 11.9L30.3 10.0L31.6 10.3L30.9 10.8L31.5 11.3L34.4 9.8L34.8 9.7L34.3 10.2L34.9 10.3L37.0 9.9L37.0 22.1L35.3 22.4L34.8 22.0L34.8 22.4L33.3 21.5L32.5 22.8L31.9 22.5L31.6 23.8L32.7 25.3L31.9 25.6L31.6 26.5L31.9 27.2L32.1 26.9L32.1 28.7L31.0 27.7L28.9 27.2L27.6 26.0L28.7 24.6L27.0 25.1L27.1 25.9L27.6 25.9L26.5 26.6L25.9 25.9L26.4 25.4L25.5 25.1L26.0 25.0L25.6 24.6L23.4 29.1L22.4 29.1L22.5 29.6L22.0 29.2L22.3 30.1L21.9 30.4L22.6 30.8L22.0 31.2L22.2 32.0L21.4 31.0L22.2 30.8L21.3 30.7L20.6 29.3L20.7 28.3L18.3 25.6L17.8 25.9L17.9 26.7L20.3 29.5L19.7 29.3L19.3 31.0L19.2 29.5L16.4 26.5L15.4 27.5L14.2 27.4L14.2 28.3L13.2 29.0L12.7 29.9L13.0 30.4L12.0 31.8L10.6 32.3L10.4 31.7ZM11.9 21.5L10.7 21.5L11.2 20.5L11.8 20.4L11.7 19.3L10.8 19.4L11.0 18.5L10.5 19.1L10.9 16.8L11.7 16.8L11.2 17.6L12.1 17.5L11.3 18.6L12.0 18.7L12.9 20.8L13.6 20.9L13.0 21.7L13.3 22.1L10.6 22.7L11.9 21.5ZM6.9 11.6L7.4 12.4L5.3 13.6L3.7 13.3L4.2 12.7L3.2 12.5L4.1 12.2L3.0 12.1L3.9 11.8L3.6 11.5L4.3 11.8L4.4 12.4L4.8 11.7L6.9 11.6Z',
    'North America': 'M11.2 16.8L10.8 16.9L10.1 15.7L9.8 16.0L7.7 15.1L7.3 15.5L6.5 15.7L7.1 15.0L5.1 16.7L4.0 17.1L5.5 15.8L4.3 15.9L4.4 15.3L3.6 15.3L4.6 14.0L3.0 13.7L4.7 13.5L3.3 12.9L5.5 12.0L10.2 12.8L11.7 12.2L16.2 13.5L16.6 12.8L15.9 12.9L16.4 12.7L18.7 12.9L18.7 13.5L19.2 12.6L18.5 12.0L19.0 11.8L20.5 13.3L20.9 12.4L21.8 12.8L21.8 13.3L21.4 13.5L21.2 13.3L21.1 13.3L21.0 13.4L21.3 13.6L19.6 13.7L20.6 13.9L20.4 14.2L19.1 14.2L19.8 14.5L18.9 15.8L19.3 16.4L21.6 17.0L21.9 18.3L22.3 18.4L22.2 17.1L22.9 16.6L22.5 14.8L24.4 15.2L24.4 16.2L25.5 15.4L26.3 17.0L27.0 17.2L26.4 17.6L27.3 17.5L27.4 17.9L25.1 18.5L23.3 20.0L25.2 18.8L25.5 19.0L25.0 19.2L26.2 20.0L25.3 20.6L25.4 19.8L24.5 20.3L24.3 21.2L23.1 21.7L23.2 22.2L23.0 22.6L22.8 21.9L23.1 23.0L21.9 24.0L21.9 26.3L21.5 25.0L20.8 24.6L19.9 24.6L20.1 25.1L18.9 24.8L18.3 25.5L18.7 28.2L19.6 28.3L19.9 27.5L20.6 27.4L20.2 29.1L21.4 29.3L21.6 31.2L22.2 31.1L22.7 31.3L22.6 31.8L22.2 31.2L21.9 31.8L20.9 31.0L20.5 29.9L16.7 28.1L16.5 27.0L14.5 24.1L15.6 27.0L12.8 22.3L12.4 19.1L13.0 19.2L11.7 18.1L11.2 16.8ZM30.6 13.9L30.1 15.5L29.0 15.2L28.2 14.2L28.7 14.1L28.4 13.9L28.5 14.0L28.2 14.2L28.5 13.7L28.1 13.8L27.9 13.7L28.6 13.3L27.9 13.6L27.8 13.3L28.6 13.2L27.8 13.2L28.6 13.0L27.9 12.9L28.6 12.4L27.6 12.2L28.5 12.3L28.3 11.9L27.4 12.0L27.7 11.6L26.8 10.6L24.6 10.5L24.0 10.2L25.1 10.1L23.6 9.9L25.2 9.6L25.6 9.3L24.8 9.2L26.3 8.7L30.8 8.6L29.6 8.3L34.8 8.5L32.4 8.8L34.9 8.7L34.3 9.1L37.0 8.9L34.9 9.1L36.1 9.2L35.1 9.3L35.4 9.6L34.7 10.0L35.5 10.3L34.5 10.3L35.4 11.0L33.5 11.4L34.8 12.2L33.3 11.7L34.0 12.0L33.1 12.3L34.7 12.4L32.4 12.8L30.6 13.9Z',
    'South America': 'M14.1 18.5L11.6 16.7L9.1 11.7L9.8 10.6L9.2 10.4L9.7 8.9L11.1 7.3L10.9 4.9L11.2 5.3L11.8 3.9L13.6 3.0L13.6 4.7L14.4 3.1L15.3 4.0L18.3 3.9L17.7 4.2L18.7 4.5L18.4 5.0L19.5 5.2L19.7 6.1L21.9 6.4L21.7 8.2L22.5 8.2L23.2 7.1L23.9 8.7L22.6 10.1L23.4 9.8L24.0 10.6L25.1 9.6L26.3 10.0L26.3 11.0L26.9 10.5L28.6 10.7L30.8 12.1L30.9 13.5L29.1 15.7L28.1 20.4L24.4 22.1L24.4 23.7L23.5 25.0L22.9 25.5L23.6 24.7L23.2 24.5L21.9 26.8L20.1 26.7L20.0 25.7L19.8 26.6L20.7 28.0L19.9 28.7L18.0 28.9L18.0 29.9L16.7 29.9L17.4 30.9L16.8 30.8L16.5 32.0L15.5 32.6L16.4 33.5L15.4 34.6L15.0 34.4L14.6 35.4L15.2 35.7L14.0 35.9L13.8 36.5L13.3 36.3L13.8 35.9L13.2 36.1L13.3 36.3L12.9 36.1L13.1 36.2L13.0 36.0L13.7 35.8L13.1 35.8L13.2 35.9L13.0 36.0L13.0 36.1L12.8 36.1L13.1 35.8L12.7 35.6L13.2 35.8L13.3 35.5L12.7 35.6L12.7 34.8L12.2 34.6L12.7 34.4L12.2 33.5L12.9 33.5L11.7 32.9L12.2 32.4L12.7 32.8L13.2 31.8L12.7 28.2L13.7 25.8L14.4 20.1L14.1 18.5Z',
    'Oceania': 'M34.8 29.5L32.4 32.6L30.7 32.2L33.9 29.1L34.8 29.5ZM11.8 24.0L5.5 26.0L4.0 25.6L4.3 24.1L3.0 20.9L3.4 21.1L3.2 20.5L3.6 21.0L3.1 19.9L3.4 18.5L3.6 18.8L4.9 17.7L7.1 17.1L8.1 15.3L8.4 16.0L8.4 15.2L9.1 15.3L8.8 14.8L9.3 14.8L9.7 13.9L10.4 13.9L10.7 14.8L11.6 14.6L12.1 13.0L13.2 12.9L12.8 12.3L14.9 13.1L15.2 12.7L14.6 14.5L17.2 16.0L18.3 12.0L18.9 14.2L19.7 14.5L20.2 16.8L21.5 17.5L23.8 20.8L23.7 23.7L22.1 27.4L20.3 28.3L19.5 27.6L18.8 28.1L17.7 27.9L16.8 27.2L16.6 26.2L16.0 26.3L16.0 25.4L15.3 26.1L15.8 24.5L14.9 25.9L13.7 24.3L11.8 24.0ZM17.6 7.4L20.9 9.4L20.7 10.2L22.5 12.0L21.0 11.7L19.3 10.2L18.1 10.6L18.7 10.9L18.3 11.3L17.5 11.1L17.6 7.4Z'
  };
  var CONT_AR = {'Africa': 'أفريقيا', 'Asia': 'آسيا', 'Europe': 'أوروبا', 'North America': 'أمريكا الشمالية', 'South America': 'أمريكا الجنوبية', 'Oceania': 'أوقيانوسيا'};

  // أزرار القارات (أيقونات): نفس خانات المقارنة
  function buildRegionButtons() {
    var bar = document.getElementById('regionbar');
    var box = document.getElementById('rbtns');
    var regions = D.regions || [];
    if (!regions.length) { bar.style.display = 'none'; return; }
    regions.forEach(function (r) {
      if (!CONT_ICONS[r.name]) { return; }   // قارات بس — مفيش أقاليم ولا تجميعات
      var b = document.createElement('button');
      b.type = 'button';
      b.className = 'cont';
      b.setAttribute('data-name', r.name);
      b.title = CONT_AR[r.name] || r.name;
      b.setAttribute('aria-label', CONT_AR[r.name] || r.name);
      b.innerHTML = '<svg viewBox="0 0 40 40" width="28" height="28" aria-hidden="true"><path d="' + CONT_ICONS[r.name] + '" fill="currentColor"/></svg>';
      b.addEventListener('click', function () {
        toggleSlot({ key: 'r:' + r.name, label: r.name, kind: 'region', data: r });
      });
      box.appendChild(b);
    });
  }

  var geoData = null;
  var geoPromise = window.WORLD_GEO
    ? Promise.resolve(window.WORLD_GEO)
    : fetch(BASE + '/vendor/world.json').then(function (r) { return r.json(); });

  geoPromise
    .then(function (geo) {
      geoData = geo;
      echarts.registerMap('world', geo);
      buildLabelAnchors(geo);
      if (option) {              // البيانات وصلت قبل ملف الخريطة
        chart.setOption(option);
        mapReady = true;
        fillPicker(geo);
        syncMapSel();
      }
    })
    .catch(function () {
      mapEl.innerHTML = '<div style="padding:24px;color:#ef476f;font-weight:800">تعذر تحميل ملف الخريطة المحلي (vendor/world.json).</div>';
      fillPicker(null);
    });

  // شريط السنين: أول سنة = أول سنة في البيانات، وآخر سنة = سنة التوقع
  function initTimeline() {
    var r = document.getElementById('tl-range');
    if (r) { r.min = String(tl.min); r.max = String(FCEND); r.value = String(tl.year); }
    tlPaint();
  }

  // ------------------------------------------------------------------
  // جسر المكوّن: التزامن مع قائمة الدول والقارات في Streamlit
  // الخريطة بتستقبل الاختيار في كل render، وبتبعت اللي المستخدم بيعمله
  // على الخريطة (ضغطة دولة / ضغطة مطوّلة / أيقونة قارة) عشان القائمة تتحدّث.
  // ------------------------------------------------------------------
  function send(type, data) {
    var m = { isStreamlitMessage: true, type: type };
    for (var k in data) { if (Object.prototype.hasOwnProperty.call(data, k)) { m[k] = data[k]; } }
    window.parent.postMessage(m, '*');
  }

  // عناصر موجودة في القائمة ومش ليها تمثيل على الخريطة (زي World) بنحتفظ
  // بيها ونرجّعها زي ما هي، وإلا الضغطة على الخريطة كانت هتشيلها من القائمة
  var extras = [];

  function currentSel() {
    return slots.map(function (s) { return { key: s.key, label: s.label, kind: s.kind }; }).concat(extras);
  }

  function selSig(list) {
    return (list || []).map(function (s) { return s.key; }).slice().sort().join('|');
  }

  function entryFor(it) {
    if (!it) { return null; }
    if (it.kind === 'region') {
      var d = null;
      (D.regions || []).forEach(function (r) { if (r.name === it.label) { d = r; } });
      return d ? { key: 'r:' + it.label, label: it.label, kind: 'region', data: d } : null;
    }
    var c = byName[it.label];
    return c ? { key: 'c:' + c.name, label: c.name, kind: 'country', data: c } : null;
  }

  // الاختيار الجاي من Streamlit هو الحقيقة: بنعيد بناء الخانات منه
  function applySelection(list) {
    var next = [], ex = [];
    (list || []).forEach(function (it) {
      var e = entryFor(it);
      if (e) { next.push(e); }
      else if (it && it.label) { ex.push({ key: it.key || ('c:' + it.label), label: it.label, kind: it.kind || 'country' }); }
    });
    extras = ex;
    if (selSig(next) === selSig(slots)) { return false; }
    slots = next;
    renderSlots();
    setMsg('', false);
    drawCompare();
    if (mapReady) { syncMapSel(); }
    return true;
  }

  function pushUp() { send('streamlit:setComponentValue', { value: { selection: currentSel() }, dataType: 'json' }); }

  function dataSig(d) {
    if (!d) { return ''; }
    return [d.T, d.fcEnd, d.lastYear, d.methodLabel].join('|');
  }

  var booted = false, curSig = '';

  function boot(data, sel) {
    D = data;
    T = D.T; LAST = D.lastYear; FCEND = D.fcEnd || D.T;
    indexCountries();
    updateMaxVal();
    tl.year = LAST; tl.min = LAST; tl.max = FCEND;
    D.countries.forEach(function (c) {
      if (c.hist.length && c.hist[0][0] < tl.min) { tl.min = c.hist[0][0]; }
    });
    document.getElementById('m-fc').textContent = 'التوقع ' + T;
    document.getElementById('kl-now').textContent = 'الاستهلاك الآن — ' + LAST + ' (TWh)';
    document.getElementById('kl-fc').textContent = 'التوقع — ' + T + ' (TWh)';
    option = buildOption();
    buildRegionButtons();
    renderTable(null);   // مفيش دولة مختارة لسه، فجدول البيانات مخفي
    applySelection(sel);
    renderSlots();
    setMsg('', false);
    drawCompare();
    initTimeline();
    if (geoData) {         // ملف الخريطة وصل قبل البيانات
      chart.setOption(option);
      mapReady = true;
      fillPicker(geoData);
      if (mapReady) { syncMapSel(); }
    }
  }

  window.addEventListener('message', function (e) {
    if (!e.data || e.data.type !== 'streamlit:render') { return; }
    var a = e.data.args || {};
    if (!booted) {
      booted = true;
      curSig = dataSig(a.data);
      boot(a.data, a.selection || []);
    } else if (dataSig(a.data) !== curSig) {
      // سنة العرض أو طريقة التنبؤ اتغيّرت: إعادة تحميل بترجّع البيانات الجديدة
      // من غير ما نلمس منطق الرسم (نفس اللي كان بيحصل لما الصفحة تتبني من جديد)
      location.reload();
      return;
    } else if (applySelection(a.selection || [])) {
      pushUp();          // نرجّع الاختيار عشان قيمة المكوّن تطابق اللي معروض
    }
    send('streamlit:setFrameHeight', { height: a.height || 1150 });
  });

  send('streamlit:componentReady', { apiVersion: 1 });

  // ---- وضع الـiframe (components.html): البيانات محقونة في الصفحة ----
  if (window.CHART_DATA && !booted) {
    booted = true;
    curSig = dataSig(window.CHART_DATA);
    boot(window.CHART_DATA, window.CHART_DATA.selection || []);
    send('streamlit:setFrameHeight', { height: 1150 });
  }

  window.addEventListener('resize', function () {
    chart.resize();
    if (chart3d) { chart3d.resize(); }
    if (chartGlobe) { chartGlobe.resize(); }
    pchart.resize();
    cchart.resize();
  });
  // تاب مش ظاهر عند التحميل بيبقى مقاسه صفر، فلما يظهر بنعيد القياس
  if (window.ResizeObserver) {
    var ro = new ResizeObserver(function () {
      chart.resize();
      if (chart3d) { chart3d.resize(); }
      if (chartGlobe) { chartGlobe.resize(); }
      pchart.resize();
      cchart.resize();
    });
    ro.observe(root);
    ro.observe(document.getElementById('pchart'));
    ro.observe(document.getElementById('panel'));
    ro.observe(document.getElementById('cchart'));
  }
})();
