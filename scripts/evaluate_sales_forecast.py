"""Evaluate Nexova's revenue forecast before it goes to staging.

Uses only the 8 training years: time-ordered cross-validation, a learning
curve and a comparison of corrective actions. Run it from the repository root:

    uv run python scripts/evaluate_sales_forecast.py

The diagnosis is explained in data/eval/evaluation_report.md.
"""

import json

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.model_selection import TimeSeriesSplit

import train_sales_forecast as forecast

RESULTS_PATH = forecast.ROOT / "data" / "eval" / "evaluation_metrics.json"
CURVE_PLOT = forecast.ROOT / "data" / "eval" / "learning_curve.png"

TARGET = forecast.TARGET
FOLDS = 5
FOLD_MONTHS = 12  # each fold is checked on one full calendar year
CURVE_CHECK_MONTHS = 24  # one strong and one weak growth year

# Settings of the model under evaluation (train_sales_forecast.train_model).
CURRENT = {"n_estimators": 500, "min_samples_leaf": 2, "max_features": 0.5}
# Shallower trees. With few columns left, each split may look at all of them.
SHALLOW = {"n_estimators": 500, "min_samples_leaf": 2, "max_features": 1.0, "max_depth": 3}
FEWER_FEATURES = ["lag_12_scaled", "rolling_mean_3_scaled", "month_sin", "month_cos"]

OPTIONS = {
    "current": (CURRENT, forecast.FEATURES),
    "shallow_trees": (SHALLOW, forecast.FEATURES),
    "fewer_features": (CURRENT, FEWER_FEATURES),
    "shallow_trees_and_fewer_features": (SHALLOW, FEWER_FEATURES),
}


# --- Folds --------------------------------------------------------------

def training_sales():
    """Raw revenue of the 8 training years. The test years are never read here."""
    train, _ = forecast.split_by_years(forecast.load_sales())
    return train


def check_order(train_index, check_index):
    """Stop if a fold is shuffled or trains on a month it is checked on."""
    if not (train_index.is_monotonic_increasing and check_index.is_monotonic_increasing):
        raise ValueError("The months of a fold are not in order.")
    if train_index.max() >= check_index.min():
        raise ValueError("A fold trains on months it is checked on, or later ones.")


def time_folds(sales):
    """Yield (train, check) for each fold, from the oldest to the newest.

    Features are calculated inside the fold, from a series cut at the end of
    that part, so no value can come from a later month.
    """
    # The first 12 months have no "same month last year": they only feed the lags.
    usable = sales.index[12:]
    for train_rows, check_rows in TimeSeriesSplit(FOLDS, test_size=FOLD_MONTHS).split(usable):
        train_months, check_months = usable[train_rows], usable[check_rows]
        check_order(train_months, check_months)
        train = forecast.add_features(sales[:train_months[-1]]).loc[train_months]
        check = forecast.add_features(sales[:check_months[-1]]).loc[check_months]
        yield train, check


# --- Errors -------------------------------------------------------------

def errors(actual, predicted):
    """MAE and RMSE in USD, and the average error with its sign (plus = too high)."""
    difference = np.asarray(predicted) - np.asarray(actual)
    return {
        "mae": float(np.abs(difference).mean()),
        "rmse": float(np.sqrt((difference ** 2).mean())),
        "bias": float(difference.mean()),
    }


def fit(train, settings, features):
    model = RandomForestRegressor(random_state=forecast.SEED, n_jobs=-1, **settings)
    return model.fit(train[features], train["target_scaled"])


def errors_in_usd(model, data, features):
    predicted = model.predict(data[features]) * data["rolling_mean_12"]
    return errors(data[TARGET], predicted)


def cross_validate(sales, settings=CURRENT, features=forecast.FEATURES):
    """One row per fold, with the training and the validation error."""
    rows = []
    for train, check in time_folds(sales):
        model = fit(train, settings, features)
        inside = errors_in_usd(model, train, features)
        outside = errors_in_usd(model, check, features)
        rows.append({
            "year": int(check.index[0].year),
            "train_months": len(train),
            "train_mae": inside["mae"], "validation_mae": outside["mae"],
            "train_rmse": inside["rmse"], "validation_rmse": outside["rmse"],
            "validation_bias": outside["bias"],
            "last_year_rmse": errors(check[TARGET], check["lag_12"])["rmse"],
        })
    return pd.DataFrame(rows)


