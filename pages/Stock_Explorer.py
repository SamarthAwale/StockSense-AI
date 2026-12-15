"""Stock discovery and technical chart view."""

import plotly.graph_objects as go
import streamlit as st

from modules.data_collection import load_historical_dataset
from modules.ui_components import brand_header, section_title

ROW_RANGE_KEY = "explorer_row_range_v2"


def normalize_row_range(selected_range, row_count: int) -> tuple[int, int] | None:
    """Return a valid 1-based inclusive row range for ``row_count`` rows.

    The range widget should return a two-item tuple.  A scalar is accepted only
    as defensive handling for a stale Streamlit session-state value left by an
    older single-value widget; it is converted to a deterministic range before
    any tuple unpacking occurs.
    """
    if row_count <= 0:
        return None
    if isinstance(selected_range, (tuple, list)) and len(selected_range) == 2:
        start, end = selected_range
    elif isinstance(selected_range, int) and not isinstance(selected_range, bool):
        start, end = 1, selected_range
    else:
        start, end = 1, row_count
    start = max(1, min(int(start), row_count))
    end = max(1, min(int(end), row_count))
    return (min(start, end), max(start, end))


def visible_row_slice(data, selected_range: tuple[int, int] | int | None):
    """Return a safe 1-based inclusive row window for the explorer."""
    if data is None or data.empty or selected_range is None:
        return data
    bounded_range = normalize_row_range(selected_range, len(data))
    if bounded_range is None:
        return data
    start, end = bounded_range
    return data.iloc[start - 1:end]


def render_stock_explorer(symbol: str, market_data, symbols: list[str]) -> None:
    selected = st.selectbox("Instrument", symbols, index=symbols.index(symbol) if symbol in symbols else 0, key="explorer_symbol")
    data = market_data if selected == symbol else load_historical_dataset(selected)[0]
    brand_header("Stock Explorer", selected)
    if data is None or data.empty:
        st.info("No real cached dataset is available for this instrument. Use Data Center to download or upload one.")
        return
    section_title("Historical price explorer", f"{len(data):,} rows · {data.index.min().date()} to {data.index.max().date()}")
    if len(data) >= 30:
        default_start = max(1, len(data) - 250 + 1)
        selected_range = st.slider(
            "Visible row range",
            min_value=1,
            max_value=len(data),
            value=(default_start, len(data)),
            step=1,
            key=ROW_RANGE_KEY,
        )
        view = visible_row_slice(data, normalize_row_range(selected_range, len(data)))
    else:
        st.caption(f"Showing all {len(data)} available rows; the range selector activates at 30 rows.")
        view = data
    chart = go.Figure(go.Candlestick(x=view.index, open=view["Open"], high=view["High"], low=view["Low"], close=view["Close"], name="OHLC"))
    for column, color in (("SMA_20", "#3B82F6"), ("SMA_50", "#8B5CF6")):
        if column in view:
            chart.add_trace(go.Scatter(x=view.index, y=view[column], name=column, line={"color": color}))
    chart.update_layout(template="plotly_dark", height=520, xaxis_rangeslider_visible=False, hovermode="x unified", legend_orientation="h")
    st.plotly_chart(chart, use_container_width=True)
    vchart = go.Figure(go.Bar(x=view.index, y=view["Volume"], name="Volume", marker_color="#334155"))
    vchart.update_layout(template="plotly_dark", height=220, margin={"l": 10, "r": 10, "t": 10, "b": 10})
    st.plotly_chart(vchart, use_container_width=True)
    st.dataframe(view.tail(100), use_container_width=True)


def main() -> None:
    st.info("Open StockSense AI and choose Stock Explorer from the sidebar.")
