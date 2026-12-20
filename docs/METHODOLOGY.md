# المنهجية — Methodology

> **بالعربي باختصار:** المشروع بيقارن 9 طرق تنبؤ على استهلاك الكهرباء السنوي في مصر (1996–2025).
> التقييم القديم كان بيقيس توقع «الخمس سنين مرة واحدة»، والتطبيق بيعرض مسار «سنة ورا سنة» —
> وده اللي اتصلح هنا: بقى فيه اختبار خلفي بيقيس المسار المعروض نفسه عند كل أفق من سنة لـ10 سنين،
> بمقاييس (MAE, RMSE, sMAPE, MAPE, MASE, bias)، ومقارنة إحصائية (bootstrap مقترن + Diebold–Mariano)
> بتحوّل «الفرق مش معنوي» من كلام لرقم، وتحقّق من تغطية النطاق اللي التطبيق بيرسمه،
> وتحليل حساسية لطول نافذة التدريب. كل رقم في `results/` بيتولد بأمر واحد، ومفيش رقم مكتوب بإيد.

This document describes what the project does, exactly as implemented, and what the
evaluation measures. It is written so that a reader who never runs the code can check
the claims, and a reader who does run it gets the same numbers.

---

## 1. Question and scope

Given one annual series per country, forecast electricity consumption (TWh) up to ten
years ahead, and decide **which forecasting method is worth using on this data**.

Egypt is the only country with the heavy treatment, because it is the only series in
the dataset with 30 contiguous years ending in 2025. Every other entity gets the fast
methods. This is a deliberate choice, stated in the original brief and kept here: 30
annual points cannot support training four models per entity for 247 entities, and
pretending otherwise would produce a comparison that measures noise.

## 2. Data

Source, columns, transformations and the audit of each value's provenance are in
[`DATA_SOURCES.md`](DATA_SOURCES.md). Summary:

* `data/owid_energy.csv` — Our World in Data energy dataset, CC BY, snapshot shipped
  with the project (last data year 2025).
* `data/clean.csv` — built by `data/clean_data.py`: `load = electricity_demand_twh`,
  falling back to `electricity_generation_twh` when demand is missing. 247 entities.
* The modelling series for Egypt is the last 30 contiguous years, **1996–2025**,
  from 53.57 to 244.31 TWh. Four of those 30 points come from the generation
  fallback; `results/data_quality_egypt.csv` lists which years.

## 3. Methods

**Fast methods** (no training; used for every entity):

| Method | Rule |
|---|---|
| Naive | last observed value, repeated |
| Linear drift | slope of the last 11 points, extrapolated, clipped at 0 |
| CAGR | growth rate of the last 6 points, clipped to ±10%/yr |
| Holt damped | additive damped trend ETS, parameters estimated |
| Ensemble (fast) | mean of linear drift and Holt damped |

**Trained methods** (Egypt only; hyperparameters as in `models/`):

| Method | Implementation |
|---|---|
| SARIMA | `SARIMAX(order=(1,1,1))`, no seasonal term (annual data has no estimable seasonality) |
| Prophet | trend only: yearly/daily/weekly seasonality disabled |
| XGBoost | 150 trees, depth 4, lr 0.05, on **first differences** with year, three lagged differences and lagged level as features |
| LSTM | 16-unit LSTM, lookback 5, 200 epochs, on standardised **first differences**, predictions cumulated onto the last actual |
| Mean of the four | arithmetic mean of the four one-step forecasts |

Two of those choices are corrections, not defaults, and they are the most defensible
part of the project: the LSTM and XGBoost both forecast the **annual change** rather
than the level, because a level-trained tree cannot extrapolate past its training
range (it returns a flat line) and a level-trained network on a trending series
collapses. See `docs/defence_note.md` for the diagnosis.

## 4. Two kinds of forecast path

* **One-shot (direct)**: one fit produces all *h* years at once.
* **Recursive (production)**: forecast one year, append it as if it were data,
  forecast the next year from that. This is what the app displays
  (`app.forecast_path`), and it is what the ten-year chart, the map, the country
  race, the confidence band and the shock simulator all read.

The original evaluation (five-year holdout, 4×3 rolling) scored the one-shot path. The
displayed object was therefore unmeasured. That gap is what the new backtest closes.

## 5. Evaluation protocol

### 5.1 Existing (kept, unchanged)

* **Holdout**: train 1996–2020, forecast 2021–2025 in one shot.
* **Rolling**: four folds of three years, each trained only on data before its fold.

These stay in `results/egypt_metrics.csv` and in the app's two evaluation tabs, so
nothing that was already shown to a reader changes.

### 5.2 New: expanding-origin backtest (`evaluation/backtest.py`)

For every origin year `O` from 2015 to 2024:
