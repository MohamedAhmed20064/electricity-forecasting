/* نطاق الثقة حوالين توقع مصر */
(function () {
  var D = window.CHART_DATA;
  var LAST = D.lastYear, T = D.T, FCEND = D.fcEnd || D.T;
  var hist = D.hist, fc = D.fc, lo = D.lo, hi = D.hi;

  var root = document.getElementById('app');
  root.innerHTML = [
    '<div class="hdr">',
    '  <div><p class="sub">الخط المتقطع توقع، والشريط حواليه مجال 95% مبني على خطأ الاختبار الخلفي، ' + (LAST + 1) + ' لـ ' + FCEND + '</p></div>',
    '  <div class="btns"><button id="band-toggle" class="on">إظهار النطاق</button></div>',
    '</div>',
    '<div id="bandchart" style="flex:1;min-height:220px"></div>',
    '<div class="stats">',
    '  <div class="kpi"><span>الطريقة</span><b style="font-size:14px">' + D.method + '</b></div>',
    '  <div class="kpi"><span>الخطأ المعياري (لوغاريتمي)</span><b>' + (100 * D.sigma).toFixed(1) + '%</b></div>',
    '  <div class="kpi"><span>sMAPE — آخر ' + D.testYears + ' سنوات</span><b>' + (D.smape === null ? '—' : '\u2066' + D.smape.toFixed(1) + '%' + '\u2069') + '</b></div>',
    '  <div class="kpi"><span>آخر قيمة فعلية — ' + LAST + ' (TWh)</span><b>' + num(D.lastActual) + '</b></div>',
    '  <div class="kpi"><span>التوقع — ' + T + ' (TWh)</span><b class="up">' + num(D.finalFc) + '</b></div>',
    '  <div class="kpi"><span>النطاق — ' + T + ' (TWh)</span><b>' + num(D.finalLo) + ' – ' + num(D.finalHi) + '</b></div>',
    '</div>',
    '<div id="bnote"></div>'
  ].join('');

  function fmt(v) {
    if (v === null || v === undefined || isNaN(v)) { return '—'; }
    return v.toLocaleString('en-US', { maximumFractionDigits: 1 }) + ' TWh';
  }
  function num(v) {
    if (v === null || v === undefined || isNaN(v)) { return '—'; }
    return v.toLocaleString('en-US', { maximumFractionDigits: 1 });
  }

  var chart = echarts.init(document.getElementById('bandchart'), null, { renderer: 'canvas' });
  var years = hist.map(function (p) { return p[0]; }).concat(fc.map(function (p) { return p[0]; }));
  var loMap = {}, hiMap = {}, fcMap = {}, histMap = {};
  lo.forEach(function (p) { loMap[p[0]] = p[1]; });
  hi.forEach(function (p) { hiMap[p[0]] = p[1]; });
  fc.forEach(function (p) { fcMap[p[0]] = p[1]; });
  hist.forEach(function (p) { histMap[p[0]] = p[1]; });

  var nHist = hist.length;
  var loSeries = [], bandSeries = [], histSeries = [], fcSeries = [];
  years.forEach(function (y, i) {
    if (i < nHist - 1) {
      loSeries.push(null); bandSeries.push(null); fcSeries.push(null); histSeries.push(histMap[y]);
    } else if (i === nHist - 1) {
      loSeries.push(null); bandSeries.push(null);
      histSeries.push(histMap[y]);
      fcSeries.push(histMap[y]);
    } else {
      histSeries.push(null);
      fcSeries.push(fcMap[y]);
      loSeries.push(loMap[y]);
      bandSeries.push(+(hiMap[y] - loMap[y]).toFixed(3));
    }
  });

  var showBand = true;

  var option = {
    backgroundColor: 'transparent',
    grid: { left: 62, right: 30, top: 46, bottom: 34 },
    legend: {
      data: ['الفعلي', 'التوقع', 'نطاق 95%'],
      textStyle: { color: '#ffffff', fontWeight: 'bold', fontFamily: 'Cairo, Tahoma, sans-serif', fontSize: 12 },
      top: 2, left: 'center', icon: 'roundRect', itemWidth: 16, itemHeight: 9
    },
    tooltip: {
      trigger: 'axis',
      backgroundColor: 'rgba(3,12,32,0.95)',
      borderColor: '#00d4ff',
      textStyle: { color: '#fff', fontFamily: 'Cairo, Tahoma, sans-serif', fontSize: 12.5 },
      formatter: function (ps) {
        if (!ps.length) { return ''; }
        var y = ps[0].axisValue;
        var out = '<b style="font-size:14px">' + y + '</b><br/>';
        if (histMap[y] !== undefined) {
          out += 'الفعلي: <b>' + fmt(histMap[y]) + '</b>';
        } else if (fcMap[y] !== undefined) {
          out += 'التوقع: <b>' + fmt(fcMap[y]) + '</b><br/>';
          out += 'المجال: ' + fmt(loMap[y]) + ' → ' + fmt(hiMap[y]);
        }
        return out;
      }
    },
    xAxis: {
      type: 'category',
      data: years,
      boundaryGap: false,
      axisLabel: { color: '#cfe9ff', fontSize: 11, interval: 1 },
      axisLine: { lineStyle: { color: 'rgba(0,212,255,0.35)' } },
      splitLine: { show: false }
    },
    yAxis: {
      type: 'value',
      scale: true,
      name: 'TWh',
      nameTextStyle: { color: '#cfe9ff', fontSize: 11, fontFamily: 'Cairo, Tahoma, sans-serif' },
      axisLabel: { color: '#cfe9ff', fontSize: 11 },
      splitLine: { lineStyle: { color: 'rgba(255,255,255,0.08)' } }
    },
    series: [
      {
        name: 'قاعدة', type: 'line', stack: 'band', data: loSeries, symbol: 'none',
        lineStyle: { opacity: 0 }, silent: true, tooltip: { show: false }, animation: false
      },
      {
        name: 'نطاق 95%', type: 'line', stack: 'band', data: bandSeries, symbol: 'none',
        lineStyle: { opacity: 0 }, silent: true,
        areaStyle: { color: 'rgba(0,212,255,0.22)', borderColor: 'rgba(0,212,255,0.5)' },
        tooltip: { show: false }
      },
      {
        name: 'الفعلي', type: 'line', data: histSeries, smooth: true, symbol: 'none',
        lineStyle: { width: 3, color: '#00d4ff' },
        areaStyle: { color: 'rgba(0,212,255,0.10)' }
      },
      {
        name: 'التوقع', type: 'line', data: fcSeries, smooth: true, symbol: 'circle', symbolSize: 5,
        lineStyle: { width: 3, color: '#ffd166', type: 'dashed' },
        itemStyle: { color: '#ffd166' },
        markLine: {
          silent: true, symbol: 'none',
          lineStyle: { color: 'rgba(255,255,255,0.5)', type: 'dotted' },
          label: {
            formatter: 'آخر سنة فعلية',
            color: '#ffffff', fontSize: 11, fontFamily: 'Cairo, Tahoma, sans-serif',
            position: 'insideEndTop', rotate: 0
          },
          data: [{ xAxis: String(LAST) }]
        },
        markPoint: {
          symbol: 'pin', symbolSize: 46,
          itemStyle: { color: '#ffd166' },
          label: { color: '#00121f', fontSize: 10, fontWeight: 'bold', formatter: function (p) { return Math.round(p.value); } },
          data: [{ type: 'max', name: 'أعلى توقع' }]
        }
      }
    ]
  };
  chart.setOption(option);

  document.getElementById('band-toggle').onclick = function () {
    showBand = !showBand;
    this.className = showBand ? 'on' : '';
    this.textContent = showBand ? 'إظهار النطاق' : 'إخفاء النطاق';
    chart.setOption({ series: [{}, { data: showBand ? bandSeries : bandSeries.map(function () { return null; }) }] });
  };

  document.getElementById('bnote').textContent = D.note;

  window.addEventListener('resize', function () { chart.resize(); });
  if (window.ResizeObserver) {
    new ResizeObserver(function () { chart.resize(); }).observe(root);
  }
})();
