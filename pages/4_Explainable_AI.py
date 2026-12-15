"""Beginner-first historical AI stock analysis report with advanced detail."""

from __future__ import annotations

import html

import plotly.graph_objects as go
import streamlit as st

from modules.explainable_ai import explain_prediction
from modules.risk_management import position_size
from modules.report_export import report_csv_row, report_pdf
from modules.stock_report import build_stock_report


DISCLAIMER = "StockSense AI provides educational analysis and model-based estimates, not personalized financial advice. Predictions are uncertain. Stop-loss orders may not execute at the expected price. Always verify market information and assess your own risk before investing."


def _money(value):
    return "Not available" if value is None else f"₹{value:,.2f}"


def render_explainable_ai(symbol: str, market_data, workflow: dict | None = None) -> None:
    st.subheader("AI Stock Analysis Report")
    st.caption("A historical, decision-support report based only on actual data available on the selected date.")
    if market_data is None or market_data.empty:
        st.info("A real historical dataset is required before generating a report.")
        return
    dates = sorted({timestamp.date() for timestamp in market_data.index})
    c1, c2 = st.columns(2)
    analysis_date = c1.selectbox("Analysis date", dates, index=len(dates) - 1, key="report_date")
    horizon = c2.selectbox("Investment horizon", ["Short term (1–5 days)", "Swing (1–4 weeks)", "Long term (1–6 months)"], index=1, key="report_horizon")
    capital = st.number_input("Hypothetical trading capital (INR)", min_value=1_000.0, value=50_000.0, step=5_000.0, key="report_capital")
    risk_percent = st.slider("Maximum planned risk per trade", 0.25, 5.0, 1.0, 0.25, format="%.2f%%", key="report_risk")
    if st.button("Generate AI Stock Report", type="primary", key="generate_report"):
        try:
            st.session_state.stock_report = build_stock_report(market_data, symbol, analysis_date, horizon, capital, risk_percent)
        except (ValueError, RuntimeError) as exc:
            st.error(f"Report unavailable: {exc}")
            st.session_state.pop("stock_report", None)
    report = st.session_state.get("stock_report")
    if not report or report.get("symbol") != symbol or report.get("analysis_date") != analysis_date.isoformat():
        st.info("Choose a date and click Generate AI Stock Report. Historical dates without an actual market record cannot be assessed.")
        return

    assessment = report["assessment"]
    tone = "#36d399" if assessment["label"].startswith("Favorable") else "#ef4444" if assessment["label"].startswith("Unfavorable") else "#f59e0b"
    st.markdown(f'<div class="insight-card" style="border-left:5px solid {tone}"><div class="terminal-eyebrow">{html.escape(symbol)} • {html.escape(report["analysis_date"])}</div><h2>{html.escape(assessment["label"])}</h2><p>{html.escape(assessment["explanation"])}</p><p><b>AI analysis confidence:</b> {assessment["confidence"]} <span class="muted">(not a probability of profit)</span></p></div>', unsafe_allow_html=True)
    p1, p2, p3, p4 = st.columns(4)
    p1.metric("Closing price", _money(report["current_price"]), f"{report['daily_change_pct']:+.2f}%")
    p2.metric("Model estimate", _money(report["predicted_price"]))
    p3.metric("Expected movement", "Not available" if report["expected_change_pct"] is None else f"{report['expected_change_pct']:+.2f}%")
    p4.metric("Data quality", "Actual OHLCV")
    st.caption(f"Horizon: {report['horizon']} | Model: {report['model_status']} | Generated: {report['generated_at']} | {report['data_quality']}")

    history = report["history"]
    chart = go.Figure()
    chart.add_trace(go.Candlestick(x=history.index, open=history["Open"], high=history["High"], low=history["Low"], close=history["Close"], name="Actual price"))
    for column, color in (("SMA_20", "#4cc9f0"), ("SMA_50", "#c77dff"), ("SMA_200", "#f59e0b")):
        if column in history:
            chart.add_trace(go.Scatter(x=history.index, y=history[column], name=column, line={"color": color}))
    if report["predicted_price"] is not None:
        chart.add_trace(go.Scatter(x=[analysis_date], y=[report["predicted_price"]], name="Model estimate", mode="markers", marker={"size": 12, "color": "#36d399"}))
    chart.update_layout(template="plotly_dark", height=500, xaxis_rangeslider_visible=False, hovermode="x unified")
    st.plotly_chart(chart, use_container_width=True)
    st.caption("Candles show actual historical prices. Moving averages describe trend; the isolated model point is an estimate, not a guaranteed future price.")

    plan = report["plan"]
    st.markdown("#### Educational trade-plan scenario")
    if plan is None:
        st.warning("No reliable trade setup is available at this time because volatility or price structure is insufficient.")
    else:
        t = st.columns(7)
        t[0].metric("Entry zone", f"{_money(plan['entry_low'])}–{_money(plan['entry_high'])}")
        t[1].metric("Stop-loss", _money(plan["stop_loss"]))
        t[2].metric("Target 1", _money(plan["target_1"]))
        t[3].metric("Target 2", _money(plan["target_2"]))
        t[4].metric("Risk/share", _money(plan["risk_per_share"]))
        t[5].metric("R:R target 1", f"{plan['risk_reward_target_1']:.2f}")
        t[6].metric("Setup risk", plan["setup_risk"])
        st.caption("This is an educational long-only scenario derived from ATR and recent support/resistance. It is not a recommendation and does not account for gaps or liquidity.")
        position = report["position"]
        st.markdown("#### Risk-management calculator")
        r = st.columns(4)
        r[0].metric("Suggested quantity", position["quantity"])
        r[1].metric("Maximum planned loss", _money(position["max_planned_loss"]))
        r[2].metric("Estimated investment", _money(position["investment"]))
        r[3].metric("Target 1 potential", _money(position["profit_target_1"]))

    st.markdown("#### Why does the model reach this assessment?")
    feature_explanations = {
        "SMA_20": "Price relative to its 20-day trend average.", "SMA_50": "Price relative to its medium-term trend average.",
        "RSI_14": "Momentum measure; high readings can indicate an extended move.", "MACD": "Difference between fast and slow exponential averages.",
        "ATR_14": "Typical recent price range used to understand volatility and risk.", "Volume_SMA_20": "Average trading activity used to assess confirmation.",
    }
    model = report.get("model")
    row = report.get("feature_row")
    if model is not None and row is not None and not row.empty:
        try:
            explanation = explain_prediction(model, row)
            if explanation["status"] == "success":
                contributions = explanation["contributions"].copy()
                contributions["plain explanation"] = contributions["feature"].map(feature_explanations).fillna("Model contribution from the technical feature available on this date.")
                st.dataframe(contributions.head(10), use_container_width=True, hide_index=True)
            else:
                st.info("The fitted model provides global importance only; signed local contributions are unavailable.")
        except (ValueError, RuntimeError) as exc:
            st.info(f"Detailed feature explanation unavailable: {exc}")
    else:
        st.info("A model explanation is unavailable because this date does not have enough prior training history.")

    st.markdown("#### Plain-English conclusion")
    st.write(f"Positive: {assessment['explanation']}")
    st.write(f"Important levels: support near {_money(report['support'])} and resistance near {_money(report['resistance'])}.")
    st.write("Monitor volume confirmation, momentum changes and whether price invalidates the stop-loss scenario. The model can be wrong when market conditions change.")
    st.warning(DISCLAIMER)

    export_name = f"{symbol.replace('.', '_')}_{report['analysis_date']}"
    e1, e2 = st.columns(2)
    e1.download_button("Download analysis values (CSV)", data=report_csv_row(report), file_name=f"{export_name}_analysis.csv", mime="text/csv")
    e2.download_button("Download PDF report", data=report_pdf(report, DISCLAIMER), file_name=f"{export_name}_report.pdf", mime="application/pdf")


def main() -> None:
    st.info("Open StockSense AI and choose Explainable AI from the sidebar.")
