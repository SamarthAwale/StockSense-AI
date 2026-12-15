"""Shared historical-data catalog and maintenance helpers."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pandas as pd

from config import SUPPORTED_MARKETS, SUPPORTED_STOCKS
from modules.data_collection import (
    clean_ohlcv,
    fetch_yahoo_history,
    historical_path,
    historical_metadata_path,
    load_historical_dataset,
    load_historical_metadata,
)

COMPANY_NAMES = {
    "INFY.NS": "Infosys",
    "RELIANCE.NS": "Reliance Industries",
    "TCS.NS": "Tata Consultancy Services",
    "HDFCBANK.NS": "HDFC Bank",
    "ICICIBANK.NS": "ICICI Bank",
    "SBIN.NS": "State Bank of India",
    "TATAMOTORS.NS": "Tata Motors",
    "ITC.NS": "ITC",
    "WIPRO.NS": "Wipro",
    "^NSEI": "NIFTY 50",
    "^NSEBANK": "NIFTY Bank",
}


def validate_dataset(frame: pd.DataFrame | None) -> dict:
    """Return transparent quality checks without silently repairing the input."""
    if frame is None or frame.empty:
        return {"status": "Invalid", "score": 0.0, "missing_values": 0, "issues": ["Dataset is empty"]}
    issues: list[str] = []
    duplicate_dates = int(frame.index.duplicated().sum())
    missing_values = int(frame.isna().sum().sum())
    if duplicate_dates:
        issues.append(f"{duplicate_dates} duplicate dates")
    if missing_values:
        issues.append(f"{missing_values} missing values")
    if not frame.index.is_monotonic_increasing:
        issues.append("Dates are not chronological")
    prices = frame[["Open", "High", "Low", "Close"]]
    negative_prices = int((prices <= 0).sum().sum())
    if negative_prices:
        issues.append(f"{negative_prices} non-positive prices")
    if "Volume" in frame:
        zero_volume = int((frame["Volume"] <= 0).sum())
        if zero_volume:
            issues.append(f"{zero_volume} zero/non-positive volume rows")
    invalid_range = int((frame["High"] < frame["Low"]).sum())
    outside_range = int(((frame["Open"] > frame["High"]) | (frame["Open"] < frame["Low"]) |
                         (frame["Close"] > frame["High"]) | (frame["Close"] < frame["Low"])).sum())
    if invalid_range:
        issues.append(f"{invalid_range} high/low range errors")
    if outside_range:
        issues.append(f"{outside_range} open/close range errors")
    penalty = min(100.0, len(issues) * 12.0 + min(40.0, missing_values / max(1, len(frame)) * 100))
    return {
        "status": "Valid" if not issues else "Attention",
        "score": round(max(0.0, 100.0 - penalty), 1),
        "missing_values": missing_values,
        "duplicate_dates": duplicate_dates,
        "issues": issues,
    }


def dataset_catalog(symbols: list[str] | None = None) -> pd.DataFrame:
    rows = []
    for symbol in symbols or (SUPPORTED_STOCKS + SUPPORTED_MARKETS):
        frame, updated_at = load_historical_dataset(symbol)
        metadata = load_historical_metadata(symbol)
        quality = validate_dataset(frame)
        path = historical_path(symbol)
        if frame is None or frame.empty:
            rows.append({
                "Symbol": symbol,
                "Company": COMPANY_NAMES.get(symbol, symbol),
                "Source": "Not downloaded",
                "Records": 0,
                "First date": "—",
                "Latest date": "—",
                "Last updated": "—",
                "Validation": "Unavailable",
                "Missing values": 0,
                "Quality score": 0.0,
                "Path": str(path),
            })
            continue
        rows.append({
            "Symbol": symbol,
            "Company": COMPANY_NAMES.get(symbol, symbol),
            "Source": metadata.get("source", "Yahoo Finance / uploaded CSV"),
            "Records": len(frame),
            "First date": frame.index.min().date().isoformat(),
            "Latest date": frame.index.max().date().isoformat(),
            "Last updated": updated_at.isoformat() if updated_at else "—",
            "Validation": quality["status"],
            "Missing values": quality["missing_values"],
            "Quality score": quality["score"],
            "Path": str(path),
        })
    return pd.DataFrame(rows)


def update_dataset(
    symbol: str,
    years: int = 5,
    start: date | None = None,
    end: date | None = None,
    interval: str = "1d",
) -> tuple[pd.DataFrame, dict]:
    end = end or date.today()
    start = start or end - timedelta(days=365 * years)
    return fetch_yahoo_history(symbol, start, end, use_cache=False, interval=interval)


def export_dataset(symbol: str) -> tuple[pd.DataFrame | None, str]:
    frame, _ = load_historical_dataset(symbol)
    return frame, historical_path(symbol).name


def delete_dataset(symbol: str) -> bool:
    """Delete only the managed cleaned dataset and metadata; uploaded originals remain."""
    deleted = False
    for path in (historical_path(symbol), historical_metadata_path(symbol)):
        if path.exists():
            path.unlink()
            deleted = True
    return deleted
