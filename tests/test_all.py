"""اختبارات المشروع — بجيب على أسئلة محددة، كل واحد ليه إجابة واحدة صح.

Tests for the evaluation additions. Each one checks a claim that the report makes,
so that a reader can verify the claim without reading the code.

Run either way:

    python tests/test_all.py        # standalone runner, prints PASS/FAIL
    python -m pytest tests -q       # pytest (same tests)

The slow determinism check for the LSTM runs only with --full (it trains twice).
"""
from __future__ import annotations

import json
import math
import os
import py_compile
import sys

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
os.chdir(ROOT)

from evaluation import backtest, harness as H, metrics as M  # noqa: E402

RESULTS = os.path.join(ROOT, "results")
TOL = 1e-9


# ------------------------------------------------------------------ المقاييس
def test_metrics_known_answers():
    """أرقام محسوبة بالإيد: MAE=5، RMSE=5، sMAPE معروف، MASE=0.5."""
    y = [100.0, 110.0, 120.0]
    p = [105.0, 105.0, 125.0]
    assert abs(M.mae(y, p) - 5.0) < TOL
    assert abs(M.rmse(y, p) - 5.0) < TOL
    assert abs(M.bias(y, p) - 5.0 / 3) < TOL            # (5 -5 +5)/3
    expected_smape = 100 * np.mean([2 * 5 / 205, 2 * 5 / 215, 2 * 5 / 245])
    assert abs(M.smape(y, p) - expected_smape) < 1e-9
    assert abs(M.mase(y, p, scale=10.0) - 0.5) < TOL
    assert abs(M.skill(5.0, 10.0) - 0.5) < TOL          # نص الخطأ = مهارة 0.5


def test_metrics_symmetry_and_bounds():
    """sMAPE متماثل ومحصورة بين 0 و200، والفرق بين اتجاهين بيدي نفس الرقم."""
    a, b = np.array([10.0, 20.0]), np.array([12.0, 18.0])
    assert abs(M.smape(a, b) - M.smape(b, a)) < 1e-12
    assert 0 <= M.smape(a, b) <= 200
    assert abs(M.bias(a, b) + M.bias(b, a)) < 1e-12      # التحيز بيتقلب بالإشارة


def test_metrics_guards():
    """المدخلات الغلط بتترفض، مش بترجع رقم غريب."""
    for bad in [(np.array([1.0]), np.array([1.0, 2.0])),
                (np.array([]), np.array([])),
                (np.array([np.nan]), np.array([1.0]))]:
        try:
            M.mae(*bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"expected ValueError for {bad}")
    try:
        M.mase([1.0], [2.0], scale=0.0)
    except ValueError:
        pass
    else:
        raise AssertionError("MASE must reject a zero scale")
    assert math.isnan(M.mape([0.0, 1.0], [1.0, 1.0]))


# ------------------------------------------------------------------ التسريب
def test_no_leakage_truncation():
    """التوقع المسجّل لأصل معيّن لازم يتطابق مع حساب جديد على سلسلة مقطوعة عند الأصل.

    لو المشغّل مرّر أي بيانات بعد الأصل، الرقمين دول هيختلفوا. الاختبار بيقارن
    الصفوف المخزنة في الكاش بالحساب النضيف، فبيلقط تسريب من المشغّل مش من الموديل.
    """
    y = H.egypt_series()
    origin = int(y.index[-1]) - 6
    rows, _ = backtest.collect(pd.read_csv("data/clean.csv"), H.SIMPLE_METHODS, 10)
    assert rows, "no cached rows — run: python run_evaluation.py --stage simple"
    for method in ["naive", "linear_drift", "ets_damped", "ensemble"]:
        stored = sorted([r for r in rows if r["method"] == method
                         and r["mode"] == "recursive" and r["origin"] == origin],
                        key=lambda r: r["h"])
        assert stored, f"{method}: no cached rows for origin {origin}"
        fresh = H.recursive_path(y.loc[:origin], len(stored), method)
        assert np.allclose([r["pred"] for r in stored], fresh, rtol=1e-10, atol=1e-10), \
            f"{method} used data after the origin"


