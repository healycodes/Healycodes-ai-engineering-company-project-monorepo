# Evaluation report: revenue forecast

Ticket: should the monthly revenue model move to staging?

**Diagnosis: moderate overfitting.** The model makes much smaller mistakes on the months it trained on than on new ones, and more data does not close the gap. It is still useful: on new months it is wrong by 4.6% of an average month.

**Recommendation: simplify the model before staging.** Use shallower trees and drop two weak features (see [Corrective action](#3-what-should-be-fixed)).

| Question in the ticket | Answer |
| --- | --- |
| Underfitting, overfitting or well fitted? | **Overfitting**, moderate. New months give 1.9 times the training error |
| How stable is it? | RMSE of **36,604 ± 7,098 USD** over 5 folds. It gets steadier with more history |
| What is the fix? | Maximum tree depth of 3, without `lag_1` and `rolling_std_12` |

Run it again from the repository root:

```bash
uv sync
uv run python scripts/evaluate_sales_forecast.py
uv run pytest
```

Every number here is in [`evaluation_metrics.json`](./evaluation_metrics.json). Everything uses only 2016–2023. The test years, 2024 and 2025, were not used to choose anything.

## 1. Underfitting or overfitting?

![Learning curve](./learning_curve.png)

The model trains on 12 to 60 months and is always checked on the same 24 months, 2022 and 2023. Those two years cover one weak and one strong year of growth.

| Months of training | Training RMSE | Validation RMSE | Times higher |
| --- | --- | --- | --- |
| 12 | 46,720 | 67,082 | 1.4 |
| 36 | 21,442 | 37,649 | 1.8 |
| 48 | 18,922 | 32,606 | 1.7 |
| 60 | 16,969 | 31,389 | 1.8 |

- **It is not underfitting.** Training error is low: about 2% of an average month (800,233 USD).
- **It is not well fitted.** The two lines never meet. From 48 months on, validation error almost stops falling while training error keeps going down.
- **It is overfitting.** The gap is wide and stays open.

**Is the gap only because the years change?** No. With all 84 months, the model misses the months it saw by 15,994 USD. If each month is predicted only by the trees that did not see it, the error on those *same* months is 29,577 USD. The years are the same, so the difference is what the trees memorised.

## 2. How stable is it?

Five folds with `TimeSeriesSplit`. Each one trains on everything before a year and is checked on that year.

| Checked on | Training months | Training RMSE | Validation RMSE | Validation MAE | Average error with sign |
| --- | --- | --- | --- | --- | --- |
| 2019 | 24 | 27,794 | 48,228 | 34,653 | −2,056 |
| 2020 | 36 | 20,031 | 35,683 | 27,118 | +8,658 |
| 2021 | 48 | 16,556 | 36,763 | 33,234 | −7,192 |
| 2022 | 60 | 16,969 | 32,985 | 30,707 | +20,299 |
| 2023 | 72 | 16,690 | 29,363 | 24,586 | −12,704 |
| **Mean ± standard deviation** | | **19,608 ± 4,796** | **36,604 ± 7,098** | **30,060 ± 4,190** | |

- **It improves with history.** The worst fold is the one with only 24 months of training.
- **It beats the simple guess.** "The same as this month last year" gives 54,076 ± 16,951 USD.
- **It leans to one side each year.** Growth alternates between about 1% and 7%, as the briefing says. The model predicts too high in weak years (2020, 2022) and too low in strong ones (2019, 2021, 2023).

### No information from the future

- Months stay in order in every fold. The code stops if they do not.
- Features are calculated **inside** each fold, from a series cut at the end of that part.
- A test multiplies all the revenue after the boundary by 10 and checks that the training rows do not change.

The table predicts **one month ahead**, which is how the model is used: when it predicts May, April is already known. In the strictest check, the model predicts the 12 months of a fold without knowing any of them. The RMSE is then 43,214 ± 7,599 USD.

## 3. What should be fixed?

The cause is a model with too much freedom for 84 rows: trees grow until each leaf holds two months, and two of the six features add little. So three simpler versions were tested on the same folds.

| Version | Training RMSE | Validation RMSE | Times higher |
| --- | --- | --- | --- |
| Current model | 19,608 | 36,604 ± 7,098 | 1.87 |
| Shallow trees | 22,118 | 33,549 ± 6,440 | 1.52 |
| Fewer features | 21,183 | 33,692 ± 5,453 | 1.59 |
| **Both** | 24,301 | **33,188 ± 5,359** | **1.37** |

**Action:**

1. Set `max_depth=3` and `max_features=1.0` in `train_model()`.
2. Remove `lag_1_scaled` and `rolling_std_12_scaled` from `FEATURES`. Keep `lag_12_scaled`, `rolling_mean_3_scaled`, `month_sin` and `month_cos`.
3. Run the training script once on 2024–2025. Promote the new version only if it is not worse than the current one there (RMSE 33,467 USD).

**Why not the usual answers:**

- **More data:** from 48 to 60 months the validation error only fell 4%, and the company gets just 12 new rows a year.
- **More complexity:** it would make the memorising worse.

**How sure is it?** The gap clearly shrinks. The error drops 9%, but that is less than the variation between folds, and most of it comes from the first two folds and the last one. In 2021 and 2022 the two versions are almost equal. The model is not changed here: this ticket asks for the evaluation, and the change needs approval.

## 4. Which metric matters most?

| Metric | Training | Validation |
| --- | --- | --- |
| MAE | 15,526 ± 2,347 | 30,060 ± 4,190 |
| **RMSE (primary)** | 19,608 ± 4,796 | **36,604 ± 7,098** |

Both are in USD of `revenue_usd`, averages of the 5 folds.

**RMSE is the primary metric.** The briefing says Laura must tell a normal slow month, such as August, from a drop that needs attention. Many small errors do not get in her way. One big error does: it can hide a real drop or raise a false alarm. RMSE gives big errors more weight, and MAE treats every dollar the same. RMSE is also the square root of the MSE that the briefing asks for.

MAE stays as the second number because it is easier to explain: "on average we are wrong by about 30,000 USD".

**Too high or too low?** The briefing does not put a price on either. For Laura, predicting **too high** looks more expensive, because she would commit a budget to money that does not arrive. Predicting too low mostly delays a decision. That makes weak growth years, such as 2022 (+20,299 USD a month), the ones to watch.

## Limits

- The data is synthetic and very regular. Real revenue will give larger errors.
- Five folds are few, so the ± values are approximate.
- The four versions were compared on the same folds, so the best one looks slightly better than it is. That is why step 3 exists.
