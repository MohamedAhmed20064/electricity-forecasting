"""مقاييس دقة التوقع — كل مقياس مكتوب مرة واحدة ومختبر في tests/.

Point-forecast accuracy metrics. Every function takes arrays of actual values and
forecasts of the same length. Percentages are on a 0-100 scale.

Why these five:

* MAE   — the average miss in TWh. Easy to defend in a viva ("we are off by 6 TWh").
* RMSE  — same units, punishes the big misses; the gap between MAE and RMSE is
          itself a finding (one bad year vs many small misses).
* sMAPE — scale-free, bounded, and the metric the app already reports, so the new
          numbers stay comparable with the old tables.
* MAPE  — scale-free and the most familiar to non-specialists; kept because the
          actuals are strictly positive, so it is well defined here.
* MASE  — MAE divided by the in-sample one-step error of the naive forecast. MASE
          below 1 means the method beats "tomorrow equals today" on its own
          training data. This is the metric that makes a comparison across
          horizons and series lengths fair, and it is the one most likely to be
          asked about in a forecasting course.

bias is also returned: the mean signed error (forecast minus actual). A model can
have a small MAE and still be systematically high or low, which matters for
planning.
"""
from __future__ import annotations

import numpy as np


def _prep(y_true, y_pred):
    a = np.asarray(y_true, dtype=float).ravel()
    p = np.asarray(y_pred, dtype=float).ravel()
    if a.shape != p.shape:
        raise ValueError(f"actual and forecast lengths differ: {a.size} vs {p.size}")
    if a.size == 0:
        raise ValueError("empty input")
    if not np.isfinite(a).all() or not np.isfinite(p).all():
        raise ValueError("input contains NaN or inf")
    return a, p


def mae(y_true, y_pred) -> float:
    a, p = _prep(y_true, y_pred)
    return float(np.mean(np.abs(a - p)))


def rmse(y_true, y_pred) -> float:
    a, p = _prep(y_true, y_pred)
    return float(np.sqrt(np.mean((a - p) ** 2)))


def bias(y_true, y_pred) -> float:
    """Mean signed error, forecast minus actual. Positive means over-forecasting."""
    a, p = _prep(y_true, y_pred)
    return float(np.mean(p - a))


def smape(y_true, y_pred) -> float:
    """Symmetric MAPE in percent. Terms with a zero denominator contribute 0."""
    a, p = _prep(y_true, y_pred)
    den = np.abs(a) + np.abs(p)
    term = np.where(den == 0, 0.0, 2.0 * np.abs(a - p) / np.where(den == 0, 1.0, den))
    return float(100.0 * np.mean(term))


def mape(y_true, y_pred) -> float:
    """MAPE in percent. Returns nan when any actual is zero (undefined there)."""
    a, p = _prep(y_true, y_pred)
    if np.any(a == 0):
        return float("nan")
    return float(100.0 * np.mean(np.abs((a - p) / a)))


def mase(y_true, y_pred, scale) -> float:
    """MASE = MAE / scale, where scale is the in-sample MAE of the naive forecast.

    `scale` must be computed on the training series only (mean absolute first
    difference). MASE < 1 beats the naive forecast on that scale.
    """
    if not np.isfinite(scale) or scale <= 0:
        raise ValueError(f"MASE scale must be positive and finite, got {scale}")
    return mae(y_true, y_pred) / float(scale)


def skill(score_method: float, score_reference: float) -> float:
    """Skill score: 1 - method/reference. Positive means the method is better.

    With score_reference = the naive method's error, 0.25 means "25% less error
    than the naive forecast", which is the number to quote in a viva.
    """
    if not np.isfinite(score_method) or not np.isfinite(score_reference) or score_reference == 0:
        return float("nan")
    return float(1.0 - score_method / score_reference)


def all_metrics(y_true, y_pred, scale=None) -> dict:
    """Every metric in one dict, ready to become a row of a results table."""
    out = {
        "MAE": mae(y_true, y_pred),
        "RMSE": rmse(y_true, y_pred),
        "bias": bias(y_true, y_pred),
        "sMAPE %": smape(y_true, y_pred),
        "MAPE %": mape(y_true, y_pred),
    }
    out["MASE"] = mase(y_true, y_pred, scale) if scale is not None else float("nan")
    return out


def naive_scale(y_train) -> float:
    """MASE scale: mean absolute one-step change in the training series.

    This is the in-sample error of the naive forecast, computed on the training
    window only so nothing from the test period leaks into the scale.
    """
    v = np.asarray(y_train, dtype=float).ravel()
    if v.size < 2:
        return float("nan")
    return float(np.mean(np.abs(np.diff(v))))