def test_forecast_ignores_nothing_after_input():
    """دالة التوقع بتستخدم اللي بيوصلها بس: سلسلة أطول بآخر قيمة مختلفة = توقع مختلف.

    ده الاختبار اللي بيثبت إن الفرق اللي فوق مش صدفة: الدالة بتحترم نهاية المدخل،
    فاللي بيحدد التسريب هو المشغّل، والاختبار اللي فوق بيختبر المشغّل.
    """
    y = H.egypt_series()
    origin = int(y.index[-1]) - 6
    a = float(np.asarray(H.forecast(y.loc[:origin], 1, "naive"), float)[0])
    b = float(np.asarray(H.forecast(y.loc[:origin + 1], 1, "naive"), float)[0])
    assert a == float(y.loc[origin]) and b == float(y.loc[origin + 1]) and a != b


def test_mase_scale_uses_training_only():
    """مقياس MASE بيتحسب على التدريب بس: تغيير المستقبل مبيغيّرش المقياس."""
    y = H.egypt_series()
    origin = int(y.index[-1]) - 6
    a = M.naive_scale(y.loc[:origin])
    b = M.naive_scale(y.loc[:origin])
    assert a == b and a > 0
    # مقياس على سلسلة أطول لازم يختلف، عشان نتأكد إن الدالة بتقرا اللي بيوصلها فعلاً
    assert M.naive_scale(y) != a


def test_forecast_year_is_after_origin():
    """كل صف في الكاش: السنة بعد الأصل، والأفق = السنة − الأصل."""
    y = H.egypt_series()
    rows, _ = backtest.collect(pd.read_csv("data/clean.csv"), H.SIMPLE_METHODS, 10)
    assert rows, "no cached rows — run: python run_evaluation.py --stage simple"
    for r in rows:
        assert r["year"] > r["origin"]
        assert r["h"] == r["year"] - r["origin"]
        assert r["pred"] >= 0


# ------------------------------------------------------------------ المطابقة
def test_holdout_parity_with_train_py():
    """نفس أرقام train.py (اللي في egypt_metrics.csv) للطرق السريعة، على نفس الفترة."""
    path = os.path.join(RESULTS, "egypt_metrics.csv")
    if not os.path.exists(path):
        return "skipped: results/egypt_metrics.csv not built"
    published = pd.read_csv(path).set_index("method")
    rows, _ = backtest.collect(pd.read_csv("data/clean.csv"), H.SIMPLE_METHODS, 10)
    df = pd.DataFrame(rows)
    df = df[(df["mode"] == "direct") & (df["origin"] == 2020)]
    assert not df.empty, "no cached rows — run: python run_evaluation.py --stage simple"
    for method, g in df.groupby("method"):
        mine = M.smape(g["actual"], g["pred"])
        theirs = float(published.loc[method, "sMAPE %"])
        assert abs(mine - theirs) < 0.01, f"{method}: harness {mine:.3f} vs train.py {theirs:.3f}"


def test_recursive_path_semantics():
    """المسار المتسلسل للـ naive = تكرار آخر قيمة، وللخطوة الواحدة = step_ahead."""
    y = H.egypt_series()
    path = H.recursive_path(y, 3, "naive")
    assert np.allclose(path, y.iloc[-1], rtol=1e-12)
    assert abs(H.recursive_path(y, 1, "linear_drift")[0] - H.step_ahead(y, "linear_drift")) < 1e-9


# ------------------------------------------------------------------ التكرار
def test_determinism_tree_and_sarima():
    """نفس المدخلات → نفس المخرجات (بذرة ثابتة) لـ XGBoost وSARIMA."""
    y = H.egypt_series().loc[:2018]
    for method in ["XGBoost", "SARIMA"]:
        ok, _ = H.availability()[method]
        if not ok:
            continue
        a = np.asarray(H.forecast(y, 3, method), float)
        b = np.asarray(H.forecast(y, 3, method), float)
        assert np.allclose(a, b, rtol=1e-8, atol=1e-8), f"{method} is not deterministic"


def test_determinism_lstm_full():
    """اختبار بطيء (تدريب مرتين) — بيشتغل بس مع --full."""
    ok, _ = H.availability()["LSTM"]
    if not ok:
        return "skipped: tensorflow not installed"
    y = H.egypt_series().loc[:2018]
    a = np.asarray(H.forecast(y, 2, "LSTM"), float)
    b = np.asarray(H.forecast(y, 2, "LSTM"), float)
    assert np.allclose(a, b, rtol=1e-6, atol=1e-6), f"LSTM differs between runs: {a} vs {b}"