def year_ahead_errors(sales):
    """Strictest check: predict each fold's 12 months knowing none of them."""
    rows = []
    for train, check in time_folds(sales):
        model = fit(train, CURRENT, forecast.FEATURES)
        history = sales[:train.index[-1]]
        predicted = forecast.forecast_without_updates(model, history, check.index)
        rows.append(errors(check[TARGET], predicted))
    return pd.DataFrame(rows)


def learning_curve(sales, settings=CURRENT, features=forecast.FEATURES):
    """Errors as the training set grows, always checked on the same 24 months."""
    data = forecast.add_features(sales).iloc[12:]
    earlier, check = data.iloc[:-CURVE_CHECK_MONTHS], data.iloc[-CURVE_CHECK_MONTHS:]
    check_order(earlier.index, check.index)
    rows = []
    for months in range(12, len(earlier) + 1, 6):
        train = earlier.iloc[-months:]
        model = fit(train, settings, features)
        inside = errors_in_usd(model, train, features)
        outside = errors_in_usd(model, check, features)
        rows.append({
            "train_months": months,
            "train_mae": inside["mae"], "validation_mae": outside["mae"],
            "train_rmse": inside["rmse"], "validation_rmse": outside["rmse"],
        })
    return pd.DataFrame(rows)


# --- Output -------------------------------------------------------------

def mean_and_std(values):
    return {"mean": round(float(values.mean())), "std": round(float(values.std(ddof=1)))}


def summary(folds):
    columns = ["train_mae", "validation_mae", "train_rmse", "validation_rmse"]
    result = {column: mean_and_std(folds[column]) for column in columns}
    result["validation_to_train_rmse"] = round(
        folds["validation_rmse"].mean() / folds["train_rmse"].mean(), 2)
    return result


def plot_learning_curve(curve):
    fig, ax = plt.subplots(figsize=(9, 5))
    x = curve["train_months"]
    train, check = curve["train_rmse"] / 1000, curve["validation_rmse"] / 1000
    ax.fill_between(x, train, check, color="0.93")
    ax.plot(x, check, "o-", color="#c2410c", label="Validation error (2022-2023)")
    ax.plot(x, train, "s-", color="#1d4ed8", label="Training error")
    last = len(curve) - 1
    ax.annotate(f"{check[last]:.0f}k", (x[last], check[last]), xytext=(8, -4),
                textcoords="offset points")
    ax.annotate(f"{train[last]:.0f}k", (x[last], train[last]), xytext=(8, -4),
                textcoords="offset points")
    ax.set_ylim(0)
    ax.set_xlim(10, 64)
    ax.set_xticks(x)
    ax.set_xlabel("Months used for training")
    ax.set_ylabel("RMSE (thousand USD)")
    ax.set_title("Learning curve: the gap stays open as the data grows")
    ax.legend(loc="upper right", frameon=False)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(CURVE_PLOT, dpi=130)
    plt.close(fig)


def main():
    sales = training_sales()
    options = {name: cross_validate(sales, *option) for name, option in OPTIONS.items()}
    folds = options["current"]
    year_ahead = year_ahead_errors(sales)
    curve = learning_curve(sales)
    usable = sales[TARGET].iloc[12:]

    # Same months, each predicted only by the trees that did not see it.
    data = forecast.add_features(sales).iloc[12:]
    model = forecast.train_model(data)
    out_of_bag = errors(data[TARGET], model.oob_prediction_ * data["rolling_mean_12"])

    results = {
        "average_month_usd": round(usable.mean()),
        "full_training": {
            "in_sample": {k: round(v) for k, v in errors_in_usd(model, data, forecast.FEATURES).items()},
            "out_of_bag": {k: round(v) for k, v in out_of_bag.items()},
        },
        "folds": folds.round().astype(int).to_dict("records"),
        "same_month_last_year_rmse": mean_and_std(folds["last_year_rmse"]),
        "year_ahead_rmse": mean_and_std(year_ahead["rmse"]),
        "options": {name: summary(result) for name, result in options.items()},
        "learning_curve": curve.round().astype(int).to_dict("records"),
    }
    RESULTS_PATH.write_text(json.dumps(results, indent=2) + "\n")
    plot_learning_curve(curve)

    print(folds.round().astype(int).to_string(index=False))
    print(curve.round().astype(int).to_string(index=False))
    print(json.dumps({k: results[k] for k in results if k not in ("folds", "learning_curve")}, indent=2))


if __name__ == "__main__":
    main()
