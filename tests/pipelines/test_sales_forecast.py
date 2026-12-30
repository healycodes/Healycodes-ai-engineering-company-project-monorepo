import numpy as np
import pandas as pd
import pytest

import train_sales_forecast as forecast


@pytest.fixture(scope="module")
def sales():
    return forecast.load_sales()


@pytest.fixture(scope="module")
def features(sales):
    return forecast.add_features(sales)


def test_dataset_matches_the_briefing(sales):
    assert len(sales) == 120
    assert sales.index.min() == pd.Timestamp("2016-01-01")
    assert sales.index.max() == pd.Timestamp("2025-12-01")


def test_split_is_first_8_years_and_last_2(features):
    train, test = forecast.split_by_years(features)
    assert len(train) == 8 * 12
    assert len(test) == 2 * 12
    assert train.index.year.unique().tolist() == list(range(2016, 2024))
    assert test.index.year.unique().tolist() == [2024, 2025]


def test_train_and_test_never_overlap(features):
    train, test = forecast.split_by_years(features)
    assert train.index.intersection(test.index).empty
    assert train.index.max() < test.index.min()


def test_lags_use_the_right_past_month(sales, features):
    revenue = sales["revenue_usd"].to_numpy()
    np.testing.assert_allclose(features["lag_1"].to_numpy()[1:], revenue[:-1])
    np.testing.assert_allclose(features["lag_12"].to_numpy()[12:], revenue[:-12])
    assert features["lag_1"].isna().sum() == 1
    assert features["lag_12"].isna().sum() == 12


def test_rolling_values_stop_at_the_previous_month(sales, features):
    revenue = sales["revenue_usd"]
    row = 20
    assert features["rolling_mean_3"].iloc[row] == pytest.approx(revenue.iloc[row - 3:row].mean())
    assert features["rolling_mean_12"].iloc[row] == pytest.approx(revenue.iloc[row - 12:row].mean())
    assert features["rolling_std_12"].iloc[row] == pytest.approx(revenue.iloc[row - 12:row].std())


@pytest.mark.parametrize("row", [12, 60, 96, 119])
def test_changing_the_present_or_future_does_not_change_features(sales, features, row):
    changed = sales.copy()
    changed.iloc[row:, changed.columns.get_loc("revenue_usd")] *= 10
    after = forecast.add_features(changed)
    pd.testing.assert_series_equal(
        features[forecast.FEATURES].iloc[row], after[forecast.FEATURES].iloc[row]
    )


def test_model_does_not_use_same_month_columns():
    assert "active_contracts" not in forecast.FEATURES
    assert "avg_contract_value_usd" not in forecast.FEATURES


def test_training_is_reproducible(features):
    train, test = forecast.split_by_years(features)
    train = train.dropna()
    first = forecast.train_model(train).predict(test[forecast.FEATURES])
    second = forecast.train_model(train).predict(test[forecast.FEATURES])
    np.testing.assert_array_equal(first, second)


def test_empty_value_is_filled_from_the_past(tmp_path, sales):
    raw = pd.read_csv(forecast.RAW_PATH)
    raw.loc[5, "revenue_usd"] = np.nan
    path = tmp_path / "sales.csv"
    raw.to_csv(path, index=False)
    assert forecast.load_sales(path)["revenue_usd"].iloc[5] == sales["revenue_usd"].iloc[4]


def test_bad_data_is_rejected(tmp_path):
    raw = pd.read_csv(forecast.RAW_PATH)
    path = tmp_path / "sales.csv"
    raw.drop(index=10).to_csv(path, index=False)
    with pytest.raises(ValueError, match="missing"):
        forecast.load_sales(path)
    raw.assign(revenue_usd=-1.0).to_csv(path, index=False)
    with pytest.raises(ValueError, match="positive"):
        forecast.load_sales(path)


def test_gini_and_psi_on_known_cases():
    values = np.arange(1, 41, dtype=float)
    assert forecast.gini(values, values) == pytest.approx(1)
    assert forecast.gini(values, -values) == pytest.approx(-1)
    assert forecast.psi(values, values) == pytest.approx(0)
    assert forecast.psi(values, values + 100) > 0.25
