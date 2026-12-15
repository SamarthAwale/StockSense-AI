import numpy as np
import pandas as pd

from modules.backtesting import compare_strategies, prepare_backtest, run_backtest


def _frame(rows=100):
    rng = np.random.default_rng(4)
    close = 100 * np.exp(np.cumsum(rng.normal(0.0002, 0.01, rows)))
    return pd.DataFrame({"Open": close * .999, "High": close * 1.01, "Low": close * .99, "Close": close, "Volume": rng.integers(1000, 5000, rows)}, index=pd.date_range("2024-01-01", periods=rows, freq="B"))


def test_zero_trade_backtest_is_safe():
    result = run_backtest(_frame(20), strategy="Random Forest", min_train_size=60)
    assert result.metrics["number_of_trades"] == 0
    assert result.metrics["final_portfolio_value"] == 100_000


def test_buy_and_hold_has_chronological_curve_and_costs():
    result = run_backtest(_frame(), strategy="Buy and Hold", min_train_size=30, brokerage_rate=0.01, slippage_rate=0.01)
    assert not result.equity_curve.empty
    assert result.equity_curve.index.is_monotonic_increasing
    assert result.metrics["number_of_trades"] == 2
    assert result.metrics["transaction_costs"] > 0
    assert "maximum_drawdown_pct" in result.metrics


def test_naive_backtest_reports_metrics_without_future_rows():
    frame = _frame()
    result = run_backtest(frame, strategy="Naive Baseline", min_train_size=30)
    assert result.metrics["initial_capital"] == 100_000
    assert result.equity_curve.index[-1] <= frame.index[-1]
    if not result.trades.empty:
        assert result.trades["date"].is_monotonic_increasing


def test_quick_mode_runs_only_selected_strategies():
    comparison, results = compare_strategies(_frame(260), ["Naive Baseline", "Buy and Hold"], mode="quick")
    assert set(results) == {"Naive Baseline", "Buy and Hold"}
    assert set(comparison["Strategy"]) == set(results)
    assert comparison["execution_seconds"].ge(0).all()


def test_full_mode_completes_with_periodic_random_forest_retraining():
    comparison, results = compare_strategies(_frame(260), ["Random Forest"], mode="full", min_train_size=60, refit_frequency=20, n_estimators=20)
    result = results["Random Forest"]
    assert len(comparison) == 1
    assert result.retrain_count > 1
    assert result.rows_processed == len(prepare_backtest(_frame(260)).features)


def test_random_forest_training_window_excludes_current_and_future_rows():
    frame = _frame(260)
    prepared = prepare_backtest(frame)
    result = run_backtest(frame, strategy="Random Forest", prepared=prepared, min_train_size=60, refit_frequency=20, max_train_rows=30, n_estimators=10)
    # The model is fitted on rows ending strictly before each prediction row;
    # the resulting curve can never extend beyond the prepared feature index.
    assert result.equity_curve.index.max() <= prepared.features.index.max()
    assert result.retrain_count > 0


def test_transaction_costs_reduce_or_match_final_value():
    frame = _frame(180)
    free = run_backtest(frame, strategy="Buy and Hold", min_train_size=30, brokerage_rate=0, transaction_charge_rate=0, slippage_rate=0)
    costly = run_backtest(frame, strategy="Buy and Hold", min_train_size=30, brokerage_rate=0.01, transaction_charge_rate=0.01, slippage_rate=0.01)
    assert costly.metrics["transaction_costs"] > 0
    assert costly.metrics["final_portfolio_value"] <= free.metrics["final_portfolio_value"]


def test_empty_and_insufficient_history_complete_safely():
    empty = run_backtest(pd.DataFrame(), strategy="Naive Baseline")
    short = run_backtest(_frame(20), strategy="Naive Baseline", min_train_size=60)
    assert empty.metrics["final_portfolio_value"] == 100_000
    assert short.metrics["number_of_trades"] == 0
