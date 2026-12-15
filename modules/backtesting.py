"""CPU-friendly chronological backtesting with reusable prepared features."""

from __future__ import annotations

from dataclasses import dataclass
from time import perf_counter
from typing import Any, Callable

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor

from modules.preprocessing import prepare_supervised_data

STRATEGIES = ["Buy and Hold", "Naive Baseline", "Random Forest", "XGBoost"]


@dataclass(frozen=True)
class PreparedBacktest:
    features: pd.DataFrame
    target_close: pd.Series
    prices: pd.Series


@dataclass
class BacktestResult:
    strategy: str
    equity_curve: pd.DataFrame
    trades: pd.DataFrame
    metrics: dict[str, float]
    execution_seconds: float = 0.0
    rows_processed: int = 0
    retrain_count: int = 0


def prepare_backtest(frame: pd.DataFrame) -> PreparedBacktest:
    if frame is None or frame.empty:
        return PreparedBacktest(pd.DataFrame(), pd.Series(dtype=float), pd.Series(dtype=float))
    features, targets, _ = prepare_supervised_data(frame)
    return PreparedBacktest(features, targets.astype(float), frame["Close"].reindex(features.index).astype(float))


def _make_model(strategy: str, mode: str = "quick", n_estimators: int = 100, max_depth: int | None = 8, min_samples_leaf: int = 5) -> Any:
    if strategy == "Random Forest":
        return RandomForestRegressor(
            n_estimators=n_estimators,
            max_depth=max_depth if mode == "quick" else None,
            min_samples_leaf=min_samples_leaf if mode == "quick" else 2,
            random_state=42,
            n_jobs=1,
        )
    if strategy == "XGBoost":
        from xgboost import XGBRegressor
        return XGBRegressor(
            n_estimators=n_estimators, max_depth=max_depth or 6,
            min_child_weight=min_samples_leaf, learning_rate=0.05,
            subsample=0.85, colsample_bytree=0.85,
            objective="reg:squarederror", random_state=42, n_jobs=1,
        )
    raise ValueError(f"Unsupported model strategy: {strategy}")


def _execution(price: float, side: str, slippage_rate: float) -> float:
    return price * (1 + slippage_rate) if side == "BUY" else price * (1 - slippage_rate)


def _empty_result(strategy: str, initial: float) -> BacktestResult:
    empty = pd.DataFrame(columns=["portfolio_value", "cash", "shares", "close", "cumulative_return", "drawdown"])
    return BacktestResult(strategy, empty, pd.DataFrame(), _metrics(initial, empty, pd.DataFrame(), 0.0))


def _metrics(initial: float, curve: pd.DataFrame, trades: pd.DataFrame, costs: float) -> dict[str, float]:
    if curve.empty:
        return {"initial_capital": float(initial), "final_portfolio_value": float(initial), "total_return_pct": 0.0, "annualized_return_pct": 0.0, "maximum_drawdown_pct": 0.0, "sharpe_ratio": 0.0, "win_rate_pct": 0.0, "number_of_trades": 0.0, "average_winning_trade": 0.0, "average_losing_trade": 0.0, "transaction_costs": 0.0}
    values = curve["portfolio_value"].astype(float)
    total_return = values.iloc[-1] / initial - 1
    days = max(1, (curve.index[-1] - curve.index[0]).days)
    annualized = (values.iloc[-1] / initial) ** (365.25 / days) - 1 if values.iloc[-1] > 0 else -1.0
    drawdown = values / values.cummax() - 1
    returns = values.pct_change().dropna()
    sharpe = float(np.sqrt(252) * returns.mean() / returns.std()) if len(returns) > 1 and returns.std() > 0 else 0.0
    pnls = trades.loc[trades["realized_pnl"].notna(), "realized_pnl"] if not trades.empty and "realized_pnl" in trades else pd.Series(dtype=float)
    wins, losses = pnls[pnls > 0], pnls[pnls < 0]
    return {"initial_capital": float(initial), "final_portfolio_value": float(values.iloc[-1]), "total_return_pct": float(total_return * 100), "annualized_return_pct": float(annualized * 100), "maximum_drawdown_pct": float(drawdown.min() * 100), "sharpe_ratio": sharpe, "win_rate_pct": float((pnls > 0).mean() * 100) if len(pnls) else 0.0, "number_of_trades": float(len(trades)), "average_winning_trade": float(wins.mean()) if len(wins) else 0.0, "average_losing_trade": float(losses.mean()) if len(losses) else 0.0, "transaction_costs": float(costs)}


