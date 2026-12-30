# Sales forecasting model

Answer to Finance's question: can monthly revenue be predicted well enough to build a dashboard on it?

**Yes.** On the two years the model never saw (2024 and 2025), the prediction was wrong by 3.0% on average, about 33,000 USD in a typical month. Guessing "the same as this month last year" is wrong by 5.0%.

![Prediction and real revenue](../data/eval/sales_forecast.png)

## Run it

From the repository root:

```bash
uv sync
uv run python scripts/train_sales_forecast.py
uv run pytest
```

| Output | Path |
| --- | --- |
| Prediction chart with its range | `data/eval/sales_forecast.png` |
| Trend, seasonality and residual chart | `data/eval/sales_decomposition.png` |
| Metrics | `data/eval/sales_forecast_metrics.json` |
| Prediction for each test month | `data/process/sales_forecast_predictions.csv` |

## Data

`data/raw/nexova_sales.csv`, provided with the course briefing: 120 `consolidated` months from 2016-01 to 2025-12, synthetic, with no personal data. Nothing is missing. The loader stops if a month is missing or a value is not positive, and fills an empty value with the previous month's.

The decomposition uses only the training years and matches the briefing:

| Pattern | Briefing | Found |
| --- | --- | --- |
| August | 15–25% below average | 22% below |
| January and February | 15–20% above average | 20% and 19% above |
| Other months | within ±5% | between 5% below and 1% above |
| Yearly growth | between 1% and 7% | between 0.5% and 7.3% |

## Features

| Feature | What it tells the model |
| --- | --- |
| `lag_1` | Last month |
| `lag_12` | The same month last year. By far the most useful one |
| `rolling_mean_3`, `rolling_std_12` | Recent level and how much it moves |
| `month_sin`, `month_cos` | Time of year, with December next to January |

- **Only past data.** Every rolling value is shifted one month before it is calculated. A test multiplies the present and future by 10 and checks that the features do not change.
- **Scaling.** The money features and the target are divided by the average of the previous 12 months. A forest cannot predict above the values it was trained on, and revenue grows each year, so it needs relative values.
- **Two columns left out.** `active_contracts` × `avg_contract_value_usd` equals the same month's revenue. Using them would give the model the answer.

The training period is 2016–2023. Its first 12 months have no "same month last year", so the model learns from the other 84.

## Why Random Forest and not XGBoost

- **Little data:** 84 rows. XGBoost corrects its own errors step by step and can easily learn noise with so few rows.
- **Easy to explain:** "the average of 500 decision trees" makes sense to Finance.
- **Little tuning:** the settings were chosen once, before looking at the test years.
- **Free error check:** each tree skips some months, so the model can be tested on them. The expected range comes from there.

XGBoost might be slightly more accurate. That was not tested.

## Results on 2024 and 2025

| Metric | Value | What it means |
| --- | --- | --- |
| **MSE** | 1,120,054,012 USD² | Average squared error. Big mistakes count much more |
| RMSE | 33,467 USD (3.5% of an average month) | The square root of the MSE, back in dollars |
| Average error (MAPE) | 3.0% | The easiest one to share with Finance |
| **Gini** | 0.876 | How well the model ranks months from high to low. 1 is perfect, 0 is chance |
| **PSI**, revenue | 3.568 | How much the values moved since training. Over 0.25 is a big change |
| PSI, scaled revenue | 0.142 | The same, without company growth. Between 0.1 and 0.25 is a moderate change |
| **K2 Score** | 1.372 (p = 0.504) | Checks whether the errors look like normal random noise. A p-value over 0.05 gives no sign that they don't |

**Why a low MSE is not enough.** It is one average, so it does not show whether the model can tell a slow month from a good one (Gini), whether today's data still looks like the training data (PSI), or whether the errors hide a pattern (K2). It is also in squared dollars, which nobody can read directly.

Notes:

- **MSE as a percentage:** squared dollars cannot be divided by dollars, so the percentage uses the RMSE.
- **PSI on revenue** is high because the company grew, not because something broke. This is why the model works with scaled values. With only 24 test months, PSI is a rough signal.
- **Business-line mix:** the briefing asks to report whether it changed. The dataset only has `consolidated` rows, so this cannot be measured yet.
- **K2 Score** is read as D'Agostino's K² test on the errors.

## The expected range

The shaded area should hold about 80% of the months. It held 21 of 24 (88%). The three outside were January 2024 (below), December 2024 and March 2025 (above).

For Laura: a month inside the area is normal, even a low August. A month below it deserves a look.

## Limits

- The main result predicts **one month ahead**, using the real revenue of the month before. Predicting all 24 months at once, with no updates, gives an average error of 3.3%.
- The data is synthetic and very regular. Expect larger errors with real revenue.
- The model only knows past revenue. It cannot foresee a lost client or a crisis.
- Retrain once a year, or sooner if several months in a row fall outside the range.
