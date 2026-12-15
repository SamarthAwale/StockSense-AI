"""Shared authenticated page context and cached market-data loading."""

from __future__ import annotations

from datetime import date

import pandas as pd
import streamlit as st

from modules.data_collection import fetch_yahoo_history, load_csv_market_data
from modules.indicators import add_indicators


@st.cache_data(ttl=900, show_spinner=False)
def cached_market_data(symbol: str, start: date, end: date, refresh: bool, uploaded: bytes | None) -> tuple[pd.DataFrame, dict]:
    if uploaded is not None:
        return load_csv_market_data(uploaded, symbol)
    return fetch_yahoo_history(symbol, start, end, use_cache=not refresh)


def current_market_data() -> tuple[pd.DataFrame, dict]:
    symbol = st.session_state.get("selected_symbol", "RELIANCE.NS")
    start = st.session_state.get("start_date", date.today().replace(year=date.today().year - 5))
    end = st.session_state.get("end_date", date.today())
    uploaded = st.session_state.get("uploaded_csv_bytes")
    frame, metadata = cached_market_data(symbol, start, end, bool(st.session_state.get("refresh_data", False)), uploaded)
    return (add_indicators(frame) if frame is not None and not frame.empty else frame), metadata


def selected_symbol() -> str:
    return st.session_state.get("selected_symbol", "RELIANCE.NS")


def advanced_mode() -> bool:
    return st.session_state.get("experience_mode", "Beginner") == "Advanced"