def run_backtest(
    frame: pd.DataFrame,
    strategy: str = "Random Forest",
    initial_capital: float = 100_000.0,
    brokerage_rate: float = 0.001,
    transaction_charge_rate: float = 0.0002,
    slippage_rate: float = 0.0005,
    min_train_size: int = 60,
    refit_frequency: int = 20,
    stop_loss: float | None = None,
    take_profit: float | None = None,
    mode: str = "quick",
    max_train_rows: int | None = 750,
    n_estimators: int = 100,
    max_depth: int | None = 8,
    min_samples_leaf: int = 5,
    prepared: PreparedBacktest | None = None,
) -> BacktestResult:
    """Run a long/cash strategy; training at row i uses rows strictly before i."""
    started = perf_counter()
    if mode not in {"quick", "full"}:
        raise ValueError("mode must be quick or full")
    if initial_capital <= 0 or min_train_size < 2 or refit_frequency < 1:
        raise ValueError("Invalid capital, training size or refit frequency")
    if strategy not in STRATEGIES:
        raise ValueError("Unsupported strategy")
    if any(value is not None and not 0 < value < 1 for value in (stop_loss, take_profit)):
        raise ValueError("stop_loss and take_profit must be percentages between zero and one")
    if brokerage_rate < 0 or transaction_charge_rate < 0 or slippage_rate < 0:
        raise ValueError("Transaction costs cannot be negative")

    prepared = prepared or prepare_backtest(frame)
    features, targets, prices = prepared.features, prepared.target_close, prepared.prices
    if features.empty or len(features) <= min_train_size:
        result = _empty_result(strategy, initial_capital)
        result.execution_seconds = perf_counter() - started
        return result

    cash, shares, entry_price, total_costs = float(initial_capital), 0.0, 0.0, 0.0
    trades: list[dict[str, Any]] = []
    curve_rows: list[dict[str, Any]] = []
    model = None
    retrain_count = 0
    for i in range(min_train_size, len(features)):
        current_date = features.index[i]
        close = float(prices.iloc[i])
        forced_sell = shares > 0 and entry_price > 0 and ((stop_loss is not None and close <= entry_price * (1 - stop_loss)) or (take_profit is not None and close >= entry_price * (1 + take_profit)))
        if strategy == "Buy and Hold":
            desired = shares > 0 or i == min_train_size
        elif forced_sell:
            desired = False
        elif strategy == "Naive Baseline":
            desired = close >= float(features["Close_Lag_1"].iloc[i])
        else:
            if model is None or (i - min_train_size) % refit_frequency == 0:
                train_end = i
                train_start = max(0, train_end - max_train_rows) if max_train_rows else 0
                model = _make_model(strategy, mode, n_estimators, max_depth, min_samples_leaf)
                model.fit(features.iloc[train_start:train_end], targets.iloc[train_start:train_end])
                retrain_count += 1
            desired = float(model.predict(features.iloc[[i]])[0]) > close

        if desired and shares <= 0:
            execution = _execution(close, "BUY", slippage_rate)
            available = cash / (1 + brokerage_rate + transaction_charge_rate)
            quantity = available / execution
            gross = execution * quantity
            brokerage, charges = gross * brokerage_rate, gross * transaction_charge_rate
            cash -= gross + brokerage + charges
            shares, entry_price = quantity, execution
            cost = brokerage + charges + abs(execution - close) * quantity
            total_costs += cost
            trades.append({"date": current_date, "side": "BUY", "price": execution, "quantity": quantity, "realized_pnl": np.nan, "cost": cost})
        elif not desired and shares > 0:
            execution = _execution(close, "SELL", slippage_rate)
            gross = execution * shares
            brokerage, charges = gross * brokerage_rate, gross * transaction_charge_rate
            cash += gross - brokerage - charges
            realized = (execution - entry_price) * shares - brokerage - charges
            cost = brokerage + charges + abs(execution - close) * shares
            total_costs += cost
            trades.append({"date": current_date, "side": "SELL", "price": execution, "quantity": shares, "realized_pnl": realized, "cost": cost})
            shares, entry_price = 0.0, 0.0
        curve_rows.append({"date": current_date, "portfolio_value": cash + shares * close, "cash": cash, "shares": shares, "close": close})

    if shares > 0:
        current_date, close = features.index[-1], float(prices.iloc[-1])
        execution = _execution(close, "SELL", slippage_rate)
        gross = execution * shares
        brokerage, charges = gross * brokerage_rate, gross * transaction_charge_rate
        cash += gross - brokerage - charges
        realized = (execution - entry_price) * shares - brokerage - charges
        cost = brokerage + charges + abs(execution - close) * shares
        total_costs += cost
        trades.append({"date": current_date, "side": "SELL", "price": execution, "quantity": shares, "realized_pnl": realized, "cost": cost})
        if curve_rows:
            curve_rows[-1]["portfolio_value"] = cash

    curve = pd.DataFrame(curve_rows).set_index("date") if curve_rows else pd.DataFrame()
    if not curve.empty:
        curve["cumulative_return"] = curve["portfolio_value"] / initial_capital - 1
        curve["drawdown"] = curve["portfolio_value"] / curve["portfolio_value"].cummax() - 1
    trade_frame = pd.DataFrame(trades)
    return BacktestResult(strategy, curve, trade_frame, _metrics(initial_capital, curve, trade_frame, total_costs), perf_counter() - started, len(features), retrain_count)


def compare_strategies(frame: pd.DataFrame, strategies: list[str] | None = None, mode: str = "quick", progress_callback: Callable[[int, int, str], None] | None = None, **kwargs: Any) -> tuple[pd.DataFrame, dict[str, BacktestResult]]:
    """Prepare features once and execute only selected strategies."""
    selected = list(dict.fromkeys(strategies or ["Naive Baseline", "Buy and Hold"]))
    if not selected:
        raise ValueError("Select at least one strategy")
    prepared = prepare_backtest(frame)
    results, rows = {}, []
    for position, strategy in enumerate(selected, start=1):
        if progress_callback:
            progress_callback(position - 1, len(selected), strategy)
        result = run_backtest(prepared=prepared, frame=frame, strategy=strategy, mode=mode, **kwargs)
        results[strategy] = result
        rows.append({"Strategy": strategy, **result.metrics, "execution_seconds": result.execution_seconds, "rows_processed": result.rows_processed, "retrain_count": result.retrain_count})
        if progress_callback:
            progress_callback(position, len(selected), strategy)
    return pd.DataFrame(rows), results
