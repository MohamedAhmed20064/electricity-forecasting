"""نطاق توقع لكل أفق، مقاس من الباكتست — بدل الصيغة التقريبية.

Prediction intervals per horizon, estimated walk-forward from the backtest, and a
measured coverage check.

The app draws a band as `forecast * exp(±z·σ·√h)`, with σ from a five-year holdout.
Two things are assumed there and never checked: that the relative error grows like
√h, and that the nominal level is what you actually get. This module estimates σ
from the backtest at every origin using only earlier origins, offers both scalings
(√h and h), and then reports the coverage each one achieves. Whichever comes closer
to nominal is the one to draw — and the number to quote when someone asks what the
band means.

Nothing here trains a model: it reads the cached backtest rows.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import harness as H


def _log_ratio(pred, actual):
    p = np.asarray(pred, float)
    a = np.asarray(actual, float)
    ok = (p > 0) & (a > 0)
    return np.log(a[ok] / p[ok]), ok


def sigma_from_history(rows, method, before_origin, mode="recursive", scaling="sqrt"):
    """σ من أصل سابق فقط: الانحراف المعياري لـ log(actual/pred) بعد التطبيع على الأفق.

    scaling="sqrt": نقسم على √h (الخطأ بينمو بجذر الزمن — الافتراض اللي في التطبيق).
    scaling="h"   : نقسم على h (الخطأ بينمو خطي — أسوأ حالة، بيوسّع النطاق أسرع).
    """
    df = pd.DataFrame(rows)
    df = df[(df["mode"] == mode) & (df["method"] == method) & (df["origin"] < before_origin)]
    if df.empty:
        return None
    z, ok = _log_ratio(df["pred"], df["actual"])
    if ok.sum() < 3:
        return None
    hh = df["h"].to_numpy(float)[ok]
    scale = np.sqrt(hh) if scaling == "sqrt" else hh
    z = z / scale
    # تقدير متين: 1.4826 * MAD، أقل حساسية لنقطة شاذة واحدة على 30 سنة
    mad = np.median(np.abs(z - np.median(z)))
    sigma = 1.4826 * mad if mad > 0 else float(np.std(z))
    return float(sigma)


def band_from_history(rows, method, before_origin, level, mode="recursive", scaling="sqrt"):
    """نطاق غير متماثل من كمّيات الخطأ النسبي عند أصل سابق فقط.

    بيرجع (lo_z, hi_z): الكمّية السفلى والعليا لـ log(actual/pred) بعد التطبيع على الأفق.
    غير متماثل عن قصد: لو التوقع biased لتحت، الكمّية العليا بتبقى أبعد من السفلى،
    والنطاق المتماثل بيفضل يفوّت القيم الحقيقية.
    """
    df = pd.DataFrame(rows)
    df = df[(df["mode"] == mode) & (df["method"] == method) & (df["origin"] < before_origin)]
    if df.empty:
        return None
    z, ok = _log_ratio(df["pred"], df["actual"])
    if ok.sum() < 5:
        return None
    hh = df["h"].to_numpy(float)[ok]
    scale = np.sqrt(hh) if scaling == "sqrt" else hh
    z = z / scale
    a = (1 - level) / 2
    lo, hi = np.quantile(z, [a, 1 - a])
    return float(lo), float(hi)


def walk_forward_intervals(rows, method, levels=(0.80, 0.95), mode="recursive",
                           scaling="sqrt", min_prior=3, kind="normal"):
    """نطاق لكل (أصل، أفق) من بيانات أصل سابق فقط، + هل القيمة الفعلية جوّه النطاق."""
    from statistics import NormalDist

    df = pd.DataFrame(rows)
    df = df[(df["mode"] == mode) & (df["method"] == method)]
    nd = NormalDist()
    out = []
    for o in sorted(df["origin"].unique()):
        sig = sigma_from_history(rows, method, before_origin=o, mode=mode, scaling=scaling)
        if sig is None:
            continue
        q = {lv: band_from_history(rows, method, o, lv, mode=mode, scaling=scaling) for lv in levels}
        for _, r in df[df["origin"] == o].iterrows():
            h = float(r["h"])
            horizon_scale = np.sqrt(h) if scaling == "sqrt" else h
            row = {"origin": int(o), "h": int(h), "year": int(r["year"]),
                   "actual": float(r["actual"]), "pred": float(r["pred"]), "sigma": sig}
            for lv in levels:
                if kind == "quantile" and q.get(lv) is not None:
                    lo_z, hi_z = q[lv]
                else:
                    z = nd.inv_cdf(1 - (1 - lv) / 2)
                    lo_z, hi_z = -z * sig, z * sig
                tag = f"{int(lv * 100)}"
                row[f"lo{tag}"] = float(r["pred"] * np.exp(lo_z * horizon_scale))
                row[f"hi{tag}"] = float(r["pred"] * np.exp(hi_z * horizon_scale))
                row[f"inside{tag}"] = bool(row[f"lo{tag}"] <= r["actual"] <= row[f"hi{tag}"])
            out.append(row)
    return pd.DataFrame(out)


def coverage_table(iv, levels=(0.80, 0.95)):
    """التغطية الفعلية مقابل الاسمية، إجمالي ولكل أفق."""
    if iv is None or len(iv) == 0:
        return pd.DataFrame()
    rows = []
    for lv in levels:
        tag = f"{int(lv * 100)}"
        col = f"inside{tag}"
        rows.append({"level": f"{tag}% nominal", "h": "all", "n": int(len(iv)),
                     "coverage": round(float(iv[col].mean()), 3)})
        for h, g in iv.groupby("h"):
            rows.append({"level": f"{tag}% nominal", "h": int(h), "n": int(len(g)),
                         "coverage": round(float(g[col].mean()), 3)})
    return pd.DataFrame(rows)


def compare_scalings(rows, method, levels=(0.80, 0.95), mode="recursive", kind="normal"):
    """جدول مقارنة: √h مقابل h — أي واحد تغطيته أقرب للاسمي."""
    out = []
    for scaling in ("sqrt", "h"):
        iv = walk_forward_intervals(rows, method, levels=levels, mode=mode, scaling=scaling, kind=kind)
        if len(iv) == 0:
            continue
        for lv in levels:
            tag = f"{int(lv * 100)}"
            out.append({"scaling": scaling, "level": f"{tag}%", "n_pairs": int(len(iv)),
                        "coverage": round(float(iv[f"inside{tag}"].mean()), 3),
                        "gap_from_nominal": round(abs(float(iv[f"inside{tag}"].mean()) - lv), 3)})
    return pd.DataFrame(out)
