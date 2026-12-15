"""Beginner-friendly AI forecast and shared educational trade plan."""

from __future__ import annotations

import plotly.graph_objects as go
import streamlit as st

from modules.model_workflow import next_day_prediction
from modules.stock_report import build_stock_report


def render_ai_prediction(symbol: str, market_data, workflow: dict) -> None:
    st.subheader("AI Stock Prediction")
    st.caption("Model estimates are uncertain research outputs. The trade plan below is an educational scenario, not personalized advice.")
    if market_data is None or market_data.empty:
        st.info("A real historical dataset is required before generating a prediction.")
        return
    capital = st.number_input("Hypothetical trading capital (INR)", min_value=1_000.0, value=50_000.0, step=5_000.0, key="prediction_capital")
    tolerance = st.selectbox("Risk tolerance", ["Conservative", "Moderate", "Aggressive"], index=1, key="prediction_tolerance")
    risk_percent = {"Conservative": 0.5, "Moderate": 1.0, "Aggressive": 2.0}[tolerance]
    prediction = next_day_prediction(workflow, market_data[["Open", "High", "Low", "Close", "Volume"]])
    report = None
    try:
        report = build_stock_report(market_data, symbol, market_data.index[-1].date(), "Next trading day", capital, risk_percent)
    except (ValueError, RuntimeError) as exc:
        st.info(f"Trade-plan scenario unavailable: {exc}")
    p1, p2, p3, p4 = st.columns(4)
    p1.metric("Latest close", f"₹{prediction['current_close']:,.2f}")
    p2.metric("Expected next close", f"₹{prediction['predicted_close']:,.2f}")
    p3.metric("Expected movement", f"{prediction['expected_change_pct']:+.2f}%")
    p4.metric("Direction", prediction["direction"])
    st.caption(f"Symbol: {symbol} | As of: {market_data.index[-1]} | Price model: {prediction['regression_model']} | Direction model: {prediction['direction_model']} | Risk tolerance changes sizing only.")
    st.warning("A model direction or probability is not a calibrated probability of profit and does not guarantee a result.")

    if report and report["plan"]:
        plan = report["plan"]
        position = report["position"]
        st.markdown("#### Educational trading scenario")
        cols = st.columns(7)
        cols[0].metric("Entry zone", f"₹{plan['entry_low']:,.2f}–₹{plan['entry_high']:,.2f}")
        cols[1].metric("Stop-loss", f"₹{plan['stop_loss']:,.2f}")
        cols[2].metric("Target 1", f"₹{plan['target_1']:,.2f}")
        cols[3].metric("Target 2", f"₹{plan['target_2']:,.2f}")
        cols[4].metric("Risk/reward", f"{plan['risk_reward_target_1']:.2f}")
        cols[5].metric("Quantity", position["quantity"])
        cols[6].metric("Planned loss", f"₹{position['max_planned_loss']:,.0f}")
        st.caption("The stop and targets are derived from actual historical ATR and price structure. Slippage, gaps and liquidity can make actual losses larger.")
    else:
        st.info("No reliable trade setup is available at this time.")

    history = report["history"] if report else market_data
    chart = go.Figure()
    chart.add_trace(go.Scatter(x=history.index, y=history["Close"], name="Actual close", line={"color": "#4cc9f0"}))
    chart.add_trace(go.Scatter(x=[market_data.index[-1]], y=[prediction["predicted_close"]], name="Predicted next close", mode="markers", marker={"size": 12, "color": "#36d399"}))
    if report and report["plan"]:
        for name, key, color in (("Stop-loss", "stop_loss", "#ef4444"), ("Target 1", "target_1", "#36d399"), ("Target 2", "target_2", "#22c55e")):
            chart.add_hline(y=report["plan"][key], line_dash="dot", line_color=color, annotation_text=name)
    chart.update_layout(template="plotly_dark", height=440, hovermode="x unified")
    st.plotly_chart(chart, use_container_width=True)

    with st.expander("Explain this prediction"):
        assessment = report["assessment"] if report else None
        if assessment:
            st.write(assessment["explanation"])
            st.write("The model uses historical technical features and can fail when market conditions shift, when data is stale, or when the next move is driven by information not present in the dataset.")
        st.dataframe(workflow["regression_leaderboard"], use_container_width=True, hide_index=True)
        st.caption("Leaderboard metrics are chronological validation/test measurements, not guarantees about the next trade.")


def main() -> None:
    st.info("Open StockSense AI and choose AI Stock Prediction from the sidebar.")
