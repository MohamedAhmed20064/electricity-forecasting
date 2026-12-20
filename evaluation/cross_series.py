"""اختبار على كل الكيانات، مش مصر بس: هل النتيجة بتعمم؟

Validation across every entity in the dataset, not just Egypt.

Egypt is one series, and a conclusion drawn from one series is a story about that
series. The dataset already contains 100+ entities with 30 usable years, so the same
five-year holdout can be run on all of them and the question becomes measurable: is
"the simple methods are hard to beat" an Egypt fact or a property of this kind of
data? And where does Egypt sit inside that distribution?

Only the fast methods are run here (no training), so this costs seconds. The trained
models are Egypt-only for the reason stated in the project: 30 annual points cannot
carry four trained models per entity for 247 entities.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import harness as H
from . import metrics as M

FAST = ["naive", "linear_drift", "cagr", "ets_damped", "ensemble", "XGBoost"]


def eligible_entities(df, min_len=30, tail_tolerance=2):
    """الكيانات اللي ليها سلسلة كافية، بنفس فلتر التطبيق."""
    ymax = int(df["year"].max())
    out = []
    for country in sorted(df["country"].unique()):
        s = H.series_of(df, country)
        if s.empty or s.max() < 1.0 or len(s) < min_len or s.index[-1] < ymax - tail_tolerance:
            continue
        out.append(country)
    return out


def holdout_all(df=None, methods=None, test_years=5, min_len=30, verbose=True):
    """sMAPE لآخر 5 سنين لكل كيان × طريقة. بيرجع (per_entity, summary)."""
    df = pd.read_csv(H.os.path.join(H.ROOT, "data", "clean.csv")) if df is None else df
    methods = methods or [m for m in FAST if m in H.available_methods(FAST)]
    entities = eligible_entities(df, min_len=min_len)
    rows = []
    for i, c in enumerate(entities, 1):
        s = H.series_of(df, c)
        tr, te = s.iloc[:-test_years], s.iloc[-test_years:]
        for m in methods:
            try:
                p = np.asarray(H.forecast(tr, test_years, m), float)
            except Exception:
                continue
            rows.append({"entity": c, "method": m, "sMAPE %": M.smape(te, p),
                         "MAE": M.mae(te, p), "MASE": M.mase(te, p, M.naive_scale(tr))})
        if verbose and i % 25 == 0:
            print(f"  {i}/{len(entities)} entities", flush=True)
    per_entity = pd.DataFrame(rows)

    summary = []
    for m, g in per_entity.groupby("method"):
        ranks = per_entity.pivot(index="entity", columns="method", values="sMAPE %").rank(axis=1)
        summary.append({
            "method": m, "n_entities": int(g["entity"].nunique()),
            "median_sMAPE %": round(float(g["sMAPE %"].median()), 2),
            "mean_rank": round(float(ranks[m].mean()), 2),
            "best_share": round(float((ranks[m] == 1).mean()), 3),
            "median_MASE": round(float(g["MASE"].median()), 3),
        })
    return per_entity, pd.DataFrame(summary).sort_values("mean_rank")


def egypt_rank(per_entity, method="linear_drift"):
    """ترتيب مصر جوه التوزيع: أعلى من كام كيان في نفس الطريقة."""
    piv = per_entity.pivot(index="entity", columns="method", values="sMAPE %")
    if "Egypt" not in piv.index or method not in piv.columns:
        return {}
    col = piv[method].dropna()
    return {"method": method, "egypt_sMAPE %": round(float(piv.loc["Egypt", method]), 2),
            "median_all": round(float(col.median()), 2),
            "better_than_egypt_share": round(float((col < piv.loc["Egypt", method]).mean()), 3),
            "n_entities": int(len(col))}
