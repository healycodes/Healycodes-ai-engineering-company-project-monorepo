"""Train and evaluate Nexova's monthly revenue forecast.

Trains on the first 8 years of data/raw/nexova_sales.csv and checks the
prediction on the last 2. Run it from the repository root:

    uv run python scripts/train_sales_forecast.py

How the numbers are read is explained in docs/sales-forecasting.md.
"""

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import normaltest
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_squared_error
from statsmodels.tsa.seasonal import seasonal_decompose

ROOT = Path(__file__).resolve().parents[1]
RAW_PATH = ROOT / "data" / "raw" / "nexova_sales.csv"
PREDICTIONS_PATH = ROOT / "data" / "process" / "sales_forecast_predictions.csv"
METRICS_PATH = ROOT / "data" / "eval" / "sales_forecast_metrics.json"
FORECAST_PLOT = ROOT / "data" / "eval" / "sales_forecast.png"
DECOMPOSITION_PLOT = ROOT / "data" / "eval" / "sales_decomposition.png"

COLUMNS = ["month", "revenue_usd", "active_contracts", "avg_contract_value_usd", "business_line"]
TARGET = "revenue_usd"
TRAIN_YEARS = 8
TEST_YEARS = 2
SEED = 42

# active_contracts and avg_contract_value_usd are left out on purpose:
# multiplied together they give the same month's revenue, so using them
# would hand the model the answer.
FEATURES = ["lag_1_scaled", "lag_12_scaled", "rolling_mean_3_scaled", "rolling_std_12_scaled",
            "month_sin", "month_cos"]


# --- Data ---------------------------------------------------------------

def load_sales(path=RAW_PATH):
    """Return the consolidated monthly revenue, indexed by month."""
    df = pd.read_csv(path, parse_dates=["month"])
    missing = [column for column in COLUMNS if column not in df.columns]
    if missing:
        raise ValueError(f"Missing columns: {missing}")

    df = df[df["business_line"] == "consolidated"].set_index("month").sort_index()
    if df.index.has_duplicates:
        raise ValueError("Some months are repeated.")
    all_months = pd.date_range(df.index.min(), df.index.max(), freq="MS")
    if not df.index.equals(all_months):
        raise ValueError("Some months are missing.")

    # An empty value takes the previous month's, so no future data is used.
    df[TARGET] = df[TARGET].ffill()
    if not (df[TARGET] > 0).all():
        raise ValueError("Every revenue_usd value must be positive.")
    return df


def add_features(df):
    """Add time features that only use months before the one being predicted."""
    out = df[[TARGET]].copy()
    past = out[TARGET].shift(1)

    out["lag_1"] = past
    out["lag_12"] = out[TARGET].shift(12)
    out["rolling_mean_3"] = past.rolling(3).mean()
    out["rolling_mean_12"] = past.rolling(12).mean()
    out["rolling_std_12"] = past.rolling(12).std()

    # Scaling: divide by the average of the last 12 months. A forest cannot
    # predict values above the ones it was trained on, and revenue grows every
    # year. Relative values stay in the same range as the company grows.
    for column in ["lag_1", "lag_12", "rolling_mean_3", "rolling_std_12"]:
        out[f"{column}_scaled"] = out[column] / out["rolling_mean_12"]

    # Sine and cosine place December next to January.
    angle = 2 * np.pi * out.index.month / 12
    out["month_sin"] = np.sin(angle)
    out["month_cos"] = np.cos(angle)

    out["target_scaled"] = out[TARGET] / out["rolling_mean_12"]
    return out


def split_by_years(df):
    """First 8 years for training, last 2 for testing."""
    cutoff = df.index.min() + pd.DateOffset(years=TRAIN_YEARS)
    end = cutoff + pd.DateOffset(years=TEST_YEARS)
    return df[df.index < cutoff], df[(df.index >= cutoff) & (df.index < end)]


# --- Model --------------------------------------------------------------

def train_model(train):
    """Random Forest: see docs/sales-forecasting.md for why not XGBoost."""
    model = RandomForestRegressor(
        n_estimators=500, min_samples_leaf=2, max_features=0.5,
        oob_score=True, random_state=SEED,
    )
    return model.fit(train[FEATURES], train["target_scaled"])


def error_range(model, train):
    """Range that holds 80% of the training errors.

    Uses out-of-bag predictions: each month is predicted only by the trees
    that did not see it, so the range is not too optimistic.
    """
    errors = train["target_scaled"] - model.oob_prediction_
    return errors.quantile([0.1, 0.9]).to_numpy()


def predict(model, data, errors):
    """Predict revenue in USD, with a low and a high value."""
    scaled = model.predict(data[FEATURES])
    scale = data["rolling_mean_12"]
    return pd.DataFrame({
        "predicted": scaled * scale,
        "low": (scaled + errors[0]) * scale,
        "high": (scaled + errors[1]) * scale,
    }, index=data.index)


def forecast_without_updates(model, history, months):
    """Predict many months ahead, feeding each prediction into the next one."""
    revenue = history[[TARGET]].copy()
    for month in months:
        revenue.loc[month, TARGET] = np.nan
        row = add_features(revenue).loc[[month]]
        scaled = model.predict(row[FEATURES])[0]
        revenue.loc[month, TARGET] = scaled * row["rolling_mean_12"].iloc[0]
    return revenue.loc[months, TARGET]


