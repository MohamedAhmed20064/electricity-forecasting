"""منفذ واحد لكل الموديلات، بنفس منطق التطبيق بالظبط.

One canonical dispatch to the project's forecasting methods, used by everything in
evaluation/.

Why this module exists: app.py and train.py each re-implement the same dispatch
inline (drift, damped Holt, CAGR, naive, the four trained models, their average,
and the recursive production path). The evaluation has to score the code the app
actually ships, so this module imports the same model modules from models/ and
reproduces the same arithmetic, line for line. tests/test_all.py checks that the
numbers it produces match train.py on the shared holdout.

One deliberate difference from the model wrappers: they fall back to the naive
forecast when a library is missing or a fit fails. That is right for the app
(it must never crash in front of an audience) and wrong for an evaluation (a
silent fallback would be scored as if it were the real model). Here a model that
cannot run raises ModelUnavailable, and the caller reports it as unavailable.
"""
from __future__ import annotations

import importlib.util
import os
import sys

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

EGYPT = "Egypt"

# الطرق السريعة (بدون تدريب) والموديلات المدرَّبة لمصر
SIMPLE_METHODS = ["naive", "linear_drift", "cagr", "ets_damped", "ensemble"]
HEAVY_METHODS = ["SARIMA", "XGBoost", "Prophet", "LSTM"]   # من الأرخص للأغلى
ALL_METHODS = SIMPLE_METHODS + HEAVY_METHODS + ["egy_avg"]

LABELS = {
    "naive": "Naive (last value)",
    "linear_drift": "Linear drift",
    "cagr": "CAGR",
    "ets_damped": "Holt damped",
    "ensemble": "Mean (Holt + drift)",
    "SARIMA": "SARIMA",
    "XGBoost": "XGBoost",
    "Prophet": "Prophet",
    "LSTM": "LSTM",
    "egy_avg": "Mean of the four trained models",
}

MODEL_LIBS = {
    "SARIMA": ("statsmodels", "statsmodels==0.15.0"),
    "XGBoost": ("xgboost", "xgboost==3.2.0"),
    "Prophet": ("prophet", "prophet==1.6.0"),
    "LSTM": ("tensorflow", "tensorflow==2.22.0"),
}


class ModelUnavailable(RuntimeError):
    """The library behind a trained model is not installed in this environment."""


def availability() -> dict:
    """{model: (available?, message)} — checked without importing the heavy library."""
    out = {}
    for name, (mod, pin) in MODEL_LIBS.items():
        found = importlib.util.find_spec(mod) is not None
        out[name] = (found, "" if found else f"{mod} not installed ({pin})")
    return out


def available_methods(methods=None) -> list:
    """The subset of `methods` whose libraries are present, in the given order."""
    methods = ALL_METHODS if methods is None else list(methods)
    avail = availability()
    return [m for m in methods if m not in avail or avail[m][0]]


# ----------------------------- الطرق السريعة -----------------------------
def _drift(y, h, k=10):
    t = y.iloc[-(k + 1):]
    return np.maximum(y.iloc[-1] + (t.iloc[-1] - t.iloc[0]) / (len(t) - 1) * np.arange(1, h + 1), 0)


def _holt(y, h):
    try:
        from statsmodels.tsa.holtwinters import ExponentialSmoothing
        return np.asarray(ExponentialSmoothing(y.values, trend="add", damped_trend=True,
                                               initialization_method="estimated").fit().forecast(h), float)
    except Exception:
        return _drift(y, h)


def _cagr(y, h):
    t = y.iloc[-6:]
    g = np.clip((t.iloc[-1] / t.iloc[0]) ** (1 / (len(t) - 1)), 0.9, 1.1)
    return y.iloc[-1] * g ** np.arange(1, h + 1)


# ----------------------------- موديلات مصر -----------------------------
def egy_model(y, h, name):
    """يشغّل موديل من الأربعة. بيرمي ModelUnavailable لو المكتبة مش موجودة،
    وبيرمي RuntimeError لو الموديل نفسه وقع — مفيش توقع بديل صامت هنا."""
    y = y.astype(float)
    avail = availability()
    if name in avail and not avail[name][0]:
        raise ModelUnavailable(avail[name][1])

    if name == "LSTM":
        from tensorflow import keras
        from models import lstm_model
        keras.utils.set_random_seed(42)          # نفس بذرة التطبيق وtrain.py
        lstm_model.LAST_ERROR = None
        out = lstm_model.LSTMForecaster(horizon=h, epochs=200).fit(y).predict(y, h, country_name=EGYPT)
        if lstm_model.LAST_ERROR:
            raise RuntimeError(lstm_model.LAST_ERROR)
        return np.asarray(out, float)

    if name == "Prophet":
        from models import prophet as prophet_mod
        prophet_mod.LAST_ERROR = None
        out = prophet_mod.prophet_forecast(y, h)
        if prophet_mod.LAST_ERROR:
            raise RuntimeError(prophet_mod.LAST_ERROR)
        return np.asarray(out, float)

    if name == "SARIMA":
        from models import sarima as sarima_mod
        ys = pd.Series(y.values, index=pd.date_range(f"{int(y.index[0])}-01-01", periods=len(y), freq="YS"))
        sarima_mod.LAST_ERROR = None
        out = sarima_mod.sarima_forecast(ys, h)
        if sarima_mod.LAST_ERROR:
            raise RuntimeError(sarima_mod.LAST_ERROR)
        return np.asarray(out, float)

    if name == "XGBoost":
        from models import xgboost_model
        return np.asarray(xgboost_model.XGBForecaster().fit(y).predict(y, h), float)

    raise ValueError(f"unknown trained model: {name}")


# ----------------------------- التوزيع -----------------------------
def forecast(y, h, method):
    """زي train.forecast / app.forecast بالظبط: توقع h سنة مرة واحدة (دفعة واحدة)."""
    if method in HEAVY_METHODS:
        return egy_model(y, h, method)
    if method == "egy_avg":
        parts = [egy_model(y, h, k) for k in HEAVY_METHODS]
        return np.mean(parts, axis=0)
    if method == "naive":
        return np.repeat(y.iloc[-1], h)
    if method == "linear_drift":
        return _drift(y, h)
    if method == "cagr":
        return _cagr(y, h)
    if method == "ets_damped":
        return _holt(y, h)
    if method == "ensemble":
        return (_drift(y, h) + _holt(y, h)) / 2
    raise ValueError(f"unknown method: {method}")


def step_ahead(y, method):
    """خطوة واحدة قدام — نفس app._step_ahead (دي اللي بتتكرر في المسار الإنتاجي)."""
    if method == "egy_avg":
        return float(np.mean([float(np.asarray(egy_model(y, 1, k), float)[0]) for k in HEAVY_METHODS]))
    return float(np.asarray(forecast(y, 1, method), float)[0])


def recursive_path(y, h, method):
    """المسار الإنتاجي: سنة ورا سنة، وكل توقع بيتحط مكانه كأنه بيانات.

    نفس train.production_path وapp.forecast_path: ده المسار اللي التطبيق بيعرضه
    فعلاً، فده اللي لازم يتقيّم.
    """
    hist, out = y.astype(float), []
    for _ in range(int(h)):
        v = step_ahead(hist, method)
        out.append(v)
        hist = pd.concat([hist, pd.Series([v], index=[int(hist.index[-1]) + 1])])
    return np.asarray(out, float)


# ----------------------------- السلسلة -----------------------------
def series_of(df, country, tail=30):
    """نفس train.series_of / app.build: آخر فترة متصلة، آخر 30 سنة."""
    g = df[df.country == country]
    s = pd.Series(g["load"].values.astype(float), index=g["year"].values).sort_index()
    s = s[s > 0]
    br = np.where(np.diff(s.index.values) > 1)[0]
    s = s.iloc[br[-1] + 1:] if len(br) else s
    return s.tail(tail)


def egypt_series(df=None):
    if df is None:
        df = pd.read_csv(os.path.join(ROOT, "data", "clean.csv"))
    return series_of(df, EGYPT)