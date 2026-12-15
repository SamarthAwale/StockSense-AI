"""Safe data-management page for real datasets and diagnostics."""

from datetime import date, timedelta

import streamlit as st

from config import SUPPORTED_MARKETS, SUPPORTED_STOCKS
from modules.data_collection import load_csv_market_data, load_historical_dataset
from modules.historical_manager import dataset_catalog, update_dataset, validate_dataset
from modules.ui_components import brand_header


def render_data_center() -> None:
    brand_header("Data Center")
    symbols = SUPPORTED_STOCKS + SUPPORTED_MARKETS
    catalog = dataset_catalog(symbols)
    c1, c2, c3 = st.columns(3)
    c1.metric("Configured instruments", len(catalog))
    c2.metric("Available datasets", int((catalog["Records"] > 0).sum()))
    c3.metric("Stored rows", f"{int(catalog['Records'].sum()):,}")
    selected = st.selectbox("Managed instrument", symbols, key="data_center_symbol")
    tabs = st.tabs(["Overview", "Historical data", "Download", "Upload", "Validation"])
    with tabs[0]:
        st.dataframe(catalog.drop(columns=["Path"], errors="ignore"), use_container_width=True, hide_index=True)
    with tabs[1]:
        frame, updated = load_historical_dataset(selected)
        if frame is None or frame.empty:
            st.info("No managed real dataset exists for this instrument.")
        else:
            st.caption(f"Rows: {len(frame):,} · Range: {frame.index.min().date()} to {frame.index.max().date()} · Updated: {updated}")
            st.dataframe(frame.tail(100), use_container_width=True)
    with tabs[2]:
        start = st.date_input("Start", date.today() - timedelta(days=365 * 5), key="dc_start")
        end = st.date_input("End", date.today(), key="dc_end")
        if st.button("Download real Yahoo Finance data", type="primary", key="dc_download"):
            if start >= end:
                st.error("Start date must be earlier than end date.")
            else:
                with st.spinner("Retrieving real market data..."):
                    frame, metadata = update_dataset(selected, start=start, end=end)
                if metadata["status"] == "success":
                    st.success(f"Stored {len(frame):,} real rows from {metadata['source']}.")
                else:
                    st.warning(metadata.get("error", "Data retrieval was unavailable."))
    with tabs[3]:
        upload = st.file_uploader("CSV with Date, Open, High, Low, Close and Volume", type=["csv"], key="dc_upload")
        if upload is not None and st.button("Validate and save CSV", type="primary", key="dc_save"):
            frame, metadata = load_csv_market_data(upload, selected)
            if metadata["status"] == "success":
                st.success(f"Saved {len(frame):,} cleaned rows for {selected}.")
            else:
                st.error(metadata.get("error", "CSV validation failed."))
    with tabs[4]:
        frame, _ = load_historical_dataset(selected)
        quality = validate_dataset(frame)
        st.metric("Quality score", f"{quality['score']:.1f}/100")
        if quality["issues"]:
            st.warning("; ".join(quality["issues"]))
        else:
            st.success("No validation issues detected.")


def main() -> None:
    render_data_center()