# --- Metrics ------------------------------------------------------------

def gini(actual, predicted):
    """1 = months ranked perfectly from low to high revenue, 0 = no better than chance."""
    def raw(order_by):
        ranked = np.asarray(actual)[np.argsort(-np.asarray(order_by), kind="stable")]
        share = np.cumsum(ranked) / ranked.sum()
        return share.sum() / len(ranked) - (len(ranked) + 1) / (2 * len(ranked))
    return raw(predicted) / raw(actual)


def psi(expected, actual, bins=4):
    """How much a distribution moved. Under 0.1 is stable, over 0.25 is a big change."""
    edges = np.quantile(expected, np.linspace(0, 1, bins + 1))
    edges[0], edges[-1] = -np.inf, np.inf
    expected_share = np.histogram(expected, edges)[0] / len(expected)
    actual_share = np.histogram(actual, edges)[0] / len(actual)
    # Avoids dividing by zero when a group is empty.
    expected_share = np.clip(expected_share, 1e-4, None)
    actual_share = np.clip(actual_share, 1e-4, None)
    return float(np.sum((actual_share - expected_share) * np.log(actual_share / expected_share)))


def mape(actual, predicted):
    return float((abs(actual - predicted) / actual).mean() * 100)


def evaluate(model, train, test, result):
    actual = test[TARGET]
    mse = mean_squared_error(actual, result["predicted"])
    k2 = normaltest(actual - result["predicted"])
    long_range = forecast_without_updates(model, train, test.index)
    inside = actual.between(result["low"], result["high"])
    return {
        "test_months": len(test),
        "mse_usd2": round(mse),
        "rmse_usd": round(mse ** 0.5),
        "rmse_pct_of_average_month": round(mse ** 0.5 / actual.mean() * 100, 2),
        "mape_pct": round(mape(actual, result["predicted"]), 2),
        "gini": round(gini(actual, result["predicted"]), 3),
        "psi_revenue": round(psi(train[TARGET], actual), 3),
        "psi_revenue_scaled": round(psi(train["target_scaled"], test["target_scaled"]), 3),
        "k2_score": round(float(k2.statistic), 3),
        "k2_p_value": round(float(k2.pvalue), 3),
        "months_inside_range": int(inside.sum()),
        "mape_same_month_last_year_pct": round(mape(actual, test["lag_12"]), 2),
        "mape_24_months_ahead_pct": round(mape(actual, long_range), 2),
        "mape_train_out_of_bag_pct": round(
            mape(train["target_scaled"], pd.Series(model.oob_prediction_, train.index)), 2),
    }


# --- Charts -------------------------------------------------------------

def plot_decomposition(train):
    # Multiplicative, because the seasonal swings grow with revenue.
    parts = seasonal_decompose(train[TARGET], model="multiplicative", period=12)
    fig = parts.plot()
    fig.set_size_inches(9, 7)
    fig.tight_layout()
    fig.savefig(DECOMPOSITION_PLOT, dpi=130)
    plt.close(fig)
    seasonal = parts.seasonal.iloc[:12]
    return {f"{month:%b}": round(value, 3) for month, value in seasonal.items()}


def plot_forecast(train, test, result):
    fig, ax = plt.subplots(figsize=(10, 5))
    recent = train[TARGET].iloc[-24:]
    ax.plot(recent.index, recent / 1000, color="0.6", label="Real revenue (training years)")
    ax.fill_between(result.index, result["low"] / 1000, result["high"] / 1000,
                    alpha=0.25, color="tab:blue", label="Expected range (80%)")
    ax.plot(result.index, result["predicted"] / 1000, color="tab:blue", label="Prediction")
    ax.plot(test.index, test[TARGET] / 1000, "o-", color="black", markersize=4,
            label="Real revenue (test years)")
    ax.set_ylabel("Monthly revenue (thousand USD)")
    ax.set_title("Nexova revenue: prediction and real values, 2024-2025")
    ax.legend(loc="upper left")
    ax.margins(y=0.2)
    fig.tight_layout()
    fig.savefig(FORECAST_PLOT, dpi=130)
    plt.close(fig)


def main():
    sales = load_sales()
    raw_train, _ = split_by_years(sales)
    seasonality = plot_decomposition(raw_train)

    train, test = split_by_years(add_features(sales))
    # The first 12 months have no "same month last year", so they only feed the lags.
    model_train = train.dropna()

    model = train_model(model_train)
    result = predict(model, test, error_range(model, model_train))
    metrics = evaluate(model, model_train, test, result)

    PREDICTIONS_PATH.parent.mkdir(parents=True, exist_ok=True)
    result.assign(actual=test[TARGET]).round(2).to_csv(PREDICTIONS_PATH)
    METRICS_PATH.write_text(json.dumps(metrics, indent=2) + "\n")
    plot_forecast(train, test, result)

    print("Seasonality:", seasonality)
    print(json.dumps(metrics, indent=2))
    importance = pd.Series(model.feature_importances_, FEATURES).sort_values(ascending=False)
    print(importance.round(3).to_string())


if __name__ == "__main__":
    main()
