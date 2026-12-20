"""تقييم حقيقي لموديلات مصر + توقعات كل الدول (نفس منطق التطبيق بالظبط).

بيشتغل من جذر المشروع:  python train.py
بيطلع:
  results/egypt_metrics.csv    holdout آخر 5 سنين + rolling backtesting (4 فترات × 3 سنين) لكل طريقة وموديل
  results/egypt_forecasts.csv            توقع دفعة واحدة (one-shot) لمصر 2026-2035
  results/egypt_forecasts_recursive.csv  المسار الإنتاجي لمصر: سنة ورا سنة (نفس اللي التطبيق بيعرضه)
  results/future.csv                     توقعات كل الدول لحد 2035 بنفس المسار الإنتاجي
"""
import os
import sys

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
os.chdir(ROOT)

from models import lstm_model, prophet as prophet_mod, sarima as sarima_mod, xgboost_model  # noqa: E402

TEST_YEARS, ROLL_K, ROLL_FOLDS, HORIZON = 5, 3, 4, 10
END_YEAR = 2025 + HORIZON        # آخر سنة في أفق التوقع (2035) — زي التطبيق
EGYPT = "Egypt"
EGY_MODELS = ["LSTM", "Prophet", "SARIMA", "XGBoost"]
METHODS = ["ensemble", "linear_drift", "ets_damped", "cagr", "naive"]


def drift(y, h, k=10):
    t = y.iloc[-(k + 1):]
    return np.maximum(y.iloc[-1] + (t.iloc[-1] - t.iloc[0]) / (len(t) - 1) * np.arange(1, h + 1), 0)


def holt(y, h):
    try:
        from statsmodels.tsa.holtwinters import ExponentialSmoothing
        return np.asarray(ExponentialSmoothing(y.values, trend="add", damped_trend=True,
                                               initialization_method="estimated").fit().forecast(h))
    except Exception:
        return drift(y, h)


def egy_model(y, h, name):
    y = y.astype(float)
    if name == "LSTM":
        try:                       # نفس بذرة التطبيق: إعادة التشغيل متغيّرش الأرقام
            from tensorflow import keras
            keras.utils.set_random_seed(42)
        except Exception:
            pass
        return np.asarray(lstm_model.LSTMForecaster(horizon=h, epochs=200).fit(y).predict(y, h, country_name=EGYPT), float)
    if name == "Prophet":
        return np.asarray(prophet_mod.prophet_forecast(y, h), float)
    if name == "SARIMA":
        ys = pd.Series(y.values, index=pd.date_range(f"{int(y.index[0])}-01-01", periods=len(y), freq="YS"))
        return np.asarray(sarima_mod.sarima_forecast(ys, h), float)
    if name == "XGBoost":
        return np.asarray(xgboost_model.XGBForecaster().fit(y).predict(y, h), float)
    raise ValueError(name)


def forecast(y, h, m):
    if m in EGY_MODELS:
        return egy_model(y, h, m)
    if m == "egy_avg":
        return np.mean([egy_model(y, h, k) for k in EGY_MODELS], axis=0)
    if m == "naive":
        return np.repeat(y.iloc[-1], h)
    if m == "linear_drift":
        return drift(y, h)
    if m == "cagr":
        t = y.iloc[-6:]
        g = np.clip((t.iloc[-1] / t.iloc[0]) ** (1 / (len(t) - 1)), 0.9, 1.1)
        return y.iloc[-1] * g ** np.arange(1, h + 1)
    if m == "ets_damped":
        return holt(y, h)
    return (drift(y, h) + holt(y, h)) / 2


def metrics(a, p):
    a, p = np.asarray(a, float), np.asarray(p, float)
    e, den = a - p, np.abs(a) + np.abs(p)
    return {"MAE": float(np.mean(np.abs(e))), "RMSE": float(np.sqrt(np.mean(e ** 2))),
            "sMAPE %": float(100 * np.mean(np.where(den == 0, 0, 2 * np.abs(e) / np.where(den == 0, 1, den))))}


def holdout(y, m, k=TEST_YEARS):
    return y.iloc[-k:], pd.Series(forecast(y.iloc[:-k], k, m), index=y.index[-k:])


def rolling(y, m):
    errs = []
    for i in range(ROLL_FOLDS):
        end = len(y) - i * ROLL_K
        tr, te = y.iloc[:end - ROLL_K], y.iloc[end - ROLL_K:end]
        if len(tr) < 12:
            break
        errs.append(metrics(te, forecast(tr, ROLL_K, m))["sMAPE %"])
    return float(np.mean(errs)) if errs else np.nan


