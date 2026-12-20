
Ten origins, 55 (origin, horizon) pairs per method. Every horizon 1–10 is covered,
but not equally: horizon 10 has **one** origin, horizon 1 has **ten**. The `n` column
in `results/eval_horizon_recursive.csv` reports this, and the report says it in words.
A ranking at horizon 10 rests on one path and should be read that way.

### 5.3 Metrics (`evaluation/metrics.py`)

With error `e = y − ŷ`, over `n` points:

* `MAE = mean|e|` — the average miss, in TWh
* `RMSE = sqrt(mean e²)` — same units, weights large misses
* `bias = mean(ŷ − y)` — systematic over- or under-forecast
* `sMAPE = 100 · mean(2|e| / (|y| + |ŷ|))` — bounded, scale-free, and the metric the
  app already reports
* `MAPE = 100 · mean(|e| / y)` — familiar, defined here because all actuals are positive
* `MASE = MAE / scale` — scale is the in-sample naive error of the same training
  window, so MASE < 1 means "better than tomorrow equals today" and values are
  comparable across origins and horizons
* `skill = 1 − MAE_method / MAE_naive` on matched pairs — the number to quote aloud
  ("37% less error than naive")

### 5.4 Significance (`evaluation/significance.py`)

Differences between methods are computed on **matched** (origin, horizon) pairs, then:

* **Paired bootstrap**, 2,000 resamples, seed 42: percentile 95% interval on the
  difference in mean absolute error. An interval containing zero means this data does
  not separate the two methods.
* **Diebold–Mariano** on the loss differential with a Newey–West variance (lag 3),
  because errors from the same origin at different horizons are correlated. The
  p-value uses the normal approximation.

This is the honest version of the caveat that already appears in the defence note
("2.78% versus 3.09% on five points is not a meaningful difference"): it is now
measured per pair instead of asserted in general.

### 5.5 Interval coverage (`results/eval_coverage.csv`)

The app draws a band `w = exp(z · σ · √h)` around the forecast, where `σ` is the
standard deviation of `log(actual/pred)` on the five-year holdout at that origin
(z = 1.645 for the 90% band, 1.96 for the 95% band). Coverage asks a simple question:
of the times a band was drawn, how often did the actual value fall inside? Nominal
90% and 95% are compared with the empirical rates per horizon.

### 5.6 Sensitivity (`evaluation/sensitivity.py`)

* Same five-year holdout with 20, 25 and 30-year training windows — does the ranking
  depend on the window length?
* Implied growth: the annual growth rate each ten-year path assumes, next to the
  realised growth of the last 10 and 20 years. A forecast that assumes 1.6% growth in
  a country that grew 3–4% for two decades needs a reason.

### 5.7 No leakage

Three rules, each checked mechanically in `tests/test_all.py`:

1. A forecast for year `Y` from origin `O` uses data up to `O` only. The test truncates
   the series after `O` and confirms the predictions for `O+1, O+2` do not move.
2. The MASE scale is computed on the training window only.
3. The band's `σ` at origin `O` comes from a holdout ending at `O`.
4. "Best model" selection in the app (`app.best_egy`) uses only data before the test
   period.

## 6. Limitations, stated rather than hidden

* 30 annual points. Any model trained on 20–25 of them is fitting a very short series;
  LSTM in particular is barely inside its operating range.
* Annual data has no seasonality, so SARIMA's seasonal part and Prophet's yearly
  seasonality are correctly disabled — which also means two of the four trained
  models are simpler than their names suggest.
* Horizon-10 results rest on one origin (2015).
* No exogenous variables: no price, weather, population or policy. Every method is
  extrapolation of the series' own history.
* Four of Egypt's 30 points use generation as a proxy for demand.
* The LSTM is seed-dependent by nature; the seed is fixed at 42 and the determinism
  test re-runs a fit to confirm identical output on this environment.

## 7. Reproducibility

```bash
python run_all.py          # clean data -> train -> evaluation -> tests
python run_evaluation.py   # evaluation only (resumes from cache)
python -m pytest tests -q  # tests only
