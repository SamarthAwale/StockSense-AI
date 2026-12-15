"""Portfolio analytics view over the existing SQLite paper portfolio."""

import plotly.express as px
import streamlit as st

from modules.ui_components import brand_header, section_title
from modules.virtual_trading import VirtualTradingEngine


def render_portfolio_analytics(symbol: str, market_data) -> None:
    brand_header("Portfolio Analytics")
    price = float(market_data["Close"].iloc[-1]) if market_data is not None and not market_data.empty else 0.0
    snapshot = VirtualTradingEngine().snapshot({symbol: price} if price else {})
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Portfolio value", f"₹{snapshot['total_value']:,.2f}")
    c2.metric("Available cash", f"₹{snapshot['cash_balance']:,.2f}")
    c3.metric("Realised P&L", f"₹{snapshot['realized_pnl']:,.2f}")
    c4.metric("Unrealised P&L", f"₹{snapshot['unrealized_pnl']:,.2f}")
    holdings = snapshot["holdings"]
    if holdings.empty:
        st.info("Your virtual portfolio has no holdings yet. Use Virtual Trading to place a paper BUY order.")
    else:
        section_title("Holdings distribution")
        left, right = st.columns(2)
        with left:
            st.dataframe(holdings, use_container_width=True, hide_index=True)
        with right:
            fig = px.pie(holdings, names="symbol", values="market_value", hole=.45)
            fig.update_layout(template="plotly_dark", height=360)
            st.plotly_chart(fig, use_container_width=True)
    performance = VirtualTradingEngine().performance_history()
    if not performance.empty:
        section_title("Portfolio performance")
        fig = px.line(performance, x="recorded_at", y="total_value", labels={"total_value": "Portfolio value (INR)"})
        fig.update_layout(template="plotly_dark", height=360)
        st.plotly_chart(fig, use_container_width=True)


def main() -> None:
    st.info("Open StockSense AI and choose Portfolio Analytics from the sidebar.")