def series_of(d, country, tail=30):
    g = d[d.country == country]
    s = pd.Series(g["load"].values.astype(float), index=g["year"].values).sort_index()
    s = s[s > 0]
    br = np.where(np.diff(s.index.values) > 1)[0]
    s = s.iloc[br[-1] + 1:] if len(br) else s
    return s.tail(tail)


def egypt_part(d):
    """جداول مصر: holdout + rolling + توقعات 10 سنين."""
    # ---------- مصر: holdout + rolling لكل الطرق والموديلات ----------
    s = series_of(d, EGYPT)
    print(f"مصر: {int(s.index[0])}-{int(s.index[-1])} ({len(s)} سنة)")
    rows = []
    for m in METHODS + EGY_MODELS + ["egy_avg"]:
        a, p = holdout(s, m)
        mt = metrics(a, p)
        rows.append({"method": m, **{k: round(v, 3) for k, v in mt.items()}, "rolling_sMAPE": round(rolling(s, m), 3)})
    met = pd.DataFrame(rows).set_index("method").sort_values("rolling_sMAPE")
    met.to_csv("results/egypt_metrics.csv")
    print("\n=== مصر: holdout آخر 5 سنين + rolling (4×3) ===")
    print(met.to_string())

    # ---------- مصر: توقعات 10 سنين ----------
    fut = {"year": np.arange(int(s.index[-1]) + 1, int(s.index[-1]) + HORIZON + 1)}
    preds = {}
    for m in EGY_MODELS:
        preds[m] = np.round(forecast(s, HORIZON, m), 2)
        fut[m] = preds[m]
    fut["egy_avg"] = np.round(np.mean([preds[m] for m in EGY_MODELS], axis=0), 2)
    pd.DataFrame(fut).set_index("year").to_csv("results/egypt_forecasts.csv")
    print("\n=== توقعات مصر 10 سنين ===")
    print(pd.DataFrame(fut).set_index("year").to_string())


def production_path(y, h, m):
    """المسار الإنتاجي — نفس منطق التطبيق بالظبط: توقع سنة ورا سنة.

    كل خطوة بتتنبأ بسنة واحدة من السلسلة اللي قبلها، والتوقع بيتحط مكانه كأنه
    بيانات قبل الخطوة اللي بعدها. لمصر بمتوسط الموديلات الأربعة: متوسط الخطوة
    الواحدة هو اللي بيرجع للبيانات.
    """
    hist, out = y.astype(float), []
    for _ in range(int(h)):
        if m == "egy_avg":
            v = float(np.mean([np.asarray(forecast(hist, 1, k), float)[0] for k in EGY_MODELS]))
        else:
            v = float(np.asarray(forecast(hist, 1, m), float)[0])
        out.append(v)
        hist = pd.concat([hist, pd.Series([v], index=[int(hist.index[-1]) + 1])])
    return np.asarray(out, float)


def egypt_part_recursive(d):
    """مسار مصر المتسلسل (نفس اللي التطبيق بيعرضه) — جنب توقع الدفعة الواحدة."""
    s = series_of(d, EGYPT)
    yrs = np.arange(int(s.index[-1]) + 1, END_YEAR + 1)
    tab = {"year": yrs}
    for m in EGY_MODELS:
        tab[m] = np.round(production_path(s, len(yrs), m), 2)
    tab["egy_avg"] = np.round(production_path(s, len(yrs), "egy_avg"), 2)
    pd.DataFrame(tab).set_index("year").to_csv("results/egypt_forecasts_recursive.csv")
    print("\n=== مسار مصر المتسلسل (سنة ورا سنة) ===")
    print(pd.DataFrame(tab).set_index("year").to_string())


def countries_part(d):
    """توقعات كل الدول بالمسار الإنتاجي (سنة ورا سنة) لحد END_YEAR."""
    out = []
    for country, g in d.groupby("country"):
        y = series_of(d, country)
        # نفس فلتر التطبيق بالظبط (build في app.py) عشان الملف يعرض نفس الكيانات
        if y.empty or y.max() < 1.0 or len(y) < 11 or y.index[-1] < int(d["year"].max()) - 2:
            continue
        h = END_YEAR - int(y.index[-1])      # كل الدول بتوصل لنفس السنة (2035)
        p = production_path(y, h, "egy_avg" if country == EGYPT else "ensemble")
        for yr, v in zip(np.arange(int(y.index[-1]) + 1, int(y.index[-1]) + h + 1), p):
            out.append({"timestamp": f"{yr}-01-01", "country": country, "forecast": float(v)})
    pd.DataFrame(out).to_csv("results/future.csv", index=False)
    print(f"\n✅ results/future.csv: {len(out)} صف")


def main():
    d = pd.read_csv("data/clean.csv")
    os.makedirs("results", exist_ok=True)
    egypt_part(d)
    egypt_part_recursive(d)
    countries_part(d)


if __name__ == "__main__":
    main()
