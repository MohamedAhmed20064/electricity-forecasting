"""هل الفرق بين طريقتين حقيقي ولا ضوضاء؟ اختبارات مقترنة.

Is the gap between two methods real, or noise?

The project already says this about itself: "5 test points is 5 numbers, so 2.78%
versus 3.09% is not a meaningful difference". That instinct is right, and it can be
turned into a measured statement instead of a caveat. Two tools:

* Paired bootstrap over the (origin, horizon) error pairs: resample the pairs with
  replacement, recompute the difference in mean absolute error, and report a 95%
  percentile interval. If the interval straddles zero, the ranking between the two
  methods is not established by this data.

* Diebold-Mariano with a Newey-West variance (lag = 3) on the loss differential.
  Errors from the same origin at different horizons are correlated, so the naive
  iid variance would overstate significance; the Newey-West correction is what
  makes the test honest here. p-values use the normal approximation, which is the
  usual choice and is stated as such.

Both are reported for the same pairs, so a reader can see the two agree.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd


def pair_errors(rows, a, b, mode="recursive"):
    """أخطاء مقترنة (نفس الأصل ونفس الأفق) لطريقتين، بالترتيب.

    Paired absolute errors for two methods on identical (origin, h) pairs, sorted so
    the two vectors line up. Pairs missing on either side are dropped, and the
    number kept is returned.
    """
    df = pd.DataFrame(rows)
    df = df[df["mode"] == mode]
    df = df.assign(ae=(df["actual"] - df["pred"]).abs(),
                   se=(df["actual"] - df["pred"]) ** 2)
    key = ["origin", "h"]
    xa = df[df["method"] == a].set_index(key)[["ae", "se"]]
    xb = df[df["method"] == b].set_index(key)[["ae", "se"]]
    joined = xa.join(xb, lsuffix="_a", rsuffix="_b", how="inner").sort_index()
    return (joined["ae_a"].to_numpy(), joined["ae_b"].to_numpy(),
            joined["se_a"].to_numpy(), joined["se_b"].to_numpy(), list(joined.index))


def bootstrap_diff(ea, eb, B=2000, seed=42):
    """فرق MAE (a ناقص b) مع مجال ثقة 95% بطريقة الـ bootstrap المقترن."""
    ea, eb = np.asarray(ea, float), np.asarray(eb, float)
    n = ea.size
    if n < 3:
        return {"n": int(n), "diff": float("nan"), "lo": float("nan"), "hi": float("nan"),
                "p_two_sided": float("nan"), "wins": int(0)}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n, size=(B, n))
    diffs = ea[idx].mean(axis=1) - eb[idx].mean(axis=1)
    lo, hi = np.percentile(diffs, [2.5, 97.5])
    # p ثنائي الطرف: نسبة العينات اللي الفرق فيها عكس الاتجاه المرصود
    obs = float(ea.mean() - eb.mean())
    if obs >= 0:
        p = 2 * float(np.mean(diffs <= 0))
    else:
        p = 2 * float(np.mean(diffs >= 0))
    return {"n": int(n), "diff": obs, "lo": float(lo), "hi": float(hi),
            "p_two_sided": float(min(1.0, p)), "wins": int(np.sum(ea < eb))}


def _nw_var(d, lag=3):
    """تباين Newey-West للفرق، مع أوزان بارتليت."""
    d = np.asarray(d, float)
    n = d.size
    dc = d - d.mean()
    v = float(np.dot(dc, dc) / n)
    for L in range(1, min(lag, n - 1) + 1):
        w = 1.0 - L / (lag + 1.0)
        v += 2.0 * w * float(np.dot(dc[L:], dc[:-L]) / n)
    return max(v, 0.0)


def diebold_mariano(ea, eb, lag=3):
    """اختبار DM على فرق الخطأ المطلق. p-value بتقريب التوزيع الطبيعي."""
    ea, eb = np.asarray(ea, float), np.asarray(eb, float)
    n = ea.size
    if n < 4:
        return {"n": int(n), "dm": float("nan"), "p": float("nan")}
    d = ea - eb
    var = _nw_var(d, lag=lag)
    if var <= 0:
        return {"n": int(n), "dm": float("nan"), "p": float("nan")}
    dm = float(d.mean() / math.sqrt(var / n))
    p = float(2 * (1 - 0.5 * (1 + math.erf(abs(dm) / math.sqrt(2)))))
    return {"n": int(n), "dm": dm, "p": p}


def compare(rows, pairs, mode="recursive", B=2000, seed=42, labels=None):
    """جدول مقارنات: كل زوج طريقتين بفرق MAE ومجال ثقة وp وعدد المرات اللي كسب فيها.

    `pairs` = [(a, b), ...]; الموجب في `diff` معناه إن a أوحش من b (خطأ أكبر).
    """
    labels = labels or {}
    out = []
    for a, b in pairs:
        ea, eb, sea, seb, idx = pair_errors(rows, a, b, mode=mode)
        bs = bootstrap_diff(ea, eb, B=B, seed=seed)
        dm = diebold_mariano(ea, eb)
        out.append({
            "method_a": a, "method_b": b, "mode": mode, "n_pairs": bs["n"],
            "MAE_a": round(float(np.mean(ea)), 3) if bs["n"] else np.nan,
            "MAE_b": round(float(np.mean(eb)), 3) if bs["n"] else np.nan,
            "diff_MAE": round(bs["diff"], 3),
            "ci95_lo": round(bs["lo"], 3), "ci95_hi": round(bs["hi"], 3),
            "p_bootstrap": round(bs["p_two_sided"], 4),
            "p_DM": round(dm["p"], 4),
            "a_better_pairs": bs["wins"],
            "verdict": ("a better" if bs["hi"] < 0 else "b better" if bs["lo"] > 0 else "not distinguishable"),
            "label_a": labels.get(a, a), "label_b": labels.get(b, b),
        })
    return pd.DataFrame(out)

