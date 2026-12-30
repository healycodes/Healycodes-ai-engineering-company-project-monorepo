import numpy as np
import pandas as pd
import pytest

import evaluate_sales_forecast as evaluation
import train_sales_forecast as forecast


@pytest.fixture(scope="module")
def sales():
    return evaluation.training_sales()


@pytest.fixture(scope="module")
def folds(sales):
    return list(evaluation.time_folds(sales))


def test_there_are_five_folds_of_one_year(folds):
    assert len(folds) == 5
    assert [check.index[0].year for _, check in folds] == [2019, 2020, 2021, 2022, 2023]
    assert all(len(check) == 12 for _, check in folds)


def test_months_are_in_order_inside_each_fold(folds):
    for train, check in folds:
        months = train.index.append(check.index)
        expected = pd.date_range(months[0], months[-1], freq="MS")
        assert months.tolist() == expected.tolist()


def test_no_month_of_a_later_fold_comes_before_an_earlier_fold(folds):
    for (_, earlier), (_, later) in zip(folds, folds[1:]):
        assert earlier.index.max() < later.index.min()


def test_each_fold_trains_on_all_the_earlier_ones(folds):
    for (train, check), (next_train, _) in zip(folds, folds[1:]):
        assert next_train.index.tolist() == train.index.append(check.index).tolist()


def test_test_years_are_never_used(sales, folds):
    assert sales.index.max() == pd.Timestamp("2023-12-01")
    assert all(check.index.max() < pd.Timestamp("2024-01-01") for _, check in folds)


def test_features_do_not_cross_the_fold_boundary(sales, folds):
    """Changing every month after the boundary must not change the training rows."""
    for number, (train, check) in enumerate(folds):
        changed = sales.copy()
        changed.loc[check.index[0]:, "revenue_usd"] *= 10
        train_after, check_after = list(evaluation.time_folds(changed))[number]
        pd.testing.assert_frame_equal(train, train_after)
        # The first month checked only knows months before the boundary.
        pd.testing.assert_series_equal(
            check[forecast.FEATURES].iloc[0], check_after[forecast.FEATURES].iloc[0])


def test_wrong_order_is_rejected():
    months = pd.date_range("2020-01-01", periods=6, freq="MS")
    evaluation.check_order(months[:4], months[4:])
    with pytest.raises(ValueError, match="not in order"):
        evaluation.check_order(months[[1, 0, 2]], months[4:])
    with pytest.raises(ValueError, match="checked on"):
        evaluation.check_order(months[:5], months[4:])
    with pytest.raises(ValueError, match="checked on"):
        evaluation.check_order(months[3:], months[:2])


def test_errors_on_known_values():
    result = evaluation.errors([100, 100, 100, 100], [100, 100, 100, 140])
    assert result == {"mae": 10, "rmse": 20, "bias": 10}


def test_evaluated_settings_match_the_real_model(sales):
    data = forecast.add_features(sales).iloc[12:]
    real = forecast.train_model(data).predict(data[forecast.FEATURES])
    evaluated = evaluation.fit(data, evaluation.CURRENT, forecast.FEATURES)
    np.testing.assert_allclose(evaluated.predict(data[forecast.FEATURES]), real)
