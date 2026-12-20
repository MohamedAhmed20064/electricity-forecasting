"""سيناريوهات النمو: النمو التاريخي بدل رقم واحد.

Growth scenarios from the series' own history, next to the model's implied path.

A ten-year forecast is easier to defend when it is set against what the series
actually did. This module computes the realised CAGR over the last 10, 20 and 30
years, projects the last actual value along each of them, and puts the model's own
path next to them. If the model assumes less growth than every historical window,
that is a finding to state, not a detail to hide.

Nothing here trains a model. The model path is read from
results/egypt_forecasts_recursive.csv when it exists, otherwise it is skipped.
"""
from __future__ import annotations

import os

import numpy as np
import pandas as pd

from . import harness as H

ROOT = H.ROOT


def historical_cagr(y, years):
    s = y.iloc[-(years + 1):]
    return float((s.iloc[-1] / s.iloc[0]) ** (1 / (len(s) - 1)) - 1)


def scenarios(df=None, horizons=(10, 20, 29), model_path_csv=None):
    """مسار لكل نافذة تاريخية، جنب مسار الموديل.

    بيرجع (paths, summary): paths = سنة × عمود لكل سيناريو، وsummary = جدول ملخص
    بقيمة 2035 والنمو المفترض لكل واحد.
    """
    y = H.egypt_series(df)
    last_year, last_value = int(y.index[-1]), float(y.iloc[-1])
    horizon = 10
    model_path_csv = model_path_csv or os.path.join(ROOT, "results", "egypt_forecasts_recursive.csv")

    years = np.arange(last_year + 1, last_year + horizon + 1)
    paths = pd.DataFrame({"year": years}).set_index("year")
    rows = []
    for w in horizons:
        g = historical_cagr(y, w)
        label = f"history_{w}y"
        paths[label] = last_value * (1 + g) ** np.arange(1, horizon + 1)
        rows.append({"scenario": label, "growth_pct": round(100 * g, 2),
                     "value_2035": round(float(paths[label].iloc[-1]), 1)})

    if os.path.exists(model_path_csv):
        mp = pd.read_csv(model_path_csv).set_index("year")
        for col in mp.columns:
            if len(mp) != horizon:
                continue
            g = (float(mp[col].iloc[-1]) / last_value) ** (1 / horizon) - 1
            rows.append({"scenario": f"model_{col}", "growth_pct": round(100 * g, 2),
                         "value_2035": round(float(mp[col].iloc[-1]), 1)})
            paths[f"model_{col}"] = mp[col].to_numpy(float)

    summary = pd.DataFrame(rows).sort_values("value_2035").reset_index(drop=True)
    summary.insert(0, "last_actual_year", last_year)
    summary.insert(1, "last_actual", round(last_value, 2))
    return paths, summary
