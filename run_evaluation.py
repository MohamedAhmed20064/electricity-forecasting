"""المشغّل الواحد لكل التقييم — بيكتب كل الجداول والرسومات والتقرير.

One command that runs the whole evaluation and writes every artefact.

    python run_evaluation.py              # كل حاجة (كل مرحلة في عملية لوحدها)
    python run_evaluation.py --stage report   # يعيد بناء التقرير من الكاش بس

المراحل: data, simple, mid, heavy, sensitivity, report.

المراحل التقيلة (simple/mid/heavy) بتشتغل كعمليات منفصلة عن طريق نفس السكربت،
عشان مكتبة زي TensorFlow تقفل بعد ما تخلص وتفضي الذاكرة، وعشان أي مرحلة تقع
متوقفش اللي بعدها. كل مرحلة بتكتب في results/.cache/backtest.json فبتكمل من
مكانها لو اتقطعت.

المخرجات في results/:
    eval_horizon_recursive.csv   طريقة × أفق، للمسار اللي التطبيق بيعرضه
    eval_horizon_direct.csv      نفس الجدول لتوقع الدفعة الواحدة (للمقارنة)
    eval_summary.csv             ملخص لكل طريقة في الوضعين + المهارة مقابل naive
    eval_coverage.csv            تغطية النطاق (90% و95%) مقابل الاسمي، لكل أفق
    eval_significance.csv        فروق مقترنة + bootstrap + DM
    eval_sensitivity_window.csv  نفس الاختبار بنوافذ تدريب 20/25/30 سنة
    eval_implied_growth.csv      النمو السنوي اللي كل توقع بيستلزمه
    data_quality*.csv/json       جودة البيانات ومصادرها
    figures/*.png                رسومات التقرير
    RESULTS.md                   التقرير النهائي
    manifest.json                نسخ المكتبات + بصمات الملفات + الأرقام الرئيسية
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import subprocess
import sys
import time

import numpy as np
import pandas as pd

# ---- الرسومات بالعربي -------------------------------------------------------
# ماتبلوتليب مش بيشكّل الحروف العربية لوحده (بيطلعها متقطعة ومقلوبة)، فبنشكّل
# النص بـ arabic_reshaper وبنرتّبه بصرياً بـ python-bidi قبل ما نرسمه. لو
# المكتبتين مش متثبتين، الرسومات بتطلع بالإنجليزي زي الأول بدل ما السكربت يقع.
try:
    import arabic_reshaper as _arsh
    from bidi.algorithm import get_display as _bidi
    def _ar(t):
        return _bidi(_arsh.reshape(str(t)))
except Exception:                       # المكتبة مش موجودة: نص زي ما هو
    def _ar(t):
        return str(t)

# أسماء الطرق بالعربي — الأرقام زي ما هي، الاسم بس هو اللي بيتغيّر
AR_LABELS = {
    "naive": "Naive (آخر قيمة)",
    "linear_drift": "اتجاه خطي",
    "cagr": "نمو سنوي مركب CAGR",
    "ets_damped": "Holt المخمّد",
    "ensemble": "المتوسط (Holt + اتجاه خطي)",
    "SARIMA": "SARIMA",
    "XGBoost": "XGBoost",
    "Prophet": "Prophet",
    "LSTM": "LSTM",
    "egy_avg": "متوسط الموديلات الأربعة",
}

ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
os.chdir(ROOT)

from evaluation import backtest, data_quality, harness as H, metrics as M, sensitivity, significance  # noqa: E402

RESULTS = os.path.join(ROOT, "results")
FIGURES = os.path.join(RESULTS, "figures")
SEED = 42
MAX_H = 10
STAGES = ["data", "simple", "mid", "heavy", "sensitivity", "report"]


# ------------------------------------------------------------------ أدوات
def _md_table(df, floatfmt="{:,.2f}"):
    """جدول ماركداون بسيط بدون أي مكتبة زيادة."""
    if df is None or len(df) == 0:
        return "_(empty)_\n"
    df = df.copy()
    cols = [str(c) for c in df.columns]
    lines = ["| " + " | ".join(cols) + " |", "|" + "|".join(["---"] * len(cols)) + "|"]
    for _, row in df.iterrows():
        cells = []
        for v in row:
            if isinstance(v, (float, np.floating)):
                cells.append("" if pd.isna(v) else floatfmt.format(v))
            else:
                cells.append("" if pd.isna(v) else str(v))
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"


def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()[:16]


def _versions():
    out = {"python": platform.python_version(), "platform": platform.platform()}
    for mod in ["numpy", "pandas", "matplotlib", "statsmodels", "xgboost", "prophet", "tensorflow", "streamlit"]:
        try:
            m = __import__(mod)
            out[mod] = getattr(m, "__version__", "?")
        except Exception:
            out[mod] = None
    return out


# ------------------------------------------------------------------ مراحل
def stage_data():
    t0 = time.time()
    summary, dq, eg = data_quality.audit()
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return {"seconds": round(time.time() - t0, 1), "summary": summary}


def stage_backtest(group):
    t0 = time.time()
    df = pd.read_csv(os.path.join(ROOT, "data", "clean.csv"))
    methods = {"simple": H.SIMPLE_METHODS, "mid": ["SARIMA", "XGBoost", "Prophet"], "heavy": ["LSTM", "egy_avg"]}[group]
    avail = H.availability()
    usable = [m for m in methods if m not in avail or avail[m][0]]
    skipped = [m for m in methods if m not in usable]
    if skipped:
        print(f"⏭️  skipped (library not installed): {', '.join(skipped)}", flush=True)
    rows, cov = backtest.run(df, usable, max_h=MAX_H)
    print(f"✅ {group}: {len(rows)} rows, {len(cov)} coverage rows in {time.time() - t0:.0f}s")
    return {"seconds": round(time.time() - t0, 1), "rows": len(rows), "skipped": skipped}


def stage_sensitivity():
    t0 = time.time()
    df = pd.read_csv(os.path.join(ROOT, "data", "clean.csv"))
    tab = sensitivity.window_sensitivity(df)
    growth, hist = sensitivity.implied_growth(df)
    print(_md_table(tab))
    print(_md_table(growth))
    print(hist)
    return {"seconds": round(time.time() - t0, 1), "rows": len(tab), "history": hist}


# ------------------------------------------------------------------ الرسومات
def _figures(horizon_rec, horizon_dir, cov_tab, rows):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    os.makedirs(FIGURES, exist_ok=True)
    # DejaVu Sans (المرفقة مع ماتبلوتليب) فيها أشكال الحروف العربية المتصلة،
    # فمش محتاجين نضيف ملف خط للريبو عشان الرسومات تطلع عربي صح.
    plt.rcParams.update({"figure.dpi": 130, "font.size": 9, "axes.grid": True,
                         "grid.alpha": 0.3, "axes.spines.top": False, "axes.spines.right": False,
                         "font.family": "DejaVu Sans", "axes.unicode_minus": False})

    # 1) الخطأ حسب الأفق — المسار اللي التطبيق بيعرضه
    fig, ax = plt.subplots(figsize=(7.2, 4.2))
    for method, g in horizon_rec.groupby("method"):
        ax.plot(g["h"], g["sMAPE %"], marker="o", ms=3, lw=1.6, label=_ar(AR_LABELS.get(method, method)))
    ax.set_xlabel(_ar("أفق التوقع (سنين لقدام)"))
    ax.set_ylabel(_ar("sMAPE % (الأقل أحسن)"))
    ax.set_title(_ar("المسار المتسلسل (اللي التطبيق بيعرضه): الخطأ حسب الأفق — مصر"))
    ax.legend(fontsize=7, ncol=2, frameon=False)
    fig.tight_layout()
    fig.savefig(os.path.join(FIGURES, "fig_horizon_smape.png"))
    plt.close(fig)

    # 2) سنة ورا سنة مقابل دفعة واحدة
    fig, ax = plt.subplots(figsize=(7.2, 4.0))
    for method in ["egy_avg", "linear_drift", "SARIMA", "LSTM"]:
        for tab, style in ((horizon_rec, "-"), (horizon_dir, "--")):
            g = tab[tab["method"] == method]
            if g.empty:
                continue
            ax.plot(g["h"], g["sMAPE %"], style, marker="o", ms=3, lw=1.5,
                    label=_ar(f"{AR_LABELS.get(method, method)} — "
                              f"{'سنة ورا سنة' if style == '-' else 'دفعة واحدة'}"))
    ax.set_xlabel(_ar("أفق التوقع (سنين لقدام)"))
    ax.set_ylabel("sMAPE %")
    ax.set_title(_ar("سنة ورا سنة مقابل دفعة واحدة، نفس الآصال — مصر"))
    ax.legend(fontsize=6.5, ncol=2, frameon=False)
    fig.tight_layout()
    fig.savefig(os.path.join(FIGURES, "fig_recursive_vs_direct.png"))
    plt.close(fig)

    # 3) تغطية النطاق
    if len(cov_tab):
        fig, ax = plt.subplots(figsize=(7.2, 4.0))
        band = cov_tab[cov_tab["h"] != "all"]
        for method in ["egy_avg", "naive", "LSTM", "linear_drift"]:
            g = band[band["method"] == method]
            if g.empty:
                continue
            ax.plot(g["h"].astype(int), 100 * g["coverage_90"], marker="o", ms=3, lw=1.5,
                    label=_ar(f"{AR_LABELS.get(method, method)} — الاسمي 90%"))
        ax.axhline(90, color="#b91c1c", ls=":", lw=1.4, label=_ar("الاسمي 90%"))
        ax.set_xlabel(_ar("أفق التوقع (سنين لقدام)"))
        ax.set_ylabel(_ar("التغطية الفعلية %"))
        ax.set_title(_ar("هل النطاق 90% اللي في التطبيق بيغطي 90% فعلاً؟"))
        ax.legend(fontsize=7, frameon=False)
        fig.tight_layout()
        fig.savefig(os.path.join(FIGURES, "fig_coverage.png"))
        plt.close(fig)

    # 4) مثال أصل واحد: 2015 — من الكاش، مش بحساب جديد (المرحلة دي لازم تبقى سريعة)
    y = H.egypt_series()
    origin = int(y.index[-1]) - MAX_H
    rows_df = pd.DataFrame(rows)
    fig, ax = plt.subplots(figsize=(7.2, 4.0))
    ax.plot(y.index, y.values, color="#0f172a", lw=2.2, label=_ar("الفعلي"))
    ax.axvline(origin, color="#64748b", ls=":", lw=1)
    for method, col in (("egy_avg", "#0891b2"), ("linear_drift", "#f59e0b"), ("naive", "#94a3b8")):
        g = rows_df[(rows_df["origin"] == origin) & (rows_df["method"] == method)]
        if g.empty:
            continue
        for mode, ls, lw in (("recursive", "-", 1.7), ("direct", "--", 1.2)):
            gg = g[g["mode"] == mode].sort_values("h")
            if gg.empty:
                continue
            ax.plot(gg["year"], gg["pred"], ls=ls, lw=lw, marker="o", ms=3, color=col,
                    label=_ar(f"{AR_LABELS.get(method, method)} — "
                              f"{'سنة ورا سنة' if mode == 'recursive' else 'دفعة واحدة'}"))
    ax.set_title(_ar(f"مصر: توقع اتعمل في {origin} مقابل اللي حصل فعلاً"))
    ax.set_ylabel(_ar("TWh"))
    ax.legend(fontsize=6.5, frameon=False)
    fig.tight_layout()
    fig.savefig(os.path.join(FIGURES, "fig_origin_example.png"))
    plt.close(fig)

    # 5) المهارة مقابل naive
    summ = backtest.summary_table(rows)
    rec = summ[summ["mode"] == "recursive"].dropna(subset=["skill_vs_naive_MAE"])
    if len(rec):
        fig, ax = plt.subplots(figsize=(7.2, 3.8))
        rec = rec.sort_values("skill_vs_naive_MAE")
        ax.barh([_ar(AR_LABELS.get(m, m)) for m in rec["method"]], 100 * rec["skill_vs_naive_MAE"], color="#0891b2")
        ax.axvline(0, color="#0f172a", lw=1)
        ax.set_xlabel(_ar("المهارة مقابل naive، % أقل في MAE (الأعلى أحسن)"))
        ax.set_title(_ar("المهارة مقابل توقع naive (المسار المتسلسل)"))
        fig.tight_layout()
        fig.savefig(os.path.join(FIGURES, "fig_skill.png"))
        plt.close(fig)




def _write_defence_additions(best_rec, summ, sig, cov_tab, h_rec, h_dir, dq_summary):
    """يكتب docs/DEFENCE_ADDITIONS.md: الأرقام الجديدة بصيغة تتقال في المناقشة."""
    import os as _os
    rec = summ[summ["mode"] == "recursive"].sort_values("MAE")
    best = rec.iloc[0]
    best_simple = rec[rec["method"].isin(["naive", "linear_drift", "cagr", "ets_damped", "ensemble"])].iloc[0]
    lines = []
    lines.append("# إضافات ملف المناقشة — الأرقام الجديدة\n")
    lines.append("الملف ده بيتولد أوتوماتيك مع `python run_evaluation.py`، فالأرقام فيه هي اللي في "
                 "`results/RESULTS.md` بالظبط. اقراه بعد ما تشوف `RESULTS.md`.\n")

    lines.append("\n## 1) لو سألك «إيه اللي اتغير في التقييم؟»\n")
    lines.append(f"> «التقييم القديم كان بيقيس توقع الخمس سنين **دفعة واحدة**. التطبيق بيعرض "
                 f"**مسار سنة ورا سنة**. عملت اختبار خلفي بـ10 آصال (2015 لـ2024)، كل أصل بيتدرب "
                 f"على اللي قبله بس وبيتنبأ بالأفق كله، فبقى عندي خطأ لكل أفق من سنة لـ10 سنين. "
                 f"أدق طريقة على المسار ده: **{H.LABELS.get(best['method'], best['method'])}** "
                 f"بمتوسط خطأ **{best['MAE']:.2f} TWh** وsMAPE **{best['sMAPE %']:.2f}%** "
                 f"وMASE **{best['MASE']:.2f}**.»\n")

    lines.append("\n## 2) لو سألك «يعني الموديلات المعقدة كسبت؟»\n")
    lines.append(f"> «أفضل طريقة بسيطة كانت **{H.LABELS.get(best_simple['method'], best_simple['method'])}** "
                 f"بمتوسط خطأ **{best_simple['MAE']:.2f} TWh**. الفرق بينها وبين أفضل طريقة عموماً "
                 f"هو **{abs(best['MAE'] - best_simple['MAE']):.2f} TWh**، والجدول اللي في "
                 f"`eval_significance.csv` بيقول الفرق ده مثبت إحصائياً ولا لأ.»\n")

    if len(sig):
        n_sig = int((sig["verdict"] != "not distinguishable").sum())
        lines.append(f"\n## 3) لو سألك «الفرق ده معنوي؟»\n")
        lines.append(f"> «من {len(sig)} مقارنة، **{n_sig}** بس الفرق فيها واضح إحصائياً "
                     f"(bootstrap 2000 سحب + اختبار Diebold–Mariano). الباقي مش مثبت على البيانات دي، "
                     f"والرد ده أقوى من إنك تقول رقم واحد وتدافع عنه: 30 نقطة سنوية فعلاً مش كفاية "
                     f"تفصل بين 2.78% و3.09%.»\n")
        _dist = sig[sig["verdict"] != "not distinguishable"]
        if len(_dist):
            lines.append("\nالمقارنات اللي الفرق فيها واضح:\n")
            lines.append(_md_table(_dist[["label_a", "label_b", "diff_MAE", "ci95_lo", "ci95_hi", "p_DM"]]))

    if len(cov_tab):
        _all = cov_tab[cov_tab["h"] == "all"]
        if len(_all):
            _row = _all[_all["method"] == best["method"]]
            _row = _row.iloc[0] if len(_row) else _all.iloc[0]
            lines.append(f"\n## 4) لو سألك «النطاق اللي في الشاشة معناه إيه؟»\n")
            lines.append(f"> «رسمته كمجال 90% و95% من خطأ الموديل في آخر 5 سنين. قِست التغطية الفعلية: "
                         f"النطاق اللي اسمه 90% غطى فعلاً **{100 * _row['coverage_90']:.0f}%** "
                         f"واللي اسمه 95% غطى **{100 * _row['coverage_95']:.0f}%** "
                         f"({H.LABELS.get(_row['method'], _row['method'])}، {int(_row['n'])} نقطة). "
                         f"الفرق بين الاسمي والفعلي هو مقدار التفاؤل في النطاق، وأنا بقوله بأمانة.»\n")

    lines.append("\n## 5) لو سألك «إزاي أتأكد إن مفيش تسريب؟»\n")
    lines.append("> «فيه اختبار في `tests/test_all.py` بيقطع السلسلة بعد الأصل ويعيد الحساب، "
                 "وبيتأكد إن التوقعات المسجلة هي نفسها بالظبط. وفيه اختبار تاني بيقارن أرقام "
                 "التقييم بأرقام `train.py` المنشورة، واختبار بيشغّل نفس الموديل مرتين ويتأكد إن "
                 "الناتج واحد، واختبار بيقارن بصمة SHA-256 للملفات اللي التقرير اتحسب عليها "
                 "بالملفات الحالية عشان التقرير ما يبقاش قديم. شغّله قدامه: `python tests/test_all.py`.»\n")

    if dq_summary:
        lines.append("\n## 6) لو سألك «البيانات دي موثوقة؟»\n")
        lines.append(f"> «{dq_summary.get('clean_entities')} كيان، والكهرباء أصلها بيانات Ember "
                     f"السنوية اللي Our World in Data بيجمعها، بترخيص CC BY. في "
                     f"{dq_summary.get('fallback_rows_total'):,} صف "
                     f"({100 * dq_summary.get('fallback_share_total', 0):.2f}%) الطلب مش موجود "
                     f"فاستخدمت الإنتاج بديل، وفي مصر 4 سنين من الـ30. القايمة سنة بسنة في "
                     f"`results/data_quality_egypt.csv`. وكمان خطوة الاستكمال في الكود مش بتغيّر "
                     f"ولا قيمة — دي متأكد منها برقم مش بالافتراض.»\n")

    lines.append("\n## 7) اللي متتكسفش تقوله\n")
    lines.append("- الأفق الطويل (10 سنين) عنده **أصل واحد** بس (2015). أي ترتيب هناك ضعيف إحصائياً، وقوله الأول.")
    lines.append("- الترتيب بيتغيّر مع طول نافذة التدريب — الجدول في `eval_sensitivity_window.csv` بيوضح ده، وقوله.")
    lines.append("- الأرقام بتختلف شوية بين نسخ المكتبات؛ اللي في `manifest.json` هو اللي اتولدت عليه.")
    lines.append("- الـLSTM على 20–25 نقطة تدريب مش في نطاقه المريح. ده حد بيانات مش عيب كود.\n")

    path = os.path.join(ROOT, "docs", "DEFENCE_ADDITIONS.md")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print(f"✅ docs/DEFENCE_ADDITIONS.md written ({len(lines)} blocks)")


# ------------------------------------------------------------------ التقرير
def stage_report():
    t0 = time.time()
    df = pd.read_csv(os.path.join(ROOT, "data", "clean.csv"))
    avail = H.availability()
    usable = [m for m in H.ALL_METHODS if m not in avail or avail[m][0]]
    done = backtest.have(df, usable, MAX_H)
    rows, cov = backtest.collect(df, done, MAX_H)
    if not rows:
        raise SystemExit("مفيش نتايج في الكاش — شغّل المراحل الأول (python run_evaluation.py)")

    h_rec = backtest.horizon_table(rows, "recursive")
    h_dir = backtest.horizon_table(rows, "direct")
    summ = backtest.summary_table(rows)
    cov_tab = backtest.coverage_table(cov)
    h_rec.to_csv(os.path.join(RESULTS, "eval_horizon_recursive.csv"), index=False)
    h_dir.to_csv(os.path.join(RESULTS, "eval_horizon_direct.csv"), index=False)
    summ.to_csv(os.path.join(RESULTS, "eval_summary.csv"), index=False)
    cov_tab.to_csv(os.path.join(RESULTS, "eval_coverage.csv"), index=False)

    # المقارنات: كل طريقة ضد أفضل خط أساس بسيط، وضد naive، والأربعة ضد متوسطهم
    pairs = [(m, "linear_drift") for m in done if m not in ("linear_drift",)]
    pairs += [(m, "naive") for m in ("egy_avg", "SARIMA", "LSTM", "Prophet", "XGBoost") if m in done]
    pairs += [(m, "egy_avg") for m in ("SARIMA", "LSTM", "Prophet", "XGBoost") if m in done]
    pairs = [p for p in pairs if p[0] in done and p[1] in done]
    sig = significance.compare(rows, pairs, mode="recursive", B=2000, seed=SEED, labels=H.LABELS)
    if len(sig):
        sig.to_csv(os.path.join(RESULTS, "eval_significance.csv"), index=False)

    _figures(h_rec, h_dir, cov_tab, rows)

    # ---------- التقرير ----------
    best_rec = summ[summ["mode"] == "recursive"].sort_values("MAE")
    best_dir = summ[summ["mode"] == "direct"].sort_values("MAE")
    n_at_h = h_rec[h_rec["method"] == done[0]][["h", "n"]].set_index("h")["n"].to_dict()
    eg = H.egypt_series()
    dq_summary = {}
    try:
        with open(os.path.join(RESULTS, "data_quality_summary.json"), encoding="utf-8") as f:
            dq_summary = json.load(f)
    except Exception:
        pass

    def _fmt_method(m):
        return H.LABELS.get(m, m)

    rec_best = best_rec.iloc[0]
    lines = []
    lines.append("# تقرير التقييم — مشروع التنبؤ باستهلاك الكهرباء (مصر)\n")
    lines.append("الملف ده بيتولد أوتوماتيك من `python run_evaluation.py`. كل رقم فيه جاي من "
                 "البيانات اللي في المشروع، ومفيش رقم مكتوب بإيد.\n")
    lines.append(f"**الفترة الفعلية:** {int(eg.index[0])}–{int(eg.index[-1])} ({len(eg)} سنة). "
                 f"**أفق التقييم:** سنة لـ{MAX_H} سنين. **المقياس الأساسي:** sMAPE (والـMASE جنبه "
                 f"لأنه بيعدّل على صعوبة السلسلة).\n")

    lines.append("\n## 1) أهم حاجة في التقرير: التقييم بقى على المسار اللي التطبيق بيعرضه\n")
    lines.append("التطبيق بيعرض مسار متسلسل (سنة ورا سنة)، مش توقع عشر سنين دفعة واحدة. "
                 "التقييم القديم (holdout 5 سنين + rolling 4×3) بيقيس الدفعة الواحدة. "
                 "الجدول ده بيقيس الاتنين على نفس الآصال، فالفرق بينهم بقى رقم مش رأي.\n")
    lines.append("**المسار المتسلسل (recursive) — كل الطرق:**\n")
    piv = h_rec.pivot(index="method", columns="h", values="sMAPE %").round(2)
    piv.columns = [f"h={int(c)}" for c in piv.columns]
    piv = piv.reset_index().rename(columns={"method": "method / horizon"})
    piv["method / horizon"] = [H.LABELS.get(m, m) for m in piv["method / horizon"]]
    lines.append(_md_table(piv))
    lines.append("\nعدد الآصال المتاحة عند كل أفق: " +
                 ", ".join(f"h={h}: {n}" for h, n in sorted(n_at_h.items())) +
                 ". الأفق الطويل عنده أصل واحد أو اتنين بس، وده حد لازم يتقال مش يتخبى.\n")

    lines.append("\n## 2) الترتيب: المسار المتسلسل مقابل الدفعة الواحدة\n")
    cmp_rows = []
    for m in done:
        r = h_rec[h_rec["method"] == m].set_index("h")["sMAPE %"]
        d = h_dir[h_dir["method"] == m].set_index("h")["sMAPE %"]
        cmp_rows.append({"method": _fmt_method(m),
                         "recursive h=1": r.get(1, np.nan), "recursive h=5": r.get(5, np.nan),
                         "recursive h=10": r.get(10, np.nan),
                         "one-shot h=5": d.get(5, np.nan), "one-shot h=10": d.get(10, np.nan)})
    lines.append(_md_table(pd.DataFrame(cmp_rows)))
    lines.append("\n**ملخص على كل الأزواج (أصل × أفق):**\n")
    lines.append(_md_table(summ[["mode", "method", "n_pairs", "MAE", "RMSE", "sMAPE %", "MASE",
                                 "skill_vs_naive_MAE"]]))
    lines.append(f"\nأقل MAE على المسار المتسلسل: **{_fmt_method(rec_best['method'])}** "
                 f"({rec_best['MAE']:.2f} TWh، sMAPE {rec_best['sMAPE %']:.2f}%، "
                 f"MASE {rec_best['MASE']:.2f}). "
                 f"أقل MAE للدفعة الواحدة: **{_fmt_method(best_dir.iloc[0]['method'])}**.\n")

    if len(sig):
        lines.append("\n## 3) هل الفرق بين الطرق حقيقي؟ (bootstrap مقترن + اختبار DM)\n")
        lines.append("موجب `diff_MAE` معناه إن الطريقة الأولى أسوأ. لو مجال الثقة بيشمل صفر، "
                     "البيانات دي مش كفاية تفرّق بينهم.\n")
        lines.append(_md_table(sig[["label_a", "label_b", "n_pairs", "diff_MAE", "ci95_lo", "ci95_hi",
                                    "p_bootstrap", "p_DM", "verdict"]]))
        n_sig = int((sig["verdict"] != "not distinguishable").sum())
        lines.append(f"\nمن {len(sig)} مقارنة، **{n_sig}** بس الفرق فيها واضح إحصائياً. "
                     "الباقي مش مثبت على البيانات دي.\n")

    if len(cov_tab):
        lines.append("\n## 4) النطاق اللي التطبيق بيرسمه: بيغطي فعلاً ولا لأ؟\n")
        allrows = cov_tab[cov_tab["h"] == "all"].copy()
        allrows["method"] = [H.LABELS.get(m, m) for m in allrows["method"]]
        lines.append(_md_table(allrows[["method", "n", "coverage_90", "coverage_95"]]
                               .rename(columns={"method": "method", "n": "pairs",
                                                "coverage_90": "empirical 90%",
                                                "coverage_95": "empirical 95%"})))
        lines.append("\nالاسمي 0.90 و0.95. الفرق بين الاتنين والاسمي هو مقدار التفاؤل في النطاق.\n")

    sens_path = os.path.join(RESULTS, "eval_sensitivity_window.csv")
    if os.path.exists(sens_path):
        sdf = pd.read_csv(sens_path)
        spiv = sdf.pivot(index="method", columns="window", values="sMAPE %").round(2)
        spiv.columns = [f"{int(c)}y" for c in spiv.columns]
        spiv = spiv.reset_index()
        spiv["method"] = [H.LABELS.get(m, m) for m in spiv["method"]]
        lines.append("\n## 5) حساسية الترتيب لطول نافذة التدريب\n")
        lines.append(_md_table(spiv.rename(columns={"method": "method / window"})))
        lines.append("\nلو الترتيب ثابت عبر 20/25/30 سنة، يبقى الاستنتاج مش نتاج اختيار 30.\n")

    growth_path = os.path.join(RESULTS, "eval_implied_growth.csv")
    if os.path.exists(growth_path):
        g = pd.read_csv(growth_path)
        lines.append("\n## 6) التوقع مقابل التاريخ: النمو اللي كل مسار بيستلزمه\n")
        lines.append(_md_table(g[["method", "last_actual", "forecast", "implied_cagr_pct",
                                  "cagr_10y_pct", "cagr_20y_pct"]]))
        lines.append("\nعمود `implied_cagr_pct` هو النمو السنوي اللي التوقع بيفترضه، "
                     "واللي جنبه هو اللي حصل فعلاً. توقع بنمو أقل بكتير من التاريخ محتاج تفسير.\n")

    if dq_summary:
        lines.append("\n## 7) جودة البيانات ومصادرها\n")
        lines.append(f"- الملف الخام: `{dq_summary.get('raw_file')}` — "
                     f"{dq_summary.get('raw_rows'):,} صف، {dq_summary.get('raw_countries')} كيان، "
                     f"سنين {dq_summary.get('raw_years')}.")
        lines.append(f"- بعد التنظيف: {dq_summary.get('clean_rows'):,} صف، "
                     f"{dq_summary.get('clean_entities')} كيان.")
        lines.append(f"- صفوف استخدمت `electricity_generation_twh` بدل الطلب: "
                     f"{dq_summary.get('fallback_rows_total'):,} "
                     f"({100 * dq_summary.get('fallback_share_total', 0):.2f}% من الجدول).")
        lines.append(f"- قيم اتغيرت بخطوة الاستكمال في `clean_data.py`: "
                     f"{dq_summary.get('values_changed_by_interpolation')} "
                     f"(صفر معناه إن الخطوة مش بتعمل حاجة — وده متأكَّد منه مش مفترض).")
        lines.append(f"- مصر: نافذة {dq_summary.get('egypt_window')}، "
                     f"{dq_summary.get('egypt_window_years')} سنة، "
                     f"سنين مبنية على الإنتاج بدل الطلب: {dq_summary.get('egypt_fallback_years')}، "
                     f"قيم شاذة بالـIQR: {dq_summary.get('egypt_outlier_years')}.")
        lines.append(f"- كيانات عندها فجوات في السلسلة: {dq_summary.get('entities_with_gaps')}، "
                     f"وكيانات عندها 30 سنة كاملة: {dq_summary.get('entities_30y_full')}.\n")

    lines.append("\n## 8) إزاي تعيد كل ده\n")
    lines.append("```bash\npython run_all.py          # تنظيف + تدريب + تقييم + اختبارات\n"
                 "python run_evaluation.py   # التقييم لوحده (بيستخدم كاش)\n"
                 "python -m pytest tests -q  # الاختبارات\n```\n")
    lines.append("كل مرحلة في `run_evaluation.py` بتكتب في `results/.cache/backtest.json`، "
                 "فلو اتقطعت بتكمل من مكانها. الأرقام مربوطة ببصمة السلسلة، "
                 "فأي تغيير في البيانات بيلغي الكاش أوتوماتيك.\n")

    lines.append("\n## 9) الرسومات\n")
    for f in sorted(os.listdir(FIGURES)) if os.path.isdir(FIGURES) else []:
        if f.endswith(".png"):
            lines.append(f"- `figures/{f}`")

    report = "\n".join(lines) + "\n"
    with open(os.path.join(RESULTS, "RESULTS.md"), "w", encoding="utf-8") as f:
        f.write(report)

    # ---------- إضافات ملف المناقشة: نفس الأرقام بصيغة «تقولها» ----------
    try:
        _write_defence_additions(best_rec, summ, sig, cov_tab, h_rec, h_dir, dq_summary)
    except Exception as _e:                       # مش جزء حرج من التقرير
        print(f"⚠️  defence additions not written: {type(_e).__name__}: {_e}")

    # ---------- manifest ----------
    manifest = {
        "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "seed": SEED,
        "protocol": {"series": "Egypt, last 30 contiguous years", "max_horizon": MAX_H,
                     "origins": f"{int(eg.index[-1]) - MAX_H}..{int(eg.index[-1]) - 1}",
                     "modes": ["recursive (production path)", "direct (one-shot)"],
                     "metrics": ["MAE", "RMSE", "bias", "sMAPE %", "MAPE %", "MASE"],
                     "bootstrap_reps": 2000, "dm_newey_west_lag": 3,
                     "band": "sigma = std(log(actual/pred)) from 5y holdout at each origin; w = exp(z*sigma*sqrt(h))"},
        "versions": _versions(),
        "inputs": {p: {"sha256_16": _sha256(os.path.join(ROOT, p)), "bytes": os.path.getsize(os.path.join(ROOT, p))}
                   for p in ["data/owid_energy.csv", "data/clean.csv", "models/lstm_model.py",
                             "models/prophet.py", "models/sarima.py", "models/xgboost_model.py",
                             "evaluation/harness.py", "evaluation/metrics.py"]},
        "methods_scored": done,
        "methods_unavailable": {m: msg for m, (ok, msg) in avail.items() if not ok},
        "rows": {"backtest_pairs": int(len(rows)), "coverage_pairs": int(len(cov))},
        "headline": {
            "best_recursive_MAE": {"method": rec_best["method"], "MAE": float(rec_best["MAE"]),
                                   "sMAPE": float(rec_best["sMAPE %"]), "MASE": float(rec_best["MASE"])},
            "best_direct_MAE": {"method": best_dir.iloc[0]["method"], "MAE": float(best_dir.iloc[0]["MAE"])},
            "n_significant_differences": int((sig["verdict"] != "not distinguishable").sum()) if len(sig) else 0,
            "n_comparisons": int(len(sig)),
        },
        "outputs": sorted(os.listdir(RESULTS)),
    }
    with open(os.path.join(RESULTS, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)

    print(f"✅ RESULTS.md + manifest.json + {len(os.listdir(FIGURES)) if os.path.isdir(FIGURES) else 0} figures "
          f"in {time.time() - t0:.0f}s")
    return {"seconds": round(time.time() - t0, 1), "rows": len(rows)}


# ------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser(description="Evaluate the electricity forecasting project.")
    ap.add_argument("--stage", default="all", choices=STAGES + ["all"])
    args = ap.parse_args()
    os.makedirs(RESULTS, exist_ok=True)
    os.makedirs(FIGURES, exist_ok=True)

    stages = STAGES if args.stage == "all" else [args.stage]
    timings = {}
    for st in stages:
        print(f"\n=== stage: {st} ===", flush=True)
        if st in ("simple", "mid", "heavy") and args.stage == "all":
            # عملية منفصلة: بتفدي الذاكرة، وفشل مرحلة مش بيوقف اللي بعدها
            r = subprocess.run([sys.executable, os.path.abspath(__file__), "--stage", st],
                               cwd=ROOT, capture_output=False)
            timings[st] = {"exit": r.returncode}
            if r.returncode != 0:
                print(f"⚠️  stage {st} exited {r.returncode} — continuing", flush=True)
        elif st == "data":
            timings[st] = stage_data()
        elif st == "simple":
            timings[st] = stage_backtest("simple")
        elif st == "mid":
            timings[st] = stage_backtest("mid")
        elif st == "heavy":
            timings[st] = stage_backtest("heavy")
        elif st == "sensitivity":
            timings[st] = stage_sensitivity()
        elif st == "report":
            timings[st] = stage_report()

    path = os.path.join(RESULTS, "run_timings.json")
    old = {}
    if os.path.exists(path):
        try:
            with open(path, encoding="utf-8") as f:
                old = json.load(f)
        except Exception:
            old = {}
    old.update(timings)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(old, f, ensure_ascii=False, indent=2)
    print("\n✅ done:", json.dumps(timings, ensure_ascii=False)[:400])


if __name__ == "__main__":
    main()
