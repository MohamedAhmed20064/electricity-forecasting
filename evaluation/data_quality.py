"""جودة البيانات ومصادرها — تقرير بيتولد من الملفات نفسها، مش من الذاكرة.

Data-quality and provenance audit, computed from the files themselves.

What it checks, and why each one is worth a line in the report:

* Provenance of every value the app plots: was `electricity_demand_twh` present, or
  did the pipeline fall back to `electricity_generation_twh`? Demand and generation
  are not the same quantity, and a reader is entitled to know how many points in a
  series are one and how many are the other.
* Whether the "interpolation" step in data/clean_data.py actually changes anything.
  Rows without a value are dropped before the interpolation is applied, so it should
  be a no-op; this checks that instead of assuming it.
* Gaps and coverage per entity, and how many entities survive the app's filter.
* The exact 30-year window the app uses for Egypt, with the provenance of each year.

Outputs: results/data_quality.csv, results/data_quality_egypt.csv and
results/data_quality_summary.json.
"""
from __future__ import annotations

import json
import os

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data", "owid_energy.csv")
CLEAN = os.path.join(ROOT, "data", "clean.csv")
OUT = os.path.join(ROOT, "results")


def _provenance_frame():
    """صف لكل (كيان، سنة) مع مصدر القيمة: demand أصلي ولا generation بديل."""
    raw = pd.read_csv(RAW, usecols=["country", "year", "iso_code", "population", "gdp",
                                    "electricity_demand_twh", "electricity_generation_twh"])
    raw["has_demand"] = raw["electricity_demand_twh"].notna()
    raw["has_gen"] = raw["electricity_generation_twh"].notna()
    raw["used_fallback"] = (~raw["has_demand"]) & raw["has_gen"]
    raw["load_raw_src"] = raw["electricity_demand_twh"].fillna(raw["electricity_generation_twh"])
    return raw


def audit():
    os.makedirs(OUT, exist_ok=True)
    raw = _provenance_frame()
    clean = pd.read_csv(CLEAN)

    # 1) هل خطوة الاستكمال في clean_data.py بتغيّر أي قيمة فعلاً؟
    # clean.csv فيه عمود load_raw أصلاً، فبنسمي عمود المصدر باسم مختلف
    clean = clean.drop(columns=[c for c in ("load_raw",) if c in clean.columns])
    merged = clean.merge(raw[["country", "year", "load_raw_src", "used_fallback"]],
                         on=["country", "year"], how="left")
    changed = int((~np.isclose(merged["load"], merged["load_raw_src"])).sum())
    no_provenance = int(merged["load_raw_src"].isna().sum())

    # 2) تغطية كل كيان + الفجوات + استخدام البديل داخل آخر 30 سنة
    rows = []
    for country, g in merged.groupby("country"):
        g = g.sort_values("year")
        years = g["year"].to_numpy()
        gaps = int(np.sum(np.diff(years) > 1)) if len(years) > 1 else 0
        tail = g.tail(30)
        rows.append({
            "country": country,
            "iso_code": g["iso_code"].dropna().iloc[0] if g["iso_code"].notna().any() else "",
            "first_year": int(years[0]), "last_year": int(years[-1]),
            "n_years": int(len(years)), "n_gaps": gaps,
            "window_years": int(len(tail)),
            "window_first": int(tail["year"].iloc[0]), "window_last": int(tail["year"].iloc[-1]),
            "fallback_in_window": int(tail["used_fallback"].fillna(False).sum()),
            "fallback_share_in_window": round(float(tail["used_fallback"].fillna(False).mean()), 4),
            "outliers_in_window": int(tail["is_outlier"].fillna(False).sum()),
            "has_population": bool(tail["population"].notna().any()),
            "has_gdp": bool(tail["gdp"].notna().any()),
        })
    dq = pd.DataFrame(rows).sort_values("country")
    dq.to_csv(os.path.join(OUT, "data_quality.csv"), index=False)

    # 3) مصر: مصدر كل سنة في نافذة الـ30 سنة اللي التطبيق بيستخدمها
    eg = merged[merged["country"] == "Egypt"].sort_values("year").tail(30)
    eg_out = eg[["year", "load", "used_fallback", "is_outlier", "population", "gdp"]].copy()
    eg_out["source"] = np.where(eg_out["used_fallback"].fillna(False), "generation (fallback)", "demand")
    eg_out.to_csv(os.path.join(OUT, "data_quality_egypt.csv"), index=False)

    summary = {
        "raw_file": os.path.relpath(RAW, ROOT),
        "raw_rows": int(len(raw)),
        "raw_countries": int(raw["country"].nunique()),
        "raw_years": [int(raw["year"].min()), int(raw["year"].max())],
        "clean_rows": int(len(clean)),
        "clean_entities": int(clean["country"].nunique()),
        "clean_years": [int(clean["year"].min()), int(clean["year"].max())],
        "values_changed_by_interpolation": changed,
        "values_without_provenance": no_provenance,
        "fallback_rows_total": int(raw["used_fallback"].sum()),
        "fallback_share_total": round(float(raw["used_fallback"].mean()), 4),
        "entities_with_gaps": int((dq["n_gaps"] > 0).sum()),
        "entities_30y_full": int((dq["window_years"] == 30).sum()),
        "entities_last_year_2025": int((dq["last_year"] == int(raw["year"].max())).sum()),
        "egypt_window": [int(eg_out["year"].min()), int(eg_out["year"].max())],
        "egypt_window_years": int(len(eg_out)),
        "egypt_fallback_years": int(eg_out["used_fallback"].fillna(False).sum()),
        "egypt_outlier_years": int(eg_out["is_outlier"].fillna(False).sum()),
        "egypt_first_value": round(float(eg_out["load"].iloc[0]), 3),
        "egypt_last_value": round(float(eg_out["load"].iloc[-1]), 3),
    }
    with open(os.path.join(OUT, "data_quality_summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    return summary, dq, eg_out


if __name__ == "__main__":
    s, _, _ = audit()
    print(json.dumps(s, ensure_ascii=False, indent=2))