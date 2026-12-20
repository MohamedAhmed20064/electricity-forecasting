# -*- coding: utf-8 -*-
"""خطوط ECharts المتحركة لداشبورد الكهرباء — ملف واحد تحطه جنب app.py.

    from echarts_lines import line_chart
    line_chart(years, actual=hist, forecast=fc, title="توقع الاستهلاك حتى 2035")

ليه اسم تاني غير echarts_components: المشروع عنده echarts_components.py أصلاً
(render_bar_race, render_world_map, ...) — الملف ده بيكمّله، مش بيحل محله.

الشكل:
    - الخط التاريخي (actual) : متصل، ثابت، بلون الشارت.
    - خط التوقّع (forecast)  : مختلف بالتصميم — شرطة متقطّعة، أو تدرّج + هالة.
    - خطوط المقارنة (extra)  : رفيعة باهتة منقّطة، ما بتلمعش.
    - النطاق (band)          : مساحة بين خطين (ثقة، أو فرق صدمة).

الحركة (anim) — كل شارت له حركة مختلفة، مش نفس الحاجة متكررة:
    "sweep" : ضوء بيعدي على خط التوقّع.
    "draw"  : الخط التاريخي بيترسم من الأول لآخر سنة (الجزء اللي عدّى بيضيء).
    "walk"  : مؤشر صغير بيمشي على الخط من غير ذيل.
    "pulse" : نبض عند آخر نقطة، والخط ساكن.
    "none"  : مفيش حركة خالص.

التكلفة: كل شارت متحرك = حلقة requestAnimationFrame واحدة شغالة طول ما هو في
الصفحة (ECharts بيرسم كل الحاجات المتحركة في نفس الحلقة). ٤-٦ شارتات على صفحة
واحدة = ٤-٦ حلقات، ده مقبول على لابتوب عادي. لو الصفحة بقت تقيلة: قلّل trail،
أو زوّد period، أو خلّي anim="none" على الشارتات اللي مش مهمة.

الملفات اللي جنبه (مرة واحدة، وبعدها كله offline):
    echarts.min.js       ~1MB   مكتبة ECharts 5.5.1
    echarts_fonts.css    ~380KB  IBM Plex Sans Arabic + Mono (base64)
لو أي واحد مش موجود، بيرجع لـCDN لوحده.
"""
from __future__ import annotations

import functools
import json
from pathlib import Path

try:  # عشان الملف يتقرأ ويتجرّب من غير streamlit
    import streamlit as st
    import streamlit.components.v1 as components
except Exception:  # pragma: no cover
    st = None
    components = None

_HERE = Path(__file__).resolve().parent
_JS_LOCAL = _HERE / "echarts.min.js"
_FONTS_LOCAL = _HERE / "echarts_fonts.css"
_CDN = "https://cdn.jsdelivr.net/npm/echarts@5.5.1/dist/echarts.min.js"

FONT_AR = '"IBM Plex Sans Arabic","Noto Sans Arabic",system-ui,sans-serif'
FONT_MONO = '"IBM Plex Mono","Roboto Mono",ui-monospace,monospace'

INK = "#f2f7ff"
INK_2 = "#c9d8ee"
MUTED = "#8fa4c6"
CARD_BG = "#0a1428"
GRID_LINE = "rgba(255,255,255,.05)"
AXIS_LINE = "rgba(255,255,255,.12)"

_EXTRA_INKS = ["#8fa4c6", "#6f83a6", "#a3b1c9", "#7d90b0"]

# الهويات. كل واحدة لون + شكل نقطة + إيقاع حركة مختلف.
THEMES = {
    "green": {   # الاستهلاك والتوقّع
        "actual": "#5fd8ff", "forecast": "#57c785", "fill": "87,199,133",
        "sweep": "#d6ffe8", "symbol": "circle", "period": 9, "trail": 0.30,
    },
    "cyan": {    # سلسلة تاريخية، جانبها جداول زرقا
        "actual": "#a8c4e8", "forecast": "#5fd8ff", "fill": "95,216,255",
        "sweep": "#e8fbff", "symbol": "diamond", "period": 11, "trail": 0.26,
    },
    "amber": {   # تحذيرات وسيناريوهات الذروة
        "actual": "#a9b8d4", "forecast": "#d9a05b", "fill": "217,160,91",
        "sweep": "#fff0d8", "symbol": "square", "period": 8, "trail": 0.34,
    },
    "violet": {  # مقارنة ودقة
        "actual": "#b7b3d8", "forecast": "#a78bfa", "fill": "167,139,250",
        "sweep": "#f0e9ff", "symbol": "triangle", "period": 12, "trail": 0.22,
    },
    "rose": {    # مخاطر وفروق
        "actual": "#c3b1c0", "forecast": "#f0789b", "fill": "240,120,155",
        "sweep": "#ffe6ee", "symbol": "circle", "period": 10, "trail": 0.28,
    },
}

