"""تحليل الحساسية: هل الترتيب بيتغيّر لو غيّرت قرارات التصميم؟

Sensitivity of the conclusions to two design choices that were arbitrary until now.

1. Training-window length. The project trains on the last 30 years. Why 30? Because
   the series has 30 usable years. This re-runs the same five-year holdout with 20,
   25 and 30-year windows and asks whether the ranking of methods survives.

2. Implied growth. A forecast is easier to defend when its implied growth rate is
   compared with what the series actually did. For each method's ten-year recursive
   path, this computes the implied annual growth from 2025 to 2035 and sets it next
   to the realised growth of the last 10 and 20 years.

Outputs: results/eval_sensitivity_window.csv, results/eval_implied_growth.csv.
"""
from __future__ import annotations

import os

import numpy as np
import pandas as pd

from . import harness as H
from . import metrics as M

ROOT = H.ROOT
OUT = os.path.join(ROOT, "results")


def window_sensitivity(df=None, windows=(20, 25, 30), test_years=5, methods=None, verbose=True):
    """نفس اختبار آخر 5 سنين، بنوافذ تدريب مختلفة."""
    y = H.egypt_series(df)
    methods = H.available_methods(methods or H.ALL_METHODS)
    rows = []
    for w in windows:
        s = y.tail(w)
        if len(s) < test_years + 12:
            continue
        tr, te = s.iloc[:-test_years], s.iloc[-test_years:]
        scale = M.naive_scale(tr)
        for m in methods:
            try:
                p = np.asarray(H.forecast(tr, test_years, m), float)
            except Exception as e:                       # موديل مش موجود أو وقع
                if verbose:
                    print(f"  {m} @ window {w}: skipped ({type(e).__name__}: {e})", flush=True)
                continue
            mt = M.all_metrics(te, p, scale=scale)
            rows.append({"window": w, "train_years": len(tr), "method": m,
                         **{k: round(v, 3) for k, v in mt.items()}})
            if verbose:
                print(f"  window {w:2d}  {m:12s} sMAPE {mt['sMAPE %']:6.2f}  MASE {mt['MASE']:.3f}", flush=True)
    out = pd.DataFrame(rows)
    if not out.empty:
        out.to_csv(os.path.join(OUT, "eval_sensitivity_window.csv"), index=False)
    return out


def _hist_cagr(y, years):
    s = y.iloc[-(years + 1):]
    return float((s.iloc[-1] / s.iloc[0]) ** (1 / (len(s) - 1)) - 1)


def implied_growth(df=None, path_csv=None):
    """النمو السنوي اللي كل مسار توقع بيستلزمه، جنب النمو الفعلي اللي فات."""
    y = H.egypt_series(df)
    last_year, last_value = int(y.index[-1]), float(y.iloc[-1])
    path_csv = path_csv or os.path.join(OUT, "egypt_forecasts_recursive.csv")
    if not os.path.exists(path_csv):
        return pd.DataFrame(), {"error": f"missing {os.path.relpath(path_csv, ROOT)}"}

    p = pd.read_csv(path_csv).set_index("year")
    rows = []
    for method in p.columns:
        end_year = int(p.index[-1])
        end_value = float(p[method].iloc[-1])
        n = end_year - last_year
        implied = (end_value / last_value) ** (1 / n) - 1 if last_value > 0 else float("nan")
        rows.append({"method": method, "last_actual_year": last_year, "last_actual": round(last_value, 2),
                     "target_year": end_year, "forecast": round(end_value, 2),
                     "implied_cagr_pct": round(100 * implied, 2)})
    out = pd.DataFrame(rows)
    hist = {"cagr_10y_pct": round(100 * _hist_cagr(y, 10), 2),
            "cagr_20y_pct": round(100 * _hist_cagr(y, 20), 2),
            "cagr_30y_pct": round(100 * _hist_cagr(y, 29), 2)}
    if not out.empty:
        for k, v in hist.items():
            out[k] = v
        out.to_csv(os.path.join(OUT, "eval_implied_growth.csv"), index=False)
    return out, hist
