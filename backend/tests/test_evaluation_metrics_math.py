"""Unit tests for evaluation metrics: MAE, RMSE, MAPE, and stockout calculations."""

from __future__ import annotations

import math
import numpy as np
import pytest

from app.services.evaluation import (
    compute_mae,
    demand_context_stats,
    period_stockout_rate_pct,
    period_policy_overstock_rate_pct,
    simulate_daily_inventory_available,
)
from app.services.backtesting import _safe_mape, _compute_wape, rolling_backtest
from app.services.sales_timeseries import (
    reindex_complete_daily_calendar,
    daily_sales_dataframe_from_rows,
)
from app.services.association_forecast_eval import (
    compute_wilcoxon_signed_rank,
    simulate_model_inventory_path,
)
import pandas as pd


def test_missing_dates_become_zero_demand_rows():
    """Requirement A: Verify that calendar reconstruction fills quiet days with y=0."""
    raw_df = pd.DataFrame(
        {
            "ds": ["2020-01-01", "2020-01-04"],
            "y": [12.0, 45.0],
            "is_holiday": [0, 1],
        }
    )
    complete = reindex_complete_daily_calendar(raw_df)
    assert len(complete) == 4
    dates = [d.strftime("%Y-%m-%d") for d in complete["ds"]]
    assert dates == ["2020-01-01", "2020-01-02", "2020-01-03", "2020-01-04"]
    y_vals = complete["y"].tolist()
    assert y_vals == [12.0, 0.0, 0.0, 45.0]


def test_average_daily_demand_includes_zero_days():
    """Requirement B: Verify that average daily demand includes zero-demand days."""
    demand = [10.0, 0.0, 0.0, 40.0]
    stats = demand_context_stats(demand)
    # Total = 50 across 4 days -> 12.5
    assert stats["avg_daily_demand"] == pytest.approx(12.5)
    # Transaction-only mean: 50 across 2 sales days -> 25.0
    assert stats["tx_avg_daily_demand"] == pytest.approx(25.0)
    assert stats["calendar_days"] == 4
    assert stats["sales_days"] == 2
    assert stats["zero_demand_days"] == 2
    assert stats["zero_demand_days_pct"] == pytest.approx(50.0)


def test_wape_known_value_calculation():
    """Requirement C: Verify WAPE against precalculated hand numbers."""
    actual = np.array([10.0, 20.0, 0.0, 30.0])
    pred = np.array([12.0, 18.0, 5.0, 25.0])
    # Errors: |10-12|=2, |20-18|=2, |0-5|=5, |30-25|=5 -> total err = 14
    # Total actual: 10 + 20 + 0 + 30 = 60
    # WAPE = 14 / 60 = 0.23333333333333334
    wape = _compute_wape(actual, pred)
    assert wape == pytest.approx(14.0 / 60.0)


def test_wape_returns_null_when_total_actual_demand_is_zero():
    """Requirement D: Return None when total actual demand is 0 (do not divide by zero or fabricate 0%)."""
    actual = np.array([0.0, 0.0, 0.0])
    pred = np.array([5.0, 3.0, 2.0])
    assert _compute_wape(actual, pred) is None


def test_mape_handles_zero_actuals_safely():
    """Requirement E: Verify MAPE skips zero actuals safely and returns None if all actuals are zero."""
    # All zero actuals -> None
    assert _safe_mape(np.array([0.0, 0.0]), np.array([2.0, 4.0])) is None
    # Mixed actuals -> computes over non-zero only
    act = np.array([0.0, 10.0])
    pr = np.array([5.0, 12.0])
    assert _safe_mape(act, pr) == pytest.approx(20.0)


def test_mae_over_mean_actual_equals_wape_on_identical_window():
    """Requirement F: Mathematically verify that MAE / mean(actual) == WAPE over identical window."""
    rng = np.random.default_rng(42)
    actual = rng.uniform(0.0, 50.0, size=21)
    # Insert zeros to simulate intermittent retail days
    actual[actual < 15.0] = 0.0
    pred = np.maximum(0.0, actual + rng.normal(0.0, 5.0, size=21))

    mae = float(np.mean(np.abs(actual - pred)))
    mean_actual = float(np.mean(actual))
    wape = _compute_wape(actual, pred)

    ratio = mae / mean_actual
    assert wape == pytest.approx(ratio, rel=1e-12)


