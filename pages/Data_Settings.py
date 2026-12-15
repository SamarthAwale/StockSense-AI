"""Data-source and application diagnostics."""

import importlib.util

import streamlit as st

from config import SUPPORTED_MARKETS, SUPPORTED_STOCKS
from database.db_manager import DatabaseManager
from modules.historical_manager import dataset_catalog
from modules.ui_components import brand_header, section_title


def render_data_settings() -> None:
    brand_header("Data Sources & Settings")
    section_title("Application diagnostics", "Read-only diagnostics; no database or cache deletion is exposed here")
    db = DatabaseManager()
    catalog = dataset_catalog()
    c1, c2, c3 = st.columns(3)
    c1.metric("Supported instruments", len(SUPPORTED_STOCKS + SUPPORTED_MARKETS))
    c2.metric("Available datasets", int((catalog["Records"] > 0).sum()))
    c3.metric("Database", "Connected")
    st.dataframe(catalog.drop(columns=["Path"], errors="ignore"), use_container_width=True, hide_index=True)
    section_title("Optional dependency status")
    status = [{"Package": package, "Available": bool(importlib.util.find_spec(package))} for package in ("xgboost", "shap")]
    st.dataframe(status, use_container_width=True, hide_index=True)
    section_title("Stored events")
    st.caption(f"Dataset events: {len(db.dataset_events())} | Portfolio transactions: {len(db.portfolio_transactions())}")
    st.info("Yahoo Finance is unofficial and may be unavailable. Use local datasets or a real CSV upload when live retrieval is unavailable.")


def main() -> None:
    render_data_settings()
