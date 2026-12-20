"""دمج الطرق بأوزان من الاختبار الخلفي — لكل أفق لوحده.

Blend the methods with weights taken from the out-of-sample backtest, separately for
each horizon.

Why per horizon: a method that is best one year ahead is not necessarily best ten
years ahead. The backtest already produces an error for every method at every
horizon, so the weights can be read off it instead of assumed.

Why walk-forward: the weights used to score origin O are estimated **only from
origins earlier than O**. Otherwise the weights would be fitted on the same errors
they are judged by, and the blend would look better than it is. This is the same
no-leakage rule as the backtest itself, applied to the weights.

Nothing here trains a model: it reads the cached backtest rows from
evaluation/backtest.py. So it costs seconds.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import backtest as B
from . import harness as H

# المرشحين للدمج: الطرق اللي ليها توقع مستقل. naive مستبعد لأنه خط أساس،
# وegy_avg مستبعد لأنه هو نفسه متوسط (الدمج عليه هيبقى متوسط متوسطات).
CANDIDATES = ["linear_drift", "cagr", "ets_damped", "ensemble", "SARIMA", "XGBoost", "Prophet", "LSTM"]


def error_frame(rows, methods, mode="recursive"):
    """مصفوفة الخطأ المطلق: صف لكل (أصل، أفق)، عمود لكل طريقة."""
    df = pd.DataFrame(rows)
    df = df[(df["mode"] == mode) & (df["method"].isin(methods))]
    df = df.assign(ae=(df["actual"] - df["pred"]).abs())
    return df.pivot_table(index=["origin", "h"], columns="method", values="ae")


def weights_from_errors(E, how="inv_error", power=1.0):
    """أوزان من أخطاء سابقة: عكس الخطأ، أو أفضل طريقتين بالتساوي.

    inv_error: w ∝ 1/MAE^power — بيدي وزن أكبر للطريقة الأدق، من غير ما يشيل الباقي.
    top2:      متوسط بسيط لأفضل طريقتين عند الأفق ده — أبسط وأقل حساسية للشوشرة.
    """
    mae = E.mean(axis=0).dropna()
    if mae.empty:
        return pd.Series(dtype=float)
    if how == "inv_error":
        w = 1.0 / np.maximum(mae, 1e-9) ** power
    elif how == "top2":
        w = pd.Series(0.0, index=mae.index)
        w[mae.sort_values().index[:2]] = 1.0
    elif how == "best_prior":
        w = pd.Series(0.0, index=mae.index)
        w[mae.idxmin()] = 1.0
    elif how == "equal":
        w = pd.Series(1.0, index=mae.index)
    else:
        raise ValueError(f"unknown weighting: {how}")
    return w / w.sum()


def walk_forward_blend(rows, methods=None, how="inv_error", mode="recursive", min_prior=2):
    """صفوف توقع للمزيج، بأوزان من أصل سابق فقط.

    بيرجع (blend_rows, weights_log): صفوف بنفس شكل صفوف الباكتست (method='blend')،
    وسجل بالأوزان اللي استُخدمت عند كل أصل (للشفافية والتقرير).
    """
    methods = methods or [m for m in CANDIDATES if m in set(pd.DataFrame(rows)["method"])]
    df = pd.DataFrame(rows)
    df = df[df["mode"] == mode]
    origins = sorted(df["origin"].unique())
    by_key = {(r["origin"], r["h"], r["method"]): r for r in rows if r["mode"] == mode}

    out, log = [], []
    for o in origins:
        for h in sorted(df[df["origin"] == o]["h"].unique()):
            hist = df[(df["origin"] < o) & (df["h"] == h)]
            if hist["origin"].nunique() < min_prior:
                continue
            E = error_frame(hist.to_dict("records"), methods, mode)
            if E.empty or E.shape[0] < min_prior:
                continue
            w = weights_from_errors(E, how=how)
            w = w[w > 0]
            if w.empty:
                continue
            preds, actual, year, scale = 0.0, None, None, None
            used = 0.0
            for m, wm in w.items():
                r = by_key.get((o, h, m))
                if r is None:
                    continue
                preds += wm * r["pred"]
                actual = r["actual"]
                year = r["year"]
                scale = r["scale"]
                used += wm
            if used == 0 or actual is None:
                continue
            out.append({"method": "blend", "mode": mode, "origin": int(o), "h": int(h),
                        "year": int(year), "actual": float(actual), "pred": float(preds / used),
                        "scale": float(scale)})
            log.append({"origin": int(o), "h": int(h), **{f"w_{k}": round(float(v), 3) for k, v in w.items()}})
    return out, pd.DataFrame(log)


def final_weights(rows, methods=None, how="inv_error", mode="recursive"):
    """أوزان لكل أفق من كل الآصال (للتوقع النهائي 2026-2035، وكلها خارج العينة)."""
    methods = methods or [m for m in CANDIDATES if m in set(pd.DataFrame(rows)["method"])]
    E = error_frame(rows, methods, mode)
    out = []
    for h in sorted({idx[1] for idx in E.index}):
        sub = E.xs(h, level="h")
        w = weights_from_errors(sub, how=how)
        for m, v in w.sort_values(ascending=False).items():
            out.append({"h": int(h), "method": m, "weight": round(float(v), 3)})
    return pd.DataFrame(out)


def compare(rows, methods=None, how="inv_error", mode="recursive"):
    """جدول: المزيج مقابل كل طريقة على نفس الأزواج (sMAPE وMAE وعدد الأزواج)."""
    blend_rows, _ = walk_forward_blend(rows, methods, how=how, mode=mode)
    if not blend_rows:
        return pd.DataFrame(), blend_rows
    from . import metrics as M
    df = pd.DataFrame(rows + blend_rows)
    df = df[df["mode"] == mode]
    keys = set((r["origin"], r["h"]) for r in blend_rows)
    df = df[[k in keys for k in zip(df["origin"], df["h"])]]
    out = []
    for m, g in df.groupby("method"):
        out.append({"method": m, "n_pairs": len(g),
                    "MAE": round(M.mae(g["actual"], g["pred"]), 2),
                    "RMSE": round(M.rmse(g["actual"], g["pred"]), 2),
                    "sMAPE %": round(M.smape(g["actual"], g["pred"]), 2)})
    return pd.DataFrame(out).sort_values("MAE"), blend_rows