ANIMS = ("sweep", "draw", "walk", "pulse", "none")

_TONES = {
    "up": "#57c785", "down": "#ef476f", "warn": "#f0a04b", "info": "#5fd8ff",
}


def theme_of(theme):
    """اسم ثيمة أو dict — بيرجع dict كامل."""
    if isinstance(theme, dict):
        base = dict(THEMES["green"])
        base.update(theme)
        return base
    if theme not in THEMES:
        raise ValueError(f"theme لازم يكون واحد من {tuple(THEMES)} أو dict")
    return dict(THEMES[theme])


def _rgba(colour, alpha):
    if "," in colour:                       # "87,199,133" جاهزة
        return f"rgba({colour},{alpha})"
    h = colour.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return f"rgba({r},{g},{b},{alpha})"


def _num(values):
    """numpy/pandas → float عادي، عشان json.dumps ما يقعش."""
    out = []
    for v in values:
        try:
            f = float(v)
        except (TypeError, ValueError):
            out.append(None)
            continue
        # NaN أو ±Infinity → None: قيمة واحدة لا نهائية بتخلّي ECharts يحسب
        # مدى محور لا نهائي ويرسم صندوق فاضي من غير محاور ولا خطوط.
        out.append(None if (f != f or f == float("inf") or f == float("-inf")) else f)
    return out


def _js_tag():
    """echarts من الملف اللي جنب الموديل، وإلا من CDN."""
    if _JS_LOCAL.exists():
        return "<script>" + _JS_LOCAL.read_text(encoding="utf-8") + "</script>"
    return f'<script src="{_CDN}"></script>'


@functools.lru_cache(maxsize=1)
def _font_css():
    """IBM Plex محلي (base64 جوه الملف) — من غير نت. لو مش موجود، Google Fonts."""
    if _FONTS_LOCAL.exists():
        return "<style>" + _FONTS_LOCAL.read_text(encoding="utf-8") + "</style>"
    return ('<link rel="stylesheet" href="https://fonts.googleapis.com/css2'
            '?family=IBM+Plex+Sans+Arabic:wght@400;500;600;700'
            '&family=IBM+Plex+Mono:wght@400;500;600&display=swap">')


def _pad(values, start, total):
    """بيحط قيم التوقّع بعد آخر سنة فعلية، والباقي None."""
    out = [None] * total
    for i, v in enumerate(values):
        j = start + i
        if j >= total:
            break
        out[j] = v
    return out


def _base_line(name, data, colour, width, z, dashed=False):
    ls = {"width": width, "cap": "round", "join": "round", "color": colour}
    if dashed:
        ls["type"] = [7, 5]
    return {
        "name": name,
        "type": "line",
        "smooth": 0.25,
        "smoothMonotone": "x",
        "showSymbol": False,
        "symbolSize": 0,
        "z": z,
        "lineStyle": ls,
        "itemStyle": {"color": colour},
        "emphasis": {"focus": "series", "lineStyle": {"width": width + 0.6}},
        "data": data,
    }


