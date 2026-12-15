"""Interactive executive terminal dashboard."""

from __future__ import annotations

from datetime import timedelta

import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

from modules.data_collection import load_historical_dataset
from modules.page_context import advanced_mode
from modules.regime_detection import detect_market_regime
from modules.research_assistant import ResearchAssistant
from modules.ui_components import brand_header, section_title, status_card
from modules.virtual_trading import VirtualTradingEngine


def _window(data, timeframe: str):
    days = {"1M": 31, "3M": 92, "6M": 183, "1Y": 365}.get(timeframe)
    if days is None:
        return data
    return data.loc[data.index >= data.index.max() - timedelta(days=days)]


def _trend_label(change: float) -> str:
    return "Positive trend" if change > 0.5 else "Negative trend" if change < -0.5 else "Sideways"


def render_executive_dashboard(symbol: str, market_data, symbols: list[str]) -> None:
    brand_header("Executive Dashboard", symbol)
    st.markdown(
        '<div class="dashboard-topbar"><span class="ticker-live">● DATA AVAILABLE</span><span>Historical research terminal</span><span class="muted">Paper trading only · No broker connection</span></div>',
        unsafe_allow_html=True,
    )
    top_left, top_mid, top_right = st.columns([1.3, 1.3, 1])
    top_selected = top_left.selectbox("Quick symbol switch", symbols, index=symbols.index(symbol) if symbol in symbols else 0, key="dashboard_symbol")
    if top_selected != symbol:
        st.session_state.selected_symbol = top_selected
        st.rerun()
    timeframe = top_mid.radio("Chart timeframe", ["1M", "3M", "6M", "1Y", "ALL"], index=3, horizontal=True, key="dashboard_timeframe")
    if top_right.button("Open AI Prediction →", key="dashboard_open_prediction"):
        st.switch_page("pages/2_AI_Prediction.py")

    latest = market_data.iloc[-1] if market_data is not None and not market_data.empty else None
    previous = market_data.iloc[-2] if market_data is not None and len(market_data) > 1 else latest
    if latest is None:
        st.info("No real historical data is available. Use Data Center to upload or retrieve a dataset.")
        return
    change = (float(latest["Close"]) / float(previous["Close"]) - 1) * 100 if previous is not None and previous["Close"] else 0.0
    portfolio = VirtualTradingEngine().snapshot({symbol: float(latest["Close"])})
    regime = detect_market_regime(market_data)
    regime_tone = "positive" if regime["regime"] == "Bullish" else "negative" if regime["regime"] == "Bearish" else "neutral"

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Selected close", f"₹{latest['Close']:,.2f}", f"{change:+.2f}%")
    c2.metric("Trading volume", f"{latest['Volume']:,.0f}")
    c3.metric("Paper portfolio", f"₹{portfolio['total_value']:,.2f}", f"{portfolio['total_return_pct']:+.2f}%")
    c4.metric("Market regime", regime["regime"])
    c5.metric("Data through", str(market_data.index[-1].date()))

    view = _window(market_data, timeframe)
    left, right = st.columns([1.72, 1])
    with left:
        section_title(f"{symbol} market performance", "Hover for exact historical values. Toggle trend overlays below the chart.")
        overlays = st.multiselect("Chart overlays", ["SMA 20", "SMA 50", "SMA 200"], default=["SMA 20", "SMA 50"], key="dashboard_overlays", label_visibility="collapsed")
        chart = make_subplots(rows=2, cols=1, shared_xaxes=True, row_heights=[0.77, 0.23], vertical_spacing=0.04)
        chart.add_trace(go.Candlestick(x=view.index, open=view["Open"], high=view["High"], low=view["Low"], close=view["Close"], name="Actual OHLC"), row=1, col=1)
        overlay_map = {"SMA 20": ("SMA_20", "#42D392"), "SMA 50": ("SMA_50", "#8B5CF6"), "SMA 200": ("SMA_200", "#E9BC59")}
        for name in overlays:
            column, color = overlay_map[name]
            if column in view:
                chart.add_trace(go.Scatter(x=view.index, y=view[column], mode="lines", name=name, line={"color": color, "width": 1.6}), row=1, col=1)
        chart.add_trace(go.Bar(x=view.index, y=view["Volume"], name="Volume", marker_color="#315172", opacity=0.65), row=2, col=1)
        chart.update_layout(template="plotly_dark", height=540, margin={"l": 8, "r": 8, "t": 8, "b": 8}, xaxis_rangeslider_visible=False, hovermode="x unified", legend_orientation="h")
        st.plotly_chart(chart, use_container_width=True)
        st.caption("Candles and volume are actual historical observations. Moving averages smooth past prices; they do not predict future returns by themselves.")

    with right:
        status_card("Market regime", regime["regime"], regime["explanation"], regime_tone)
        status_card("System pulse", _trend_label(change), f"Latest daily movement: {change:+.2f}%", "positive" if change > 0 else "negative" if change < 0 else "neutral")
        st.markdown("#### AI Market Insight")
        st.info("The dashboard summarizes available historical evidence. Open AI Prediction or Explainable AI for model-based estimates and uncertainty.")
        if st.button("View market overview →", key="dashboard_open_market"):
            st.switch_page("pages/1_Market_Overview.py")

    left_panel, right_panel = st.columns([1.2, 1])
    with left_panel:
        section_title("Watchlist snapshot", "Only stocks with locally available real historical data are shown.")
        rows = []
        for item in symbols:
            data, _ = load_historical_dataset(item)
            if data is None or data.empty:
                continue
            last = float(data["Close"].iloc[-1])
            prior = float(data["Close"].iloc[-2]) if len(data) > 1 else last
            daily = (last / prior - 1) * 100 if prior else 0.0
            rows.append({"Company / symbol": item, "Latest close": f"₹{last:,.2f}", "Movement": f"{daily:+.2f}%", "Trend": _trend_label(daily), "Data through": str(data.index[-1].date())})
        st.dataframe(rows, use_container_width=True, hide_index=True)
    with right_panel:
        st.markdown("#### AI Research Assistant")
        st.caption("Ask about this dashboard using only available project data.")
        prompt = st.text_input("Question", placeholder="Why is the current regime bearish?", key="dashboard_assistant_question")
        chip_cols = st.columns(2)
        if chip_cols[0].button("Explain regime", key="dashboard_chip_regime"):
            prompt = "What market regime is active?"
        if chip_cols[1].button("Portfolio status", key="dashboard_chip_portfolio"):
            prompt = "What is my portfolio worth?"
        if st.button("Ask StockSense AI", type="primary", key="dashboard_ask"):
            if prompt.strip():
                st.session_state.dashboard_answer = ResearchAssistant({"regime": regime, "portfolio": portfolio}).answer(prompt)
            else:
                st.warning("Enter a question first.")
        if st.session_state.get("dashboard_answer"):
            st.success(st.session_state.dashboard_answer)

    st.markdown("#### Quick paper simulator")
    st.caption("This widget changes the saved virtual portfolio only. It never sends a broker order.")
    order_cols = st.columns([1, 1, 1, 1])
    side = order_cols[0].selectbox("Side", ["BUY", "SELL"], key="dashboard_order_side")
    quantity = order_cols[1].number_input("Quantity", min_value=1.0, value=1.0, step=1.0, key="dashboard_order_quantity")
    order_value = float(latest["Close"]) * quantity
    order_cols[2].metric("Estimated value", f"₹{order_value:,.2f}")
    confirm = order_cols[3].checkbox("Confirm paper order", key="dashboard_order_confirm")
    if st.button("Simulate trade", type="primary", disabled=not confirm, key="dashboard_simulate"):
        try:
            engine = VirtualTradingEngine()
            result = engine.buy(symbol, quantity, float(latest["Close"])) if side == "BUY" else engine.sell(symbol, quantity, float(latest["Close"]))
            st.success(f"Paper {side} completed for {result['quantity']:g} {symbol}. Portfolio state has been updated.")
            st.rerun()
        except (ValueError, RuntimeError) as exc:
            st.error(f"Paper trade could not be completed: {exc}")

    with st.expander("Advanced dashboard details", expanded=advanced_mode()):
        st.json({"regime": regime, "portfolio": {key: value for key, value in portfolio.items() if key != "holdings"}})


def main() -> None:
    st.info("Open StockSense AI and choose Executive Dashboard from the sidebar.")