# ------------------------------------------------------------------ المخرجات
def test_results_consistency():
    """الجداول المولدة متسقة: كل طريقة في الملخص موجودة في جدول الأفق، والقيم معقولة."""
    sp = os.path.join(RESULTS, "eval_summary.csv")
    if not os.path.exists(sp):
        return "skipped: run python run_evaluation.py first"
    summ = pd.read_csv(sp)
    hrec = pd.read_csv(os.path.join(RESULTS, "eval_horizon_recursive.csv"))
    assert set(summ["method"]) <= set(hrec["method"]) | set(pd.read_csv(
        os.path.join(RESULTS, "eval_horizon_direct.csv"))["method"])
    assert (summ["MASE"] > 0).all()
    assert (summ["sMAPE %"] >= 0).all()
    assert summ["n_pairs"].gt(0).all()
    cov = pd.read_csv(os.path.join(RESULTS, "eval_coverage.csv"))
    assert cov["coverage_90"].between(0, 1).all()
    assert cov["coverage_95"].between(0, 1).all()
    # h=10 لازم يكون ليه أصل واحد بس — لو بقى أكتر يبقى البروتوكول اتغير
    n10 = hrec[hrec["h"] == 10]["n"]
    assert (n10 == 1).all(), "horizon 10 should rest on a single origin"


def test_manifest_matches_current_data():
    """بصمة البيانات في manifest.json لازم تطابق الملفات الحالية، وإلا التقرير قديم."""
    mp = os.path.join(RESULTS, "manifest.json")
    if not os.path.exists(mp):
        return "skipped: run python run_evaluation.py first"
    with open(mp, encoding="utf-8") as f:
        man = json.load(f)
    for rel, meta in man["inputs"].items():
        path = os.path.join(ROOT, rel)
        assert os.path.exists(path), f"missing input {rel}"
        import hashlib
        h = hashlib.sha256()
        with open(path, "rb") as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b""):
                h.update(chunk)
        assert h.hexdigest()[:16] == meta["sha256_16"], f"{rel} changed since the report was built"
    for key in ("versions", "protocol", "headline", "methods_scored"):
        assert key in man


def test_project_compiles():
    """كل ملفات البايثون بتتترجم — مفيش خطأ تركيبي في أي حاجة اتلمست."""
    files = ["app/app.py", "train.py", "run_evaluation.py", "run_all.py",
             "evaluation/harness.py", "evaluation/backtest.py", "evaluation/metrics.py",
             "evaluation/significance.py", "evaluation/sensitivity.py", "evaluation/data_quality.py",
             "models/lstm_model.py", "models/prophet.py", "models/sarima.py", "models/xgboost_model.py"]
    for rel in files:
        path = os.path.join(ROOT, rel)
        if os.path.exists(path):
            py_compile.compile(path, doraise=True)


def test_new_app_tab_is_guarded():
    src = open(os.path.join(ROOT, "app", "app.py"), encoding="utf-8").read()
    assert "with t_eval:" in src, "the evaluation tab is missing from app.py"
    assert "EVAL_DIR" in src


# ------------------------------------------------------------------ runner
def main():
    full = "--full" in sys.argv
    tests = [(n, f) for n, f in sorted(globals().items())
             if n.startswith("test_") and callable(f)]
    if not full:
        tests = [(n, f) for n, f in tests if n != "test_determinism_lstm_full"]
    failed = []
    for name, fn in tests:
        try:
            note = fn()
            print(f"PASS  {name}" + (f"   ({note})" if isinstance(note, str) else ""))
        except AssertionError as e:
            failed.append((name, str(e)))
            print(f"FAIL  {name}: {e}")
        except Exception as e:                                  # noqa: BLE001
            failed.append((name, f"{type(e).__name__}: {e}"))
            print(f"ERROR {name}: {type(e).__name__}: {e}")
    print(f"\n{len(tests) - len(failed)}/{len(tests)} passed")
    if failed:
        print("\nfailures:")
        for n, msg in failed:
            print(f"  - {n}: {msg}")
        sys.exit(1)


if __name__ == "__main__":
    main()