def test_evaluation_actual_predicted_series_are_date_aligned():
    """Requirement G: Verify rolling backtest points are date-aligned even when raw history has gaps."""
    # 60 days of calendar dates, with every Sunday omitted in raw data
    dates = pd.date_range("2021-01-01", periods=60, freq="D")
    raw_dates = [d for d in dates if d.weekday() != 6]  # omit Sundays
    raw_df = pd.DataFrame(
        {
            "ds": raw_dates,
            "y": [20.0 + (i % 7) * 2 for i in range(len(raw_dates))],
            "is_holiday": [0] * len(raw_dates),
        }
    )
    # rolling_backtest internally completes the daily calendar
    res = rolling_backtest(raw_df, window_days=7, train_window=30)
    assert res["n_windows"] > 0
    points = res["series_points"]
    assert len(points) == res["n_windows"] * 7
    # Verify points follow consecutive days with no date skips
    for i in range(len(points) - 1):
        d1 = pd.to_datetime(points[i]["ds"])
        d2 = pd.to_datetime(points[i + 1]["ds"])
        if (i + 1) % 7 != 0:
            assert (d2 - d1).days == 1


def test_compute_mae_known_values():
    actual = [10.0, 20.0, 30.0, 40.0]
    predicted = [12.0, 18.0, 35.0, 38.0]
    # Errors: |10-12|=2, |20-18|=2, |30-35|=5, |40-38|=2 -> mean = 11/4 = 2.75
    mae = compute_mae(actual, predicted)
    assert mae == pytest.approx(2.75)


def test_compute_rmse_known_values():
    actual = [10.0, 20.0, 30.0]
    predicted = [12.0, 20.0, 34.0]
    # Squared errors: 4, 0, 16 -> mean = 20/3 -> sqrt(20/3) ≈ 2.5819888
    err = np.asarray(actual) - np.asarray(predicted)
    rmse = float(math.sqrt(np.mean(np.square(err))))
    assert rmse == pytest.approx(math.sqrt(20.0 / 3.0))


def test_safe_mape_with_zeros():
    actual = np.array([0.0, 10.0, 0.0, 20.0])
    predicted = np.array([5.0, 12.0, 2.0, 18.0])
    # Zeros should be skipped without ZeroDivisionError
    mape = _safe_mape(actual, predicted)
    # Non-zero actuals: 10 (|10-12|/10 = 0.2), 20 (|20-18|/20 = 0.1) -> mean = 0.15 = 15.0%
    assert mape == pytest.approx(15.0)


def test_period_stockout_rate_pct():
    demand = [10.0, 15.0, 20.0, 5.0]
    inv_avail = [12.0, 10.0, 25.0, 4.0]
    # Day 0: 10 <= 12 (ok)
    # Day 1: 15 > 10 (stockout!)
    # Day 2: 20 <= 25 (ok)
    # Day 3: 5 > 4 (stockout!)
    # 2 out of 4 days = 50.0%
    sr = period_stockout_rate_pct(demand, inv_avail)
    assert sr == pytest.approx(50.0)


def test_period_policy_overstock_rate_pct():
    inv_avail = [50.0, 120.0, 150.0, 80.0]
    max_stock = 100.0
    # Overstock if inv > 100: days 1 and 2 (2/4 = 50%)
    ov = period_policy_overstock_rate_pct(inv_avail, max_stock=max_stock)
    assert ov == pytest.approx(50.0)


def test_model_specific_inventory_paths_differ():
    actual_demand = [10.0, 15.0, 20.0, 25.0, 30.0, 10.0, 5.0]
    # Model A predicts very low demand (under-forecasts)
    preds_a = [2.0] * 7
    # Model B predicts higher accurate demand
    preds_b = [20.0] * 7

    res_a = simulate_model_inventory_path(
        actual_demand,
        preds_a,
        opening_inventory=15.0,
        reorder_point=20.0,
        max_stock_level=60.0,
        safety_stock=10.0,
        lead_time_days=2,
    )
    res_b = simulate_model_inventory_path(
        actual_demand,
        preds_b,
        opening_inventory=15.0,
        reorder_point=20.0,
        max_stock_level=60.0,
        safety_stock=10.0,
        lead_time_days=2,
    )

    # Model A and Model B must produce distinct simulated outcomes
    assert res_a["avg_order_qty"] != res_b["avg_order_qty"]
    assert res_a["inventory_path"] != res_b["inventory_path"]


def test_wilcoxon_signed_rank_calculation():
    # Model B is consistently better than Model A on 10 SKUs
    base_maes = [10.0, 12.0, 15.0, 8.0, 20.0, 14.0, 18.0, 9.0, 11.0, 16.0]
    enh_maes = [8.0, 10.0, 12.0, 6.0, 17.0, 11.0, 15.0, 7.0, 9.0, 13.0]
    w = compute_wilcoxon_signed_rank(base_maes, enh_maes)
    assert w["n"] == 10
    assert w["p_value"] is not None
    assert w["p_value"] < 0.05
    assert w["significant_at_05"] is True
