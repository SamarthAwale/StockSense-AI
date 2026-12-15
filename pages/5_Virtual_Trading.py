"""Interactive local paper-trading page."""

import plotly.express as px
import streamlit as st

from modules.virtual_trading import VirtualTradingEngine
from modules.data_collection import load_historical_dataset


def render_virtual_trading(symbol: str, market_data, symbols: list[str]) -> None:
    st.subheader("Virtual Trading")
    st.caption("Paper trading only. Orders use the selected historical dataset's latest real close and never connect to a broker.")
    engine = VirtualTradingEngine()
    latest_prices = {symbol: float(market_data["Close"].iloc[-1])} if market_data is not None and not market_data.empty else {}
    snap = engine.snapshot(latest_prices)
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Cash balance", f"₹{snap['cash_balance']:,.2f}")
    c2.metric("Portfolio value", f"₹{snap['total_value']:,.2f}")
    c3.metric("Invested amount", f"₹{snap['invested_amount']:,.2f}")
    c4.metric("Realised P&L", f"₹{snap['realized_pnl']:,.2f}")
    c5.metric("Unrealised P&L", f"₹{snap['unrealized_pnl']:,.2f}")
    st.markdown("#### Place paper order")
    selected = st.selectbox("Stock", symbols, index=symbols.index(symbol) if symbol in symbols else 0, key="trade_symbol")
    selected_data = market_data if selected == symbol else load_historical_dataset(selected)[0]
    price = float(selected_data["Close"].iloc[-1]) if selected_data is not None and not selected_data.empty else 0.0
    st.caption(f"Available price for {selected}: ₹{price:,.2f}" if price else "Load a real dataset for this symbol before trading.")
    quantity = st.number_input("Quantity", min_value=0.0, value=1.0, step=1.0, key="trade_quantity")
    estimated_gross = price * quantity
    estimated_charges = estimated_gross * (engine.brokerage_rate + engine.transaction_charge_rate)
    estimated_total = estimated_gross + estimated_charges + estimated_gross * engine.slippage_rate
    st.caption(f"Estimated transaction value: ₹{estimated_total:,.2f} | Estimated charges: ₹{estimated_charges:,.2f} | Paper trade only")
    confirm = st.checkbox("Confirm this paper order", key="trade_confirm")
    b1, b2 = st.columns(2)
    if b1.button("BUY", type="primary", key="trade_buy", disabled=not confirm):
        try:
            result = engine.buy(selected, quantity, price)
            st.success(f"Bought {result['quantity']:g} {selected} at ₹{result['execution_price']:,.2f}.")
            st.rerun()
        except (ValueError, RuntimeError) as exc:
            st.error(str(exc))
    if b2.button("SELL", key="trade_sell", disabled=not confirm):
        try:
            result = engine.sell(selected, quantity, price)
            st.success(f"Sold {result['quantity']:g} {selected}; realised P&L ₹{result['realized_pnl']:,.2f}.")
            st.rerun()
        except (ValueError, RuntimeError) as exc:
            st.error(str(exc))
    if not snap["holdings"].empty:
        st.markdown("#### Holdings")
        st.dataframe(snap["holdings"], use_container_width=True, hide_index=True)
        allocation = snap["holdings"].copy()
        chart = px.pie(allocation, names="symbol", values="market_value", title="Portfolio allocation", hole=0.45)
        chart.update_layout(template="plotly_dark", height=350)
        st.plotly_chart(chart, use_container_width=True)
    history = engine.transaction_history()
    if not history.empty:
        st.markdown("#### Transaction history")
        st.dataframe(history, use_container_width=True, hide_index=True)
    performance = engine.performance_history()
    if not performance.empty:
        chart = px.line(performance, x="recorded_at", y="total_value", title="Portfolio performance")
        chart.update_layout(template="plotly_dark", height=350, yaxis_title="Portfolio value (INR)")
        st.plotly_chart(chart, use_container_width=True)


def main() -> None:
    st.info("Open StockSense AI and choose Virtual Trading from the sidebar.")