def build_option(
    x,
    actual=None,
    forecast=None,
    extra=None,
    band=None,
    marks=None,
    *,
    actual_name="تاريخي",
    forecast_name="توقّع",
    actual_color=None,
    title="",
    subtitle="",
    y_label="",
    theme="green",
    anim="sweep",
    forecast_start=None,
    log=False,
    peak_mark=True,
    y_scale=None,
):
    """بيرجّع dict جاهز لـECharts. من غير streamlit، عشان تقدر تجربه لوحده."""
    if anim not in ANIMS:
        raise ValueError(f"anim لازم يكون واحد من {ANIMS}")

    th = theme_of(theme)
    xs = [str(v) for v in x]
    n = len(xs)
    actual = None if actual is None else _num(actual)
    forecast = None if forecast is None else _num(forecast)

    if forecast_start is None:
        forecast_start = len(actual) - 1 if actual else 0
    forecast_start = max(0, min(int(forecast_start), n - 1))

    # محور Y: لو كل القيم في شريحة ضيقة (زي ٥ سنين اختبار)، ما نبدأش من الصفر
    if y_scale is None:
        vals = [v for arr in (actual, forecast) for v in (arr or []) if v]
        vals += [v for _, d in ((e[0], e[1]) if not isinstance(e, dict) else (e.get("name"), e.get("data", []))
                                for e in (extra or [])) for v in (d or []) if v]
        vals = [v for v in vals if v and v > 0]
        y_scale = bool(vals) and (max(vals) / min(vals) < 1.55)

    moving = anim != "none"
    period = th["period"] * (1.35 if anim in ("sweep", "draw") else 1.0)
    trail = th["trail"]
    bead = 4.2 if anim == "sweep" else 6.5

    a_col = actual_color or (th["actual"] if forecast is not None else th["forecast"])
    series = []

    # ---------- الخط التاريخي ----------
    if actual is not None:
        if anim == "draw":
            # خط باهت تحت، والضوء بيرسم فوقه من الأول لآخر سنة
            base = _base_line(actual_name, actual, a_col, 2.2, 6)
            base["lineStyle"]["opacity"] = 0.22
            series.append(base)
        else:
            series.append(_base_line(actual_name, actual, a_col, 2.2, 6))

    # ---------- التوقّع ----------
    if forecast is not None:
        fc = _base_line(forecast_name, _pad(forecast, forecast_start, n),
                        th["forecast"], 2.2, 7,
                        dashed=(anim in ("sweep", "none")))
        if anim in ("draw", "walk"):
            fc["lineStyle"]["type"] = [5, 4]
        series.append(fc)

    # ---------- النطاق بين خطين ----------
    if band is not None:
        lo, hi = _num(band["lo"]), _num(band["hi"])
        lo = (lo + [None] * n)[:n]
        hi = (hi + [None] * n)[:n]
        low = [min(a, b) if a is not None and b is not None else None for a, b in zip(lo, hi)]
        diff = [b - a if a is not None and b is not None else None for a, b in zip(low, hi)]
        b_col = band.get("color", th["forecast"])
        series.append({
            "name": "_band_base", "type": "line", "stack": "bnd", "data": low,
            "lineStyle": {"opacity": 0}, "symbol": "none", "silent": True, "z": 1,
            "animation": False, "legendHoverLink": False,
        })
        series.append({
            "name": band.get("name", "النطاق"), "type": "line", "stack": "bnd", "data": diff,
            "lineStyle": {"opacity": 0}, "symbol": "none", "silent": True, "z": 1,
            "areaStyle": {"color": _rgba(b_col, 0.13), "origin": "start"},
            "itemStyle": {"color": _rgba(b_col, 0.45)},
            "animation": False,
        })

    # ---------- خطوط المقارنة ----------
    extra_rows = []
    for i, item in enumerate(extra or []):
        if isinstance(item, dict):
            name, data = item.get("name", "مقارنة"), item.get("data", [])
            colour = item.get("color") or _EXTRA_INKS[i % len(_EXTRA_INKS)]
        else:
            name, data = item[0], item[1]
            colour = _EXTRA_INKS[i % len(_EXTRA_INKS)]
        solid = bool(item.get("solid")) if isinstance(item, dict) else False
        # dash: خط توقع لكيان مختار — نفس وزن خط التوقع الأساسي، بلون الكيان
        dash = bool(item.get("dash")) if isinstance(item, dict) else False
        row = _base_line(str(name), _num(data), colour,
                         2.2 if (solid or dash) else 1.2, 5 if dash else 4, dashed=False)
        if dash:
            row["lineStyle"].update({"type": [6, 4], "opacity": 0.95})
        elif not solid:
            row["lineStyle"].update({"type": [1.5, 3.5], "opacity": 0.55})
        if anim == "draw" and not dash:
            # زي الخط الأساسي: باهت تحت، والضوء بيرسم فوقه
            row["lineStyle"]["opacity"] = 0.22
        # خط توقّع كيان مختار: بيظهر في التولتيب باسمه، بس من غير ما ياخد سطر
        # في الليجند — عشان الليجند ما يزحمش العنوان لما الكيانات تكتر.
        if isinstance(item, dict) and item.get("legend") is False:
            row["_noLegend"] = True
        extra_rows.append((str(name), row["data"], colour))
        series.append(row)

    # ---------- الحركة ----------
    # كل خط ظاهر على الشارت بياخد الحركة: الخط الأساسي، وكل خطوط المقارنة،
    # والتوقّع. كل واحد بضوء بيمشي على مساره، بفارق بسيط في الإيقاع عشان
    # ما يبقوش كلهم حاجة واحدة بتتحرك بالتوازي.
    if moving:
        if anim in ("sweep", "draw", "walk"):
            if anim == "walk":
                trail, bead = 0.02, 7.5
            paths = []
            if actual is not None:
                paths.append((actual, 0, a_col))
            for _nm, _d, _cl in extra_rows:
                paths.append((_d, 0, _cl))
            if forecast is not None:
                paths.append((forecast, forecast_start, th["forecast"]))
            for _i, (_p, _st, _cl) in enumerate(paths):
                coords = [[k, v] for k, v in enumerate(_pad(_p, _st, n)) if v is not None]
                if len(coords) < 2:
                    continue
                if anim == "draw":
                    _bc = th["forecast"] if _i == 0 else _cl
                else:
                    _bc = th["sweep"]
                light = {
                    "type": "lines",
                    "coordinateSystem": "cartesian2d",
                    "polyline": True,
                    "silent": True,
                    # 2 = طبقة لوحدها (مطلوبة للذيل)، 0 = الطبقة العادية (من غير شبح)
                    "zlevel": 2 if anim in ("sweep", "draw") else 0,
                    "z": 20,
                    "lineStyle": {"opacity": 0, "width": 1},
                    "effect": {
                        "show": True,
                        "period": period * (1 + 0.07 * _i),
                        "delay": int(_i * 240),
                        "trailLength": 1.0 if anim == "draw" else trail,
                        "symbol": "circle",
                        "symbolSize": bead,
                        "color": _bc,
                        "loop": True,
                    },
                    "data": [{"coords": coords}],
                }
                series.insert(_i, light)
        elif anim == "pulse":
            # نبضة على آخر نقطة في كل خط، مش على الخط الأساسي بس
            anchors = []
            if actual is not None:
                anchors.append([n - 1, actual[-1]])
            for _nm, _d, _cl in extra_rows:
                _pts2 = [(_k, _v) for _k, _v in enumerate(_d) if _v is not None]
                if _pts2:
                    anchors.append([_pts2[-1][0], _pts2[-1][1]])
            if forecast is not None:
                anchors = [[min(n - 1, forecast_start + len(forecast) - 1), forecast[-1]]]
            if anchors:
                series.append({
                    "type": "effectScatter",
                    "z": 15,
                    "symbol": th["symbol"],
                    "symbolSize": 9,
                    "rippleEffect": {"period": 3.4, "scale": 2.6, "brushType": "stroke"},
                    "itemStyle": {"color": CARD_BG, "borderColor": th["forecast"],
                                  "borderWidth": 2, "shadowColor": _rgba(th["sweep"], 0.5),
                                  "shadowBlur": 10},
                    "silent": True,
                    "data": anchors,
                })

    # ---------- علامة آخر نقطة ----------
    if peak_mark and forecast is not None and anim not in ("pulse",):
        series.append({
            "type": "scatter",
            "z": 12,
            "symbol": th["symbol"],
            "symbolSize": 7,
            "itemStyle": {"color": CARD_BG, "borderColor": th["forecast"],
                          "borderWidth": 2, "shadowColor": _rgba(th["fill"], 0.65),
                          "shadowBlur": 10},
            "silent": True,
            "data": [[min(n - 1, forecast_start + len(forecast) - 1), forecast[-1]]],
        })

    # ---------- الأحداث على الخط ----------
    # ---------- الأحداث على الخط ----------
    # مواضع اللافتات بتتحسب في المتصفح (شوف _LAYOUT_JS) على البكسل الحقيقي،
    # لأن نطاق المحور وارتفاع منطقة الرسم بيحددهم ECharts نفسه. هنا بنجهّز
    # البيانات بس: كيان كل علامة، سنتها، قيمتها، نصها، نبرتها، ولون صاحبها.
    _mark_payload = []
    if marks:
        for _i, _s in enumerate(series):
            _s.setdefault("id", "s%d" % _i)
        _hosts = {}
        for _i, _s in enumerate(series):
            if _s.get("type") == "line" and _s.get("data"):
                _hosts.setdefault(_s.get("name"), _i)
        _first_host = next((i for i, s2 in enumerate(series)
                            if s2.get("type") == "line" and s2.get("data")), None)
        for mk in marks:
            _si = _hosts.get(mk.get("series"), _first_host)
            if _si is None:
                continue
            _xi = next((k for k, xv in enumerate(xs) if xv == str(mk["x"])), None)
            if _xi is None:
                continue
            _tone = _TONES.get(mk.get("tone", "info"), _TONES["info"])
            _mark_payload.append({
                "s": _si, "xi": _xi, "y": mk["y"],
                "label": mk.get("label", ""),
                "tone": _tone,
                "owner": mk.get("color") or _tone,
                "pri": int(mk.get("pri", 0)),
                "leader": bool(mk.get("leader", True)),
            })

    _names = [s.get("name") or "" for s in series
              if s.get("name") and not s["name"].startswith("_") and not s.get("_noLegend")]
    _opt = {
        "backgroundColor": "transparent",
        "animation": True,
        "animationDuration": 700,
        "animationEasing": "cubicOut",
        "textStyle": {"fontFamily": FONT_AR, "color": INK_2},
        "title": {
            "text": title,
            "subtext": subtitle,
            "left": "right",
            "top": 2,
            "itemGap": 6,
            "textStyle": {"color": INK, "fontSize": 14.5, "fontWeight": 600, "fontFamily": FONT_AR},
            "subtextStyle": {"color": "#7f93b5", "fontSize": 11.5, "fontFamily": FONT_AR},
        },
        "legend": {
            "top": 10 if title else 4,
            "left": 0,
            "width": "62%",
            "data": _names,
            "itemWidth": 13,
            "itemHeight": 3,
            "itemGap": 9,
            "icon": "roundRect",
            "textStyle": {"color": "#9fb3d4", "fontSize": 10.5, "fontFamily": FONT_AR},
            "inactiveColor": "#4a5a75",
        },
        "grid": {"left": 14, "right": 56, "top": 96, "bottom": 26, "containLabel": True},
        "tooltip": {
            "trigger": "axis",
            "backgroundColor": "rgba(6,13,26,.94)",
            "borderColor": "rgba(255,255,255,.12)",
            "textStyle": {"color": "#eaf2ff", "fontSize": 12, "fontFamily": FONT_AR},
            "axisPointer": {"type": "line", "lineStyle": {"color": "rgba(255,255,255,.18)"}},
        },
        "xAxis": {
            "type": "category",
            "data": xs,
            "boundaryGap": False,
            "axisLine": {"lineStyle": {"color": AXIS_LINE}},
            "axisTick": {"show": False},
            "axisLabel": {"color": MUTED, "fontSize": 11, "fontFamily": FONT_MONO, "margin": 10},
            "splitLine": {"show": False},
        },
        "yAxis": {
            "type": "log" if log else "value",
            "scale": bool(y_scale) and not log,
            "name": y_label,
            "nameLocation": "end",
            "nameGap": 12,
            "nameTextStyle": {"color": MUTED, "fontSize": 11, "fontFamily": FONT_AR, "align": "left"},
            "axisLine": {"show": False},
            "axisTick": {"show": False},
            "axisLabel": {"color": MUTED, "fontSize": 11, "fontFamily": FONT_MONO, "margin": 10},
            "splitLine": {"lineStyle": {"color": GRID_LINE}},
        },
        "series": series,
        "__marks": _mark_payload,
    }
    # على شارت مقارنة عليه لافتات: سقف المحور بيتوسّع شوية عشان خط الكيان
    # الأعلى يبقى تحته مساحة للافتته. الكيان الواحد ما بيتغيّرش.
    if _mark_payload and extra and not log and not y_scale:
        _vals = [v for v in (list(actual or []) + list(forecast or [])) if v is not None]
        for _it in (extra or []):
            _vals += [v for v in (_it.get("data", []) if isinstance(_it, dict) else _it[1]) if v is not None]
        if _vals:
            _mx2 = max(_vals) * 1.14
            _opt["yAxis"]["max"] = -(-_mx2 // 25) * 25      # سقف مدوّر، مش 1,091.2
    return _opt


_LAYOUT_JS = """function _rgbaHex(h, a){
  h = String(h || '#5fd8ff').replace('#','');
  if(h.length === 3){ h = h[0]+h[0]+h[1]+h[1]+h[2]+h[2]; }
  var r = parseInt(h.slice(0,2),16), g = parseInt(h.slice(2,4),16), b = parseInt(h.slice(4,6),16);
  return 'rgba('+r+','+g+','+b+','+a+')';
}
function layoutMarks(){
  try { _layoutMarks(); } catch (e) { /* أي عطل هنا ما يكسرش الرسم نفسه */ }
}
function _layoutMarks(){
  if(!MARKS.length || !opt.series) return;
  var gridM = ch.getModel().getComponent('grid', 0);
  if(!gridM || !gridM.coordinateSystem) return;
  var rect = gridM.coordinateSystem.getRect();
  var yax  = ch.getModel().getComponent('yAxis', 0).axis;
  var ext  = yax.scale.getExtent();
  var n    = (opt.xAxis && opt.xAxis.data ? opt.xAxis.data.length : 0) || 1;
  var step = n > 1 ? rect.width/(n-1) : rect.width;
  var span = (ext[1]-ext[0]) || 1;
  function ypx(v){ return rect.y + rect.height - (v-ext[0])/span*rect.height; }
  function xpx(i){ return rect.x + i*step; }
  function invY(px){ return ext[0] + (rect.y + rect.height - px)/rect.height*span; }
  var cv = document.createElement('canvas').getContext('2d');
  cv.font = '600 11.5px "IBM Plex Sans Arabic",system-ui,sans-serif';
  var LH = 26, STEP = 30, GAP = 8;
  var polys = opt.series.map(function(se){
    if(se.type !== 'line' || !se.data) return null;
    return se.data.map(function(v,i){
      return (v === null || v === undefined || isNaN(v)) ? null : [xpx(i), ypx(Number(v))];
    });
  });
  function hits(si, x0, x1, b0, b1){
    var p = polys[si]; if(!p) return false;
    for(var i=0;i<p.length-1;i++){
      var a=p[i], b=p[i+1]; if(!a||!b) continue;
      if(Math.max(a[0],b[0]) < x0-3 || Math.min(a[0],b[0]) > x1+3) continue;
      for(var t=0;t<1.0001;t+=0.07){
        var xx=a[0]+(b[0]-a[0])*t, yy=a[1]+(b[1]-a[1])*t;
        if(xx>=x0-3 && xx<=x1+3 && yy>=b0-3 && yy<=b1+3) return true;
      }
    }
    return false;
  }
  var boxes = [], placed = [];
  // الأهمية الأول: لو المساحة ضاقت، اللي بيتشال هو الأقل أهمية مش أي لافتة
  var order = MARKS.map(function(m,i){ return i; }).sort(function(a,b){
    return (MARKS[a].pri - MARKS[b].pri) || (MARKS[a].xi - MARKS[b].xi);
  });
  // اللافتة لازم تفضل لصيقة بخطها: فوق النقطة بمسافة 9-61px، وبعدها تحت النقطة
  // بنفس المدى (لو الخط قريب من سقف الرسم)، وبعدها إزاحة أفقية على نفس الخط.
  // مش طيران لأي مكان فاضي في الشارت — ولو مفيش مكان لصيق بتتشال.
  var CAND = [];
  for(var _n = 8; _n <= 62; _n += 6) CAND.push({nudge: _n, dir: 1});
  for(var _n2 = 8; _n2 <= 62; _n2 += 6) CAND.push({nudge: _n2, dir: -1});
  var OFFS = [0, 42, -42];                 // وصلة قصيرة بس: مفيش طيران أفقي
  order.forEach(function(k){
    var m = MARKS[k], py = ypx(Number(m.y)), pxc = xpx(m.xi);
    if(!m.label){ placed[k] = {dx: 0, band: null, py: py, ci: m.xi}; return; }
    var w = cv.measureText(m.label).width + 22;
    var best = null;
    for(var ci1=0; ci1<CAND.length; ci1++){
      var cd = CAND[ci1], nudge = cd.nudge;
      for(var oi=0; oi<OFFS.length; oi++){
        var dx = OFFS[oi], cx = pxc + dx;
        var x0 = cx - w/2, x1 = cx + w/2;
        if(x0 < rect.x + 2 || x1 > rect.x + rect.width - 2) continue;
        var b0, b1;
        if(cd.dir === 1){ b1 = py - nudge; b0 = b1 - LH; }
        else { b0 = py + nudge; b1 = b0 + LH; }
        if(b0 < rect.y + 2 || b1 > rect.y + rect.height - 2) continue;
        var ci = Math.round((cx - rect.x)/step);
        ci = Math.max(0, Math.min(n - 1, ci));
        var own = (polys[m.s] && polys[m.s][ci]) ? polys[m.s][ci][1] : py;
        var gap = cd.dir === 1 ? (own - b1) : (b0 - own);   // قد إيه اللافتة جنب خطها
        if(gap < 5 || gap > 52) continue;
        var bad = false;
        for(var si=0; si<polys.length && !bad; si++) bad = hits(si, x0, x1, b0, b1);
        for(var q=0; q<boxes.length && !bad; q++){
          var B = boxes[q];
          if(x0 < B[2]+GAP && B[0] < x1+GAP && b0 < B[3]+GAP && B[1] < b1+GAP) bad = true;
        }
        if(bad) continue;
        var cost = Math.abs(dx)*1.2 + nudge + (cd.dir === 1 ? 0 : 18);
        if(!best || cost < best.cost) best = {dx: dx, b0: b0, b1: b1, cost: cost, ci: ci,
                                              side: cd.dir === 1 ? 'top' : 'bottom'};
      }
    }
    // مفيش مكان من غير تصادم: اللافتة بتتشال، بس نقطة الحدث بتفضل على الخط
    if(!best){ placed[k] = {dx: 0, band: null, py: py, ci: m.xi, bare: true}; return; }
    boxes.push([pxc + best.dx - w/2, best.b0, pxc + best.dx + w/2, best.b1]);
    placed[k] = {dx: best.dx, band: {b0: best.b0, b1: best.b1, side: best.side},
                 py: py, ci: best.ci};
  });
  var groups = {};
  MARKS.forEach(function(m,k){
    var P = placed[k];
    if(P === null) return;
    var g = groups[m.s] || (groups[m.s] = {segs: [], pts: [], owner: m.owner});
    var yr = String(opt.xAxis.data[m.xi]);
    var side = (P.band && P.band.side) ? P.band.side : 'top';
    if(m.leader !== false && P.band && !P.bare){
      // وصلة قصيرة من النقطة للافتة، مايلة لو اللافتة اتزحزحت أفقياً
      var xr = String(opt.xAxis.data[P.ci]);
      var edge = side === 'top' ? P.band.b1 - 3 : P.band.b1 + 3;
      g.segs.push([{xAxis: yr, yAxis: Number(m.y)},
                   {xAxis: xr, yAxis: invY(edge)}]);
    }
    var dist = 9;
    if(P.band) dist = side === 'top' ? Math.max(9, P.py - P.band.b1)
                                     : Math.max(9, P.band.b0 - P.py);
    g.pts.push({
      coord: [yr, Number(m.y)],
      itemStyle: {color: '#070d1c', borderColor: m.owner, borderWidth: 2,
                  shadowColor: _rgbaHex(m.owner, .6), shadowBlur: 8},
      label: {
        show: !!m.label && !P.bare, formatter: m.label || '',
        position: side,
        offset: [Math.round(P.dx), 0],
        distance: Math.round(dist),
        color: m.tone, fontSize: 11.5, fontWeight: 600,
        fontFamily: '"IBM Plex Sans Arabic",system-ui,sans-serif',
        backgroundColor: 'rgba(6,13,26,.96)',
        borderColor: m.owner, borderWidth: 1, borderRadius: 7, padding: [5, 9]
      }
    });
  });
  var upd = [];
  Object.keys(groups).forEach(function(si){
    var g = groups[si], se = opt.series[si];
    upd.push({
      id: (se && se.id) ? se.id : ('s' + si),
      markLine: {silent: true, animation: false, symbol: 'none',
                 lineStyle: {color: _rgbaHex(g.owner, .55), width: 1, type: [2,4]},
                 label: {show: false}, data: g.segs},
      markPoint: {silent: true, animation: false, symbol: 'circle', symbolSize: 9, data: g.pts}
    });
  });
  ch.setOption({series: upd});
}
layoutMarks();
if(document.fonts && document.fonts.ready && document.fonts.ready.then){
  document.fonts.ready.then(function(){ layoutMarks(); });
}
"""


_TEMPLATE = """<!doctype html><html dir="rtl" lang="ar"><head><meta charset="utf-8">
{fonts}
<style>
  html,body{{margin:0;padding:0;background:transparent;overflow:hidden}}
  #c{{width:100%;height:{height}px}}
  .sbx-line{{
    width:100%;height:{height}px;box-sizing:border-box;border-radius:14px;
    border:1px solid rgba(255,255,255,.09);
    background:linear-gradient(180deg,rgba(17,29,56,.95),rgba(9,17,36,.95));
    box-shadow:0 24px 60px -46px #000,inset 0 1px 0 rgba(255,255,255,.05);
    padding:14px 16px 4px;
  }}
</style></head><body>
<div class="sbx-line"><div id="c" style="height:calc(100% - 4px)"></div></div>
{js}
<script>
(function () {{
  const el = document.getElementById('c');
  let _lastErr = '';
  // لو الرسم فشل لأي سبب، الكارت بيقول السبب بدل ما يفضل صندوق فاضي.
  function _fail(msg) {{
    try {{
      _lastErr = String(msg || _lastErr || '');
      el.innerHTML = '<div style="height:100%;display:flex;flex-direction:column;gap:8px;'
        + 'align-items:center;justify-content:center;padding:20px;box-sizing:border-box;'
        + 'text-align:center;direction:rtl;font:600 13.5px/1.8 system-ui,sans-serif;color:#f0a04b">'
        + '<div>الرسم ما اتقدرش يترسم على الشاشة</div>'
        + '<div style="font:500 11.5px/1.6 ui-monospace,monospace;color:#9fb3d4;direction:ltr;'
        + 'max-width:92%;word-break:break-word">' + _lastErr.slice(0, 220) + '</div></div>';
    }} catch (e) {{}}
  }}
  window.addEventListener('error', function (ev) {{ _lastErr = (ev && ev.message) || ''; }});
  if (typeof echarts === 'undefined') {{
    _fail('echarts.min.js مش موجود جنب الموديل، والتحميل من الإنترنت فشل. '
          + 'انسخ echarts.min.js و echarts_fonts.css جنب echarts_lines.py');
    return;
  }}
  const opt = {option};
  const MARKS = opt.__marks || [];
  try {{ delete opt.__marks; }} catch (e) {{}}
  if (opt.tooltip) {{
    opt.tooltip.valueFormatter = (v) => (v === null || v === undefined || isNaN(v))
        ? '' : Number(v).toFixed({digits});
  }}
  let ch = null;
  // لو التاب مخفي وقت الإنشاء، العنصر بيبقى 0x0 وecharts بيرسم على كانفس
  // مقاسه صفر ويفضل ميت. فبنديله مقاس احتياطي، وأول ما يظهر بيتظبط على
  // المقاس الحقيقي في fit().
  function _mk() {{
    const w = el.clientWidth || 1100;
    const h = el.clientHeight || ({height} - 24);
    return echarts.init(el, null, {{renderer:'canvas', width: w, height: h}});
  }}
  try {{
    ch = _mk();
    ch.setOption(opt);
  }} catch (e) {{
    _fail((e && e.message) || 'setOption فشل');
    return;
  }}
{layout_js}
  // ستريملت بيخفي التابات اللي مش مفتوحة، فالعنصر بيبقى 0x0 وecharts بيصغّر
  // نفسه لصفر. لما التاب يرجع العنصر بيكبر تاني، لكن الشارت بيفضل 0x0 وبيبان
  // كأنه اتشال. fit() بتعيد القياس بأمان من غير ما تلمس حاجة وهي مخفية.
  let _wasHidden = false;
  function _rebuild() {{
    try {{ ch.dispose(); }} catch (e) {{}}
    try {{
      ch = _mk();
      ch.setOption(opt, true);
    }} catch (e) {{ _fail((e && e.message) || 'rebuild فشل'); }}
  }}
  function _canvasOk() {{
    try {{
      const cv = el.querySelector('canvas');
      return !!cv && cv.width >= 10 && cv.height >= 10;
    }} catch (e) {{ return false; }}
  }}
  function fit() {{
    try {{
      const w = el.clientWidth, h = el.clientHeight;
      if (!w || !h || w < 10 || h < 10) {{ _wasHidden = true; return; }}   // مخفي
      // كانفس بحجم صفر والعنصر ظاهر = الشارت تالف، لازم يتبني من جديد
      if (_wasHidden || !_canvasOk()) {{
        _wasHidden = false;
        _rebuild();
      }} else if (Math.abs(w - ch.getWidth()) > 1 || Math.abs(h - ch.getHeight()) > 1) {{
        try {{ ch.resize(); }} catch (e) {{}}
      }}
    }} catch (e) {{ _lastErr = (e && e.message) || _lastErr; }}
    try {{ layoutMarks(); }} catch (e) {{}}
  }}
  try {{ new ResizeObserver(function () {{ fit(); }}).observe(el); }} catch (e) {{}}
  window.addEventListener('resize', fit);
  document.addEventListener('visibilitychange', fit);
  // حارس: لو الشارت لسه بأقل من 10px بعد 400ms، جرّب تصلّحه
  setTimeout(function () {{
    try {{ if (ch.getWidth() < 10 || ch.getHeight() < 10) fit(); }} catch (e) {{ fit(); }}
  }}, 400);
  setTimeout(fit, 1200);
  // 3 ثواني: لو لسه مفيش كانفس بالحجم الصح، نجرب مرة أخيرة وبعدها نقول السبب
  setTimeout(function () {{
    try {{
      if (_canvasOk()) return;
      fit();
      setTimeout(function () {{
        if (!_canvasOk()) _fail(_lastErr || 'مفيش كانفس بالحجم الصح بعد 3 ثواني');
      }}, 600);
    }} catch (e) {{ _fail((e && e.message) || 'فشل'); }}
  }}, 3000);
}})();
</script></body></html>"""


@functools.lru_cache(maxsize=24)
def _html(option_json, height, digits):
    return _TEMPLATE.format(
        height=height,
        js=_js_tag(),
        fonts=_font_css(),
        option=option_json,
        layout_js=_LAYOUT_JS,
        digits=digits,
    )


def build_html(option, digits=1, height=360):
    """HTML كامل — مفيد للمعاينة بره streamlit."""
    return _html(json.dumps(option, ensure_ascii=False), height, digits)


def line_chart(
    x,
    actual=None,
    forecast=None,
    extra=None,
    band=None,
    marks=None,
    *,
    actual_name="تاريخي",
    forecast_name="توقّع",
    actual_color=None,
    title="",
    subtitle="",
    y_label="",
    theme="green",
    anim="sweep",
    digits=1,
    height=380,
    animate=True,
    forecast_start=None,
    log=False,
    peak_mark=True,
    y_scale=None,
):
    """يرسم الشارت جوه Streamlit. بيرجّع None.

    anim : "sweep" | "draw" | "walk" | "pulse" | "none"
    theme: "green" | "cyan" | "amber" | "violet" | "rose" | dict
    animate=False = مفيش حركة خالص (زي anim="none")
    """
    if components is None:
        raise RuntimeError("محتاج streamlit: pip install streamlit")
    option = build_option(
        x, actual, forecast, extra, band, marks,
        actual_name=actual_name, forecast_name=forecast_name, actual_color=actual_color,
        title=title, subtitle=subtitle, y_label=y_label, theme=theme,
        anim=anim if animate else "none", forecast_start=forecast_start,
        log=log, peak_mark=peak_mark, y_scale=y_scale,
    )
    components.html(build_html(option, digits, height), height=height + 8)


def download_echarts(target=None):
    """بينزّل echarts.min.js جنب الملف (مرة واحدة، وأنت أونلاين)."""
    import urllib.request
    dest = Path(target) if target else _JS_LOCAL
    if dest.exists():
        return dest
    urllib.request.urlretrieve(_CDN, dest)
    return dest
