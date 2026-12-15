from __future__ import annotations

import os
from pathlib import Path
from typing import Any

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass


PROJECT_ROOT = Path(__file__).resolve().parent
DATA_DIR = PROJECT_ROOT / "data"
CACHE_DIR = DATA_DIR / "cache"
HISTORICAL_DIR = DATA_DIR / "historical"
UPLOAD_DIR = DATA_DIR / "uploads"
MODEL_DIR = PROJECT_ROOT / "models"


def get_setting(name: str, default: str | None = None) -> str | None:
    """Read configuration from environment variables, then Streamlit secrets."""
    value = os.getenv(name)
    if value:
        return value.strip()
    try:
        import streamlit as st
        value = st.secrets.get(name)
        if value is not None:
            return str(value).strip()
    except Exception:
        pass
    return default


APP_ENV = get_setting("APP_ENV", "development") or "development"
MARKET_DATA_API_KEY = get_setting("MARKET_DATA_API_KEY")
AI_API_KEY = get_setting("AI_API_KEY")
DATABASE_URL = get_setting("DATABASE_URL")

_database_override = get_setting("DATABASE_PATH")
if not _database_override and DATABASE_URL and DATABASE_URL.startswith("sqlite:///"):
    _database_override = DATABASE_URL.removeprefix("sqlite:///")
DATABASE_PATH = Path(_database_override).expanduser() if _database_override else PROJECT_ROOT / "stocksense.db"
if not DATABASE_PATH.is_absolute():
    DATABASE_PATH = (PROJECT_ROOT / DATABASE_PATH).resolve()

SUPPORTED_STOCKS = [
    "RELIANCE.NS",
    "TCS.NS",
    "INFY.NS",
    "HDFCBANK.NS",
    "ICICIBANK.NS",
    "TATAMOTORS.NS",
    "SBIN.NS",
    "ITC.NS",
    "WIPRO.NS",
]
SUPPORTED_MARKETS = ["^NSEI", "^NSEBANK"]


def ensure_directories() -> None:
    for directory in (
        DATA_DIR,
        CACHE_DIR,
        HISTORICAL_DIR,
        UPLOAD_DIR,
        MODEL_DIR,
    ):
        directory.mkdir(parents=True, exist_ok=True)
