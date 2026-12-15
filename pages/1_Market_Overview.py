"""Beginner-first market regime and trend overview."""

from __future__ import annotations

import plotly.graph_objects as go
import streamlit as st

from modules.indicators import add_indicators
from modules.page_context import advanced_mode
from modules.regime_detection import detect_market_regime, regime_history
from modules.ui_components import brand_header, section_title, status_card


def render_market_overview(symbol: str, market_data) -> None:
    brand_header("Market Overview", symbol)
    if market_data is None or market_data.empty:
        st.info("No real historical data is available for this instrument. Use Data Center to download or upload a dataset.")
        return
    indicators = add_indicators(market_data)
    result = detect_market_regime(market_data)
    latest = indicators.iloc[-1]
    regime = result["regime"]
    tone = "positive" if regime == "Bullish" else "negative" if regime == "Bearish" else "neutral"
    explanation = {
        "Bullish": "Buying pressure is stronger than selling pressure across the latest trend signals.",
        "Bearish": "Downward pressure is stronger than buying pressure across the latest trend signals. Caution is appropriate until price and volume improve.",
        "Sideways": "Signals are mixed rather than clearly aligned. Waiting for stronger confirmation may reduce avoidable decisions.",
    }.get(regime, "There is not enough evidence to assess the market condition.")
    status_card("Current market condition", regime, explanation, tone)
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Latest close", f"₹{latest['Close']:,.2f}")
    c2.metric("20-day trend", "Above average" if latest.get("SMA_20") and latest["Close"] > latest["SMA_20"] else "Below average" if latest.get("SMA_20") else "Not available")
    c3.metric("Momentum", "Strong" if latest.get("RSI_14") and latest["RSI_14"] >= 60 else "Weak" if latest.get("RSI_14") and latest["RSI_14"] <= 40 else "Mixed")
    c4.metric("Data through", str(indicators.index[-1].date()))

    left, right = st.columns([1.7, 1])
    with left:
        section_title("Price trend", "Actual historical prices and trend averages")
        chart = go.Figure()
        chart.add_trace(go.Scatter(x=indicators.index, y=indicators["Close"], name="Actual close", line={"color": "#5C91F5", "width": 2}))
        for column, color in (("SMA_20", "#42D392"), ("SMA_50", "#A78BFA")):
            chart.add_trace(go.Scatter(x=indicators.index, y=indicators[column], name=column.replace("_", " "), line={"color": color}))
        chart.update_layout(template="plotly_dark", height=410, hovermode="x unified", xaxis_rangeslider_visible=False)
        st.plotly_chart(chart, use_container_width=True)
        st.caption("A price above its moving averages usually indicates stronger recent trend support; it does not guarantee that trend will continue.")
    with right:
        section_title("What to watch next")
        watch = []
        if latest.get("RSI_14") and latest["RSI_14"] > 70:
            watch.append("Momentum is extended; watch for a cooling RSI or price pullback.")
        elif latest.get("RSI_14") and latest["RSI_14"] < 30:
            watch.append("Selling pressure is high; watch for volume-backed recovery before assuming a reversal.")
        else:
            watch.append("Watch whether price stays above or below the 20-day trend average.")
        if latest.get("Volume_SMA_20") and latest["Volume"] < latest["Volume_SMA_20"]:
            watch.append("Recent movement has weaker-than-average volume confirmation.")
        else:
            watch.append("Volume is helping confirm recent activity.")
        for item in watch:
            st.markdown(f"- {item}")
        st.caption("These are observations from historical data, not personalized investment advice.")

    section_title("Market-condition timeline", "Historical regime classifications calculated using information available on each date")
    history = regime_history(market_data)
    if not history.empty:
        chart = go.Figure()
        chart.add_trace(go.Scatter(x=history.index, y=history["Score"], mode="lines+markers", name="Condition score", line={"color": "#5C91F5"}))
        chart.add_hline(y=0, line_dash="dot", line_color="#64748B")
        chart.update_layout(template="plotly_dark", height=280, yaxis_title="Higher = more bullish evidence")
        st.plotly_chart(chart, use_container_width=True)

    with st.expander("Advanced Analysis", expanded=advanced_mode()):
        st.caption("Raw calculations are provided for technical users. They are evidence used by the regime rule, not guarantees.")
        st.json(result.get("indicators", {}))


def main() -> None:
    st.info("Open StockSense AI and choose Market Overview from the sidebar.")
