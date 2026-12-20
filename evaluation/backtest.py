"""اختبار خلفي بمصادر متوسعة (expanding origin) — بيقيس المسار اللي التطبيق بيعرضه فعلاً.

Expanding-origin backtest of the *production* forecast path.

The app does not show a ten-year forecast produced in one shot. It shows a
recursive path: forecast one year, append it as if it were data, forecast the next
year from that. The evaluation that shipped with the project (a five-year holdout
and a 4x3 rolling test) scores the one-shot forecast, which is a different object.
This module scores the thing that is actually displayed, at every horizon the
display reaches, and also keeps the one-shot numbers so the two can be compared on
identical origins.

Protocol, for each origin year O:

    train  = the series up to and including O
    test   = the real values for O+1 ... min(O+max_h, last year)
    scale  = mean absolute one-step change in `train` (for MASE, training only)

    recursive: predict O+1 from `train`, append the prediction, predict O+2, ...
    direct:    predict O+1 ... O+h in one fit

Nothing after O is used to build a forecast for a year after O, and `scale` is
computed on `train` only. tests/test_all.py checks both facts on the emitted rows.

Everything is checkpointed per (mode, method, origin) to
results/.cache/backtest.json, so an interrupted run resumes instead of starting
over. The cache is keyed by a hash of the series and the protocol, so changing the
data invalidates it automatically.
"""
from __future__ import annotations

import hashlib
import json
import os
import time

import numpy as np
import pandas as pd

from . import harness as H
from . import metrics as M

ROOT = H.ROOT
CACHE = os.path.join(ROOT, "results", ".cache", "backtest.json")


def _series_hash(y) -> str:
    payload = "|".join(f"{int(i)}:{round(float(v), 6)}" for i, v in y.items())
    return hashlib.sha256(payload.encode()).hexdigest()[:16]


