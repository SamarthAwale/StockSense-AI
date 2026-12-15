"""Multi-instrument comparison from locally available historical data."""

import pandas as pd
import plotly.express as px
import streamlit as st

from modules.data_collection import load_historical_dataset
from modules.ui_components import brand_header, section_title


def render_stock_comparison(symbols: list[str]) -> None:
    brand_header("Stock Comparison")
    selected = st.multiselect("Compare instruments", symbols, default=symbols[:3], key="comparison_symbols")
    if not selected:
        st.info("Select at least one supported instrument.")
        return
    series = {}
    metadata = []
    for symbol in selected:
        frame, updated = load_historical_dataset(symbol)
        if frame is None or frame.empty:
            metadata.append({"Symbol": symbol, "Status": "Unavailable", "Latest date": "—"})
            continue
        normalized = frame["Close"] / frame["Close"].iloc[0] * 100
        series[symbol] = normalized
        metadata.append({"Symbol": symbol, "Status": "Available", "Latest date": str(frame.index[-1].date()), "Return %": (frame["Close"].iloc[-1] / frame["Close"].iloc[0] - 1) * 100, "Volatility %": frame["Close"].pct_change().std() * 100})
    if not series:
        st.warning("None of the selected instruments has a local historical dataset.")
        return
    combined = pd.concat(series, axis=1).dropna(how="all")
    section_title("Normalized performance", "Each available series starts at 100 on its own first available date")
    fig = px.line(combined, x=combined.index, y=combined.columns, labels={"value": "Normalized close", "variable": "Symbol"})
    fig.update_layout(template="plotly_dark", height=450, hovermode="x unified")
    st.plotly_chart(fig, use_container_width=True)
    st.dataframe(pd.DataFrame(metadata), use_container_width=True, hide_index=True)


def main() -> None:
    st.info("Open StockSense AI and choose Stock Comparison from the sidebar.")
