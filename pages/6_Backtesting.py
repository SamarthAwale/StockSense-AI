"""Responsive quick/full chronological backtesting page."""

from __future__ import annotations

from time import perf_counter
from datetime import date, timedelta

import plotly.graph_objects as go
import streamlit as st

from modules.backtesting import STRATEGIES, compare_strategies


def render_backtesting(symbol: str, market_data) -> None:
    st.subheader("Historical Backtesting")
    st.caption("Quick mode is the CPU-friendly default. Full mode performs denser chronological model evaluation and may take longer.")
    if market_data is None or market_data.empty:
        st.warning("No real historical dataset is available for backtesting.")
        return

    available_start = market_data.index.min().date()
    available_end = market_data.index.max().date()
    mode = st.radio("Execution mode", ["Quick", "Full"], horizontal=True, index=0, key="bt_mode")
    mode_key = mode.lower()
    default_start = max(available_start, available_end - timedelta(days=365)) if mode_key == "quick" else available_start
    d1, d2 = st.columns(2)
    start_date = d1.date_input("Backtest start", value=default_start, min_value=available_start, max_value=available_end, key="bt_start")
    end_date = d2.date_input("Backtest end", value=available_end, min_value=available_start, max_value=available_end, key="bt_end")
    capital = st.number_input("Starting capital (INR)", min_value=1_000.0, value=100_000.0, step=10_000.0, key="bt_capital")
    c1, c2, c3 = st.columns(3)
    brokerage = c1.number_input("Brokerage rate", min_value=0.0, value=0.001, format="%.4f", key="bt_brokerage")
    transaction_charge = c2.number_input("Transaction charge rate", min_value=0.0, value=0.0002, format="%.4f", key="bt_transaction_charge")
    slippage = c3.number_input("Slippage rate", min_value=0.0, value=0.0005, format="%.4f", key="bt_slippage")
    r1, r2 = st.columns(2)
    stop_loss = r1.number_input("Stop-loss (0 disables)", min_value=0.0, value=0.0, format="%.3f", key="bt_stop")
    take_profit = r2.number_input("Take-profit (0 disables)", min_value=0.0, value=0.0, format="%.3f", key="bt_take")
    default_strategies = ["Naive Baseline", "Buy and Hold"] if mode_key == "quick" else ["Naive Baseline", "Buy and Hold", "Random Forest"]
    strategies = st.multiselect("Strategies to execute", STRATEGIES, default=default_strategies, key="bt_strategies")

    if mode_key == "quick":
        st.info("Quick mode: one feature preparation pass, selected strategies only, Random Forest retrains every 20 rows with at most 750 training rows. XGBoost is not selected by default.")
    else:
        st.warning("Full mode: chronological model evaluation with denser retraining. Runtime depends on the selected period and strategies.")

    if st.button("Run Backtest", type="primary", key="bt_run"):
        if not strategies:
            st.error("Select at least one strategy.")
        elif start_date >= end_date:
            st.error("Backtest start must be earlier than end.")
        else:
            selected_data = market_data.loc[(market_data.index.date >= start_date) & (market_data.index.date <= end_date)]
            progress = st.progress(0.0, text="Preparing data...")
            status = st.empty()
            started = perf_counter()

            def update_progress(done: int, total: int, strategy: str) -> None:
                label = "Preparing data..." if done == 0 else f"Running selected strategies: {strategy} ({done}/{total})"
                status.info(label)
                progress.progress(min(1.0, done / max(1, total)), text=label)

            try:
                comparison, results = compare_strategies(
                    selected_data,
                    strategies=strategies,
                    mode=mode_key,
                    progress_callback=update_progress,
                    initial_capital=capital,
                    brokerage_rate=brokerage,
                    transaction_charge_rate=transaction_charge,
                    slippage_rate=slippage,
                    stop_loss=stop_loss or None,
                    take_profit=take_profit or None,
                    refit_frequency=20 if mode_key == "quick" else 1,
                    max_train_rows=750 if mode_key == "quick" else None,
                    n_estimators=100,
                    max_depth=8 if mode_key == "quick" else None,
                    min_samples_leaf=5 if mode_key == "quick" else 2,
                    min_train_size=60,
                )
                elapsed = perf_counter() - started
                status.info("Calculating metrics and rendering results...")
                progress.progress(1.0, text=f"Complete in {elapsed:.2f}s")
                st.session_state.backtest_results = results
                st.session_state.backtest_comparison = comparison
                st.session_state.backtest_run_info = {"mode": mode, "strategies": strategies, "seconds": elapsed, "rows": len(selected_data)}
            except (ImportError, ValueError, RuntimeError) as exc:
                progress.empty()
                status.error(f"Backtest failed: {exc}")

    comparison = st.session_state.get("backtest_comparison")
    results = st.session_state.get("backtest_results", {})
    run_info = st.session_state.get("backtest_run_info")
    if comparison is None:
        return
    st.markdown("#### Results")
    if run_info:
        st.caption(f"Mode: {run_info['mode']} | Strategies: {', '.join(run_info['strategies'])} | Rows: {run_info['rows']:,} | Execution time: {run_info['seconds']:.2f}s")
    st.dataframe(comparison, use_container_width=True, hide_index=True)
    for strategy, result in results.items():
        st.markdown(f"#### {strategy}")
        m = result.metrics
        cols = st.columns(7)
        cols[0].metric("Final value", f"₹{m['final_portfolio_value']:,.0f}")
        cols[1].metric("Return", f"{m['total_return_pct']:+.2f}%")
        cols[2].metric("Annualized", f"{m['annualized_return_pct']:+.2f}%")
        cols[3].metric("Max drawdown", f"{m['maximum_drawdown_pct']:.2f}%")
        cols[4].metric("Sharpe", f"{m['sharpe_ratio']:.2f}")
        cols[5].metric("Win rate", f"{m['win_rate_pct']:.1f}%")
        cols[6].metric("Trades", f"{m['number_of_trades']:.0f}")
        st.caption(f"Execution: {result.execution_seconds:.2f}s | Rows processed: {result.rows_processed:,} | Model retrains: {result.retrain_count}")
        if not result.equity_curve.empty:
            chart = go.Figure()
            chart.add_trace(go.Scatter(x=result.equity_curve.index, y=result.equity_curve["portfolio_value"], name="Portfolio value"))
            chart.add_trace(go.Scatter(x=result.equity_curve.index, y=result.equity_curve["drawdown"] * 100, name="Drawdown (%)", yaxis="y2"))
            chart.update_layout(template="plotly_dark", height=360, yaxis_title="Portfolio value", yaxis2={"title": "Drawdown (%)", "overlaying": "y", "side": "right"}, hovermode="x unified")
            st.plotly_chart(chart, use_container_width=True)
        if not result.trades.empty:
            st.dataframe(result.trades, use_container_width=True, hide_index=True)


def main() -> None:
    st.info("Open StockSense AI and choose Backtesting from the sidebar.")