def _load_cache():
    try:
        with open(CACHE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def _save_cache(store):
    os.makedirs(os.path.dirname(CACHE), exist_ok=True)
    tmp = CACHE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(store, f)
    os.replace(tmp, CACHE)


def origins(y, max_h=10):
    """(origin, train, h) لكل أصل: آخر max_h أصل ممكن، وكل أصل بياخد كل اللي بعده.

    الافتراضي: من آخر سنة ناقص max_h، فكل أصل عنده أفق max_h على الأقل،
    وأفق 10 بيبقى عنده أصل واحد بس — بيتسجل ويتبلّغ عنه (n لكل أفق في الجداول).
    """
    last = int(y.index[-1])
    out = []
    for o in range(last - max_h, last):
        tr = y.loc[:o]
        h = last - o
        if h < 1 or len(tr) < 12:
            continue
        out.append((o, tr, h))
    return out


def holdout_sigma(y, method, k=5):
    """sigma بتاعة النطاق في التطبيق: الانحراف المعياري لخطأ اللوج على آخر k سنة.

    نفس الحساب اللي في app.egypt_band_payload (std of log(actual/pred) على اختبار
    آخر 5 سنين)، بس بيتحسب عند كل أصل من بيانات قبله بس.
    """
    if len(y) < k + 12:
        return None
    tr, te = y.iloc[:-k], y.iloc[-k:]
    try:
        p = np.asarray(H.forecast(tr, k, method), float)
    except Exception:
        return None
    a = np.asarray(te, float)
    ok = (a > 0) & (p > 0)
    if ok.sum() < 2:
        return None
    return {"sigma": float(np.std(np.log(a[ok] / p[ok]))),
            "holdout_smape": float(M.smape(a, p))}


def _rows_from_cache(store, sh, y, method, max_h):
    """صفوف طريقة واحدة من الكاش (من غير أي حساب)."""
    rows, cov = [], []
    for o, tr, h in origins(y, max_h):
        scale = M.naive_scale(tr)
        actual = y.loc[o + 1:o + h]
        for mode, key in (("recursive", f"rec|{sh}|{method}|{o}"), ("direct", f"dir|{sh}|{method}|{o}")):
            preds = store.get(key)
            if not preds:
                continue
            for hh, (yr, act) in enumerate(actual.items(), start=1):
                if hh > len(preds):
                    break
                rows.append({"method": method, "mode": mode, "origin": int(o), "h": hh,
                             "year": int(yr), "actual": float(act), "pred": float(preds[hh - 1]),
                             "scale": float(scale)})
        sig = store.get(f"sig|{sh}|{method}|{o}") or {}
        if sig.get("sigma") is not None:
            preds = store.get(f"rec|{sh}|{method}|{o}") or []
            for hh, (yr, act) in enumerate(actual.items(), start=1):
                if hh > len(preds):
                    break
                f = float(preds[hh - 1])
                row = {"method": method, "origin": int(o), "h": hh, "year": int(yr),
                       "actual": float(act), "pred": f, "sigma": float(sig["sigma"]),
                       "holdout_smape": sig.get("holdout_smape")}
                for z, name in ((1.645, "90"), (1.96, "95")):
                    w = float(np.exp(z * sig["sigma"] * np.sqrt(hh)))
                    row[f"inside{name}"] = bool(f / w <= act <= f * w)
                cov.append(row)
    return rows, cov


def run(df, methods, max_h=10, verbose=True, force=False):
    """بيحسب اللي ناقص في الكاش، وبعدين يرجّع (rows, coverage_rows) للطرق المطلوبة."""
    y = H.egypt_series(df)
    sh = _series_hash(y)
    store = _load_cache()

    for method in methods:
        for o, tr, h in origins(y, max_h):
            key_r, key_d, key_s = f"rec|{sh}|{method}|{o}", f"dir|{sh}|{method}|{o}", f"sig|{sh}|{method}|{o}"
            need_r, need_d, need_s = (force or key_r not in store), (force or key_d not in store), (force or key_s not in store)
            if not (need_r or need_d or need_s):
                continue
            t0 = time.time()
            if need_r:
                store[key_r] = [float(v) for v in H.recursive_path(tr, h, method)]
            if need_d:
                store[key_d] = [float(v) for v in np.asarray(H.forecast(tr, h, method), float)]
            if need_s:
                store[key_s] = holdout_sigma(tr, method) or {}
            _save_cache(store)
            if verbose:
                print(f"  {method:12s} origin {o}  h={h:2d}  ({time.time() - t0:5.1f}s)", flush=True)

    return collect(df, methods, max_h=max_h)


def collect(df, methods, max_h=10):
    """يبني صفوف التققييم من الكاش — سريع، ومش بيحسب أي توقع."""
    y = H.egypt_series(df)
    sh = _series_hash(y)
    store = _load_cache()
    rows, cov = [], []
    for method in methods:
        r, c = _rows_from_cache(store, sh, y, method, max_h)
        rows += r
        cov += c
    return rows, cov


def have(df, methods, max_h=10):
    """الطرق اللي نتايجها كاملة في الكاش.

    لازم كل الآصال تكون موجودة: طريقة اتحسبت على أصل واحد بس مش "متاحة"،
    وإلا التقرير هيقارن طريقة كاملة بطريقة ناقصة من غير ما حد ياخد باله.
    """
    y = H.egypt_series(df)
    sh = _series_hash(y)
    store = _load_cache()
    want = [o for o, _, _ in origins(y, max_h)]
    out = []
    for method in methods:
        if all(f"rec|{sh}|{method}|{o}" in store for o in want):
            out.append(method)
    return out


def _mase_from_pairs(g):
    """MASE على مستوى الزوج: متوسط |الخطأ| / مقياس التدريب بتاع نفس الأصل.

    مهم: كل أصل عنده مقياسه الخاص، فمينفعش نقسم متوسط MAE على مقياس أصل واحد.
    """
    ratio = (g["actual"] - g["pred"]).abs() / g["scale"].replace(0, np.nan)
    return float(ratio.mean(skipna=True))


def horizon_table(rows, mode="recursive"):
    """جدول طريقة × أفق: كل المقاييس + عدد الآصال المتاحة عند الأفق ده."""
    out = []
    sel = [r for r in rows if r["mode"] == mode]
    if not sel:
        return pd.DataFrame()
    df = pd.DataFrame(sel)
    for (method, h), g in df.groupby(["method", "h"], sort=True):
        mt = M.all_metrics(g["actual"], g["pred"])
        out.append({"method": method, "h": int(h), "n": int(len(g)),
                    **{k: round(v, 3) for k, v in mt.items()},
                    "MASE": round(_mase_from_pairs(g), 3)})
    return pd.DataFrame(out)


def summary_table(rows):
    """جدول طريقة × وضع على كل الأزواج (أصل، أفق) المجمّعة، + المهارة مقابل naive."""
    out = []
    df = pd.DataFrame(rows)
    if df.empty:
        return pd.DataFrame()
    df = df.assign(ae=(df["actual"] - df["pred"]).abs())
    naive_ae = df[df["method"] == "naive"].set_index(["mode", "origin", "h"])["ae"]
    for (mode, method), g in df.groupby(["mode", "method"], sort=True):
        mt = M.all_metrics(g["actual"], g["pred"])
        # المهارة على نفس الأزواج اللي الطريقة والـ naive الاتنين موجودين فيها
        idx = pd.MultiIndex.from_arrays([[mode] * len(g), g["origin"], g["h"]])
        ref = float(naive_ae.reindex(idx).mean()) if method != "naive" else np.nan
        out.append({"mode": mode, "method": method, "n_pairs": int(len(g)),
                    **{k: round(v, 3) for k, v in mt.items()},
                    "MASE": round(_mase_from_pairs(g), 3),
                    "skill_vs_naive_MAE": round(M.skill(mt["MAE"], ref), 4) if np.isfinite(ref) else np.nan})
    return pd.DataFrame(out).sort_values(["mode", "MAE"])


def coverage_table(cov_rows):
    """التغطية الفعلية للنطاق مقابل الاسمية، لكل أفق."""
    if not cov_rows:
        return pd.DataFrame()
    df = pd.DataFrame(cov_rows)
    out = []
    for (method, h), g in df.groupby(["method", "h"], sort=True):
        out.append({"method": method, "h": int(h), "n": int(len(g)),
                    "coverage_90": round(float(g["inside90"].mean()), 3),
                    "coverage_95": round(float(g["inside95"].mean()), 3)})
    tab = pd.DataFrame(out)
    agg = []
    for method, g in df.groupby("method", sort=True):
        agg.append({"method": method, "h": "all", "n": int(len(g)),
                    "coverage_90": round(float(g["inside90"].mean()), 3),
                    "coverage_95": round(float(g["inside95"].mean()), 3)})
    return pd.concat([tab, pd.DataFrame(agg)], ignore_index=True)