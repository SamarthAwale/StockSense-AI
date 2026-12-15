from __future__ import annotations

import io
import ipaddress
import json
import logging
import os
import socket
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import BinaryIO
from urllib.parse import urlparse

import pandas as pd
import requests

from config import CACHE_DIR, HISTORICAL_DIR, UPLOAD_DIR, ensure_directories


LOGGER = logging.getLogger(__name__)
OHLCV_COLUMNS = ["Open", "High", "Low", "Close", "Volume"]
OPTIONAL_COLUMNS = ["Adj Close"]
PROXY_ENV_NAMES = (
    "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY",
    "http_proxy", "https_proxy", "all_proxy",
)
RETRY_DELAYS_SECONDS = (0.8, 1.6, 3.2)


def configured_proxy() -> dict:
    """Inspect proxy configuration without returning credentials."""
    values = {}
    for name in PROXY_ENV_NAMES:
        value = os.environ.get(name, "").strip()
        if value:
            values[name] = value
    # Requests uses uppercase variables on Windows when both forms exist.
    selected = next(
        (values[name] for name in ("HTTPS_PROXY", "https_proxy", "ALL_PROXY", "all_proxy", "HTTP_PROXY", "http_proxy") if name in values),
        None,
    )
    if not selected:
        return {"configured": False, "status": "not_configured", "environment": list(values)}
    parsed = urlparse(selected if "://" in selected else f"http://{selected}")
    host = parsed.hostname or "unknown"
    try:
        port = parsed.port or (443 if parsed.scheme == "https" else 80)
    except ValueError:
        port = None
    endpoint = f"{host}:{port if port is not None else 'invalid'}"
    result = {
        "configured": True,
        "status": "configured",
        "host": host,
        "port": port,
        "endpoint": endpoint,
        "environment": list(values),
    }
    if not parsed.hostname or port is None:
        result.update(status="invalid", message=f"Configured proxy {endpoint} is invalid.")
        return result
    try:
        with socket.create_connection((host, port), timeout=2.0):
            result.update(status="reachable", message=f"Configured proxy {endpoint} is reachable.")
    except ConnectionRefusedError:
        result.update(status="refused", message=f"Configured proxy {endpoint} refused the connection.")
    except (TimeoutError, socket.timeout):
        result.update(status="timeout", message=f"Configured proxy {endpoint} did not respond to the connectivity probe.")
    except OSError as exc:
        result.update(status="unreachable", message=f"Configured proxy {endpoint} is unreachable: {exc}")
    return result


def yahoo_http_session() -> tuple[requests.Session, dict]:
    """Create a session that respects healthy proxies and bypasses refused ones."""
    proxy = configured_proxy()
    session = requests.Session()
    session.headers.update({"User-Agent": "StockSenseAI/1.0"})
    if proxy.get("status") in {"refused", "invalid"}:
        # This is scoped to this session; process environment variables are preserved.
        session.trust_env = False
        proxy["mode"] = "direct_retry"
    else:
        session.trust_env = True
        proxy["mode"] = "configured" if proxy.get("configured") else "direct"
    return session, proxy


def _proxy_error_message(proxy: dict) -> str:
    if not proxy.get("configured"):
        return "No HTTP proxy is configured."
    endpoint = proxy.get("endpoint", "unknown proxy")
    if proxy.get("status") in {"refused", "invalid", "unreachable", "timeout"}:
        return f"Configured proxy {endpoint}: {proxy.get('message', 'unavailable')}. A direct retry is permitted only after the request itself fails through this proxy."
    return f"Configured proxy {endpoint} was used."


def _is_proxy_connection_failure(exc: Exception) -> bool:
    text = str(exc).lower()
    return isinstance(exc, requests.exceptions.ProxyError) or any(
        marker in text
        for marker in ("winerror 10061", "connection refused", "unable to connect to proxy")
    )


def _is_loopback_proxy(proxy: dict) -> bool:
    try:
        return bool(proxy.get("host")) and ipaddress.ip_address(proxy["host"]).is_loopback
    except ValueError:
        return str(proxy.get("host", "")).lower() in {"localhost", "localhost.localdomain"}


def clean_ohlcv(frame: pd.DataFrame) -> pd.DataFrame:
    """Clean duplicate, invalid and timezone-inconsistent OHLCV market data."""
    if frame is None or frame.empty:
        return pd.DataFrame(columns=OHLCV_COLUMNS)

    frame = frame.copy()
    frame.columns = [str(column).strip().title() for column in frame.columns]
    missing = [column for column in OHLCV_COLUMNS if column not in frame.columns]
    if missing:
        raise ValueError(f"Missing required OHLCV columns: {', '.join(missing)}")
    if isinstance(frame.index, pd.MultiIndex):
        raise ValueError("Unexpected multi-level Yahoo Finance index")

    frame.index = pd.to_datetime(frame.index, errors="coerce")
    frame = frame.loc[frame.index.notna()].sort_index()
    frame = frame[~frame.index.duplicated(keep="last")]

    for column in OHLCV_COLUMNS:
        frame[column] = pd.to_numeric(frame[column], errors="coerce")
    if "Adj Close" in frame.columns:
        frame["Adj Close"] = pd.to_numeric(frame["Adj Close"], errors="coerce")
    frame = frame.replace([float("inf"), float("-inf")], pd.NA)
    frame = frame.dropna(subset=["Open", "High", "Low", "Close"])
    frame["Volume"] = frame["Volume"].fillna(0).clip(lower=0)

    valid_price_rows = (
        (frame["High"] >= frame[["Open", "Close", "Low"]].max(axis=1))
        & (frame["Low"] <= frame[["Open", "Close", "High"]].min(axis=1))
        & (frame[["Open", "High", "Low", "Close"]] > 0).all(axis=1)
    )
    frame = frame.loc[valid_price_rows]

    if getattr(frame.index, "tz", None) is not None:
        frame.index = frame.index.tz_convert(None)
    frame.index = frame.index.normalize()
    output_columns = OHLCV_COLUMNS + (["Adj Close"] if "Adj Close" in frame.columns else [])
    return frame[output_columns].astype("float64")


def cache_path(symbol: str, start: date, end: date, interval: str = "1d") -> Path:
    safe_symbol = "".join(
        character if character.isalnum() or character in "-_" else "_"
        for character in symbol
    )
    interval_suffix = "" if interval == "1d" else f"_{interval.replace('/', '_')}"
    return CACHE_DIR / f"{safe_symbol}_{start.isoformat()}_{end.isoformat()}{interval_suffix}.csv"


def load_cached(
    symbol: str,
    start: date,
    end: date,
    max_age_hours: int = 24,
    interval: str = "1d",
) -> tuple[pd.DataFrame | None, datetime | None]:
    ensure_directories()
    path = cache_path(symbol, start, end, interval)
    if not path.exists():
        return None, None

    modified = datetime.fromtimestamp(path.stat().st_mtime)
    if datetime.now() - modified > timedelta(hours=max_age_hours):
        return None, modified

    try:
        frame = pd.read_csv(path, index_col=0, parse_dates=True)
        return clean_ohlcv(frame), modified
    except Exception as exc:
        LOGGER.warning("Could not read cached data for %s: %s", symbol, exc)
        return None, modified


def save_cache(frame: pd.DataFrame, symbol: str, start: date, end: date, interval: str = "1d") -> None:
    ensure_directories()
    path = cache_path(symbol, start, end, interval)
    frame.to_csv(path)


def historical_path(symbol: str) -> Path:
    """Return the canonical shared real-data CSV path for an instrument."""
    filename_aliases = {"^NSEI": "NIFTY50", "^NSEBANK": "BANKNIFTY"}
    symbol = filename_aliases.get(symbol.upper(), symbol.upper())
    safe_symbol = "".join(
        character if character.isalnum() or character in "-_" else "_"
        for character in symbol.upper()
    )
    return HISTORICAL_DIR / f"{safe_symbol}.csv"


def historical_metadata_path(symbol: str) -> Path:
    return historical_path(symbol).with_suffix(".json")


def load_historical_metadata(symbol: str) -> dict:
    path = historical_metadata_path(symbol)
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        LOGGER.warning("Could not read metadata for %s: %s", symbol, exc)
        return {}


def load_historical_dataset(symbol: str) -> tuple[pd.DataFrame | None, datetime | None]:
    path = historical_path(symbol)
    if not path.exists():
        return None, None
    modified = datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc)
    try:
        frame = pd.read_csv(path, index_col=0, parse_dates=True)
        cleaned = clean_ohlcv(frame)
        return (cleaned if not cleaned.empty else None), modified
    except Exception as exc:
        LOGGER.warning("Could not read historical data for %s: %s", symbol, exc)
        return None, modified


def save_historical_dataset(frame: pd.DataFrame, symbol: str, source: str = "Yahoo Finance") -> None:
    ensure_directories()
    clean_ohlcv(frame).to_csv(historical_path(symbol))
    historical_metadata_path(symbol).write_text(
        json.dumps({"source": source, "updated_at": datetime.now(timezone.utc).isoformat()}),
        encoding="utf-8",
    )
    try:
        from database.db_manager import DatabaseManager
        DatabaseManager().save_dataset_event(
            symbol=symbol,
            source=source,
            event_type="download" if "Yahoo" in source else "upload",
            record_count=len(frame),
            validation_status="stored",
        )
    except Exception as exc:
        LOGGER.warning("Could not record dataset event for %s: %s", symbol, exc)


def _slice_dates(frame: pd.DataFrame, start: date, end: date) -> pd.DataFrame:
    if frame is None or frame.empty:
        return pd.DataFrame(columns=OHLCV_COLUMNS)
    return frame.loc[(frame.index.date >= start) & (frame.index.date <= end)].copy()


def _download_yahoo_chart(
    symbol: str,
    start: date,
    end: date,
    session: requests.Session | None = None,
    interval: str = "1d",
) -> pd.DataFrame:
    """Retrieve the same Yahoo historical chart data without yfinance's local cache."""
    period1 = int(datetime(start.year, start.month, start.day, tzinfo=timezone.utc).timestamp())
    period2 = int(datetime(end.year, end.month, end.day, tzinfo=timezone.utc).timestamp()) + 86400
    response = (session or requests.Session()).get(
        f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}",
        params={
            "period1": period1,
            "period2": period2,
            "interval": interval,
            "events": "history",
            "includeAdjustedClose": "true",
        },
        timeout=15,
    )
    response.raise_for_status()
    payload = response.json()
    result = (payload.get("chart", {}).get("result") or [None])[0]
    if not result or not result.get("timestamp"):
        raise ValueError("Yahoo chart API returned no rows")
    quote = result["indicators"]["quote"][0]
    frame = pd.DataFrame(quote, index=pd.to_datetime(result["timestamp"], unit="s", utc=True).tz_convert(None))
    adjusted = result.get("indicators", {}).get("adjclose", [{}])[0].get("adjclose")
    if adjusted is not None:
        frame["Adj Close"] = adjusted
    frame.index.name = "Date"
    return clean_ohlcv(frame)


def fetch_yahoo_history(
    symbol: str,
    start: date,
    end: date,
    use_cache: bool = True,
    interval: str = "1d",
) -> tuple[pd.DataFrame, dict]:
    """Fetch OHLCV data with cache fallback."""
    ensure_directories()
    if use_cache:
        cached, cached_at = load_cached(symbol, start, end, interval=interval)
        if cached is not None:
            return cached, {
                "source": "Local cache",
                "retrieved_at": cached_at.isoformat() if cached_at else None,
                "symbol": symbol,
                "status": "success",
                "is_real": True,
            }

    historical, historical_at = load_historical_dataset(symbol)
    http_session, proxy = yahoo_http_session()
    proxy_message = _proxy_error_message(proxy)

    try:
        import yfinance as yf
    except ImportError:
        if historical is not None:
            return _slice_dates(historical, start, end), {
                "source": "Local historical CSV",
                "retrieved_at": historical_at.isoformat() if historical_at else None,
                "symbol": symbol,
                "status": "fallback",
                "is_real": True,
                "error": "yfinance is not installed; using the latest cached real data.",
                "proxy": proxy,
                "proxy_message": proxy_message,
            }
        return pd.DataFrame(columns=OHLCV_COLUMNS), {
            "source": "Yahoo Finance",
            "retrieved_at": datetime.now(timezone.utc).isoformat(),
            "symbol": symbol,
            "status": "error",
            "error": "The yfinance package is not installed.",
            "proxy": proxy,
            "proxy_message": proxy_message,
        }

    last_error: Exception | None = None
    for attempt, delay in enumerate(RETRY_DELAYS_SECONDS, start=1):
        try:
            retrieval_source = "Yahoo Finance"
            frame = yf.download(
                symbol,
                start=start.isoformat(),
                end=(end + timedelta(days=1)).isoformat(),
                auto_adjust=False,
                progress=False,
                threads=False,
                timeout=15,
                interval=interval,
            )
            if frame.empty:
                LOGGER.warning("yfinance returned no rows for %s; trying Yahoo chart API", symbol)
                frame = _download_yahoo_chart(symbol, start, end, http_session, interval)
                retrieval_source = "Yahoo Finance chart API"
            if isinstance(frame.columns, pd.MultiIndex):
                frame.columns = frame.columns.get_level_values(0)
            frame = clean_ohlcv(frame)
            if frame.empty:
                raise ValueError("No valid OHLCV rows remained after cleaning")

            merged = pd.concat([historical, frame]) if historical is not None else frame
            merged = clean_ohlcv(merged)
            save_historical_dataset(merged, symbol, retrieval_source)
            save_cache(frame, symbol, start, end, interval)
            return frame, {
                "source": retrieval_source,
                "retrieved_at": datetime.now(timezone.utc).isoformat(),
                "symbol": symbol,
                "status": "success",
                "is_real": True,
                "proxy": proxy,
                "proxy_message": proxy_message,
            }
        except Exception as exc:
            try:
                # Some yfinance versions reject a requests.Session; the same
                # real Yahoo response is still usable through the chart API.
                fallback_frame = clean_ohlcv(_download_yahoo_chart(symbol, start, end, http_session, interval))
                if not fallback_frame.empty:
                    merged = pd.concat([historical, fallback_frame]) if historical is not None else fallback_frame
                    save_historical_dataset(clean_ohlcv(merged), symbol, "Yahoo Finance chart API")
                    save_cache(fallback_frame, symbol, start, end, interval)
                    return fallback_frame, {
                        "source": "Yahoo Finance chart API",
                        "retrieved_at": datetime.now(timezone.utc).isoformat(),
                        "symbol": symbol,
                        "status": "success",
                        "is_real": True,
                        "proxy": proxy,
                        "proxy_message": proxy_message,
                    }
            except Exception as fallback_exc:
                LOGGER.debug("Yahoo chart API fallback failed for %s: %s", symbol, fallback_exc)
            if proxy.get("configured") and _is_loopback_proxy(proxy) and http_session.trust_env and _is_proxy_connection_failure(exc):
                LOGGER.warning(
                    "Proxy request failed for %s via %s; retrying directly without changing process environment",
                    symbol,
                    proxy.get("endpoint", "unknown proxy"),
                )
                http_session = requests.Session()
                http_session.headers.update({"User-Agent": "StockSenseAI/1.0"})
                http_session.trust_env = False
                proxy["mode"] = "direct_retry"
            last_error = exc
            LOGGER.warning("Yahoo Finance attempt %s/%s failed for %s via %s: %s", attempt, len(RETRY_DELAYS_SECONDS), symbol, proxy.get("mode"), exc)
            if attempt < len(RETRY_DELAYS_SECONDS):
                time.sleep(delay)

    if historical is not None:
        sliced = _slice_dates(historical, start, end)
        if not sliced.empty:
            return sliced, {
                "source": "Local historical CSV",
                "retrieved_at": historical_at.isoformat() if historical_at else None,
                "symbol": symbol,
                "status": "fallback",
                "is_real": True,
                "error": f"Yahoo Finance unavailable; using cached real data: {last_error}",
                "proxy": proxy,
                "proxy_message": proxy_message,
            }
    return pd.DataFrame(columns=OHLCV_COLUMNS), {
        "source": "Yahoo Finance",
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
        "symbol": symbol,
        "status": "error",
        "error": f"No live or cached real data is available: {last_error}. {proxy_message}",
        "proxy": proxy,
        "proxy_message": proxy_message,
    }


def test_yahoo_connection(symbol: str = "RELIANCE.NS") -> dict:
    """Perform a real, uncached Yahoo request for the Data Center diagnostic."""
    http_session, proxy = yahoo_http_session()
    end = date.today()
    start = end - timedelta(days=10)
    try:
        frame = _download_yahoo_chart(symbol, start, end, http_session)
        if frame.empty:
            raise ValueError("Yahoo returned an empty response")
        result = {
            "status": "success",
            "symbol": symbol,
            "source": "Yahoo Finance chart API",
            "rows": len(frame),
            "retrieved_at": datetime.now(timezone.utc).isoformat(),
            "proxy": proxy,
            "proxy_message": _proxy_error_message(proxy),
        }
        _record_connection_test(result)
        return result
    except Exception as exc:
        if proxy.get("configured") and _is_loopback_proxy(proxy) and http_session.trust_env and _is_proxy_connection_failure(exc):
            LOGGER.warning(
                "Connection test proxy failed for %s via %s; trying one direct request",
                symbol,
                proxy.get("endpoint", "unknown proxy"),
            )
            direct_session = requests.Session()
            direct_session.headers.update({"User-Agent": "StockSenseAI/1.0"})
            direct_session.trust_env = False
            proxy["mode"] = "direct_retry"
            try:
                frame = _download_yahoo_chart(symbol, start, end, direct_session)
                if not frame.empty:
                    result = {
                        "status": "success",
                        "symbol": symbol,
                        "source": "Yahoo Finance chart API (direct retry)",
                        "rows": len(frame),
                        "retrieved_at": datetime.now(timezone.utc).isoformat(),
                        "proxy": proxy,
                        "proxy_message": _proxy_error_message(proxy),
                    }
                    _record_connection_test(result)
                    return result
            except Exception as direct_exc:
                LOGGER.error("Direct Yahoo connection retry failed for %s: %s", symbol, direct_exc)
                exc = direct_exc
        endpoint = proxy.get("endpoint", "none")
        message = f"Yahoo connection failed for {symbol}: {exc}. Proxy endpoint: {endpoint}. {_proxy_error_message(proxy)}"
        LOGGER.error(message)
        result = {
            "status": "error",
            "symbol": symbol,
            "source": "Yahoo Finance chart API",
            "rows": 0,
            "retrieved_at": datetime.now(timezone.utc).isoformat(),
            "proxy": proxy,
            "proxy_message": _proxy_error_message(proxy),
            "error": message,
        }
        _record_connection_test(result)
        return result


def _record_connection_test(result: dict) -> None:
    try:
        from database.db_manager import DatabaseManager
        DatabaseManager().save_connection_test(
            symbol=result.get("symbol"),
            status=result.get("status"),
            source=result.get("source"),
            proxy_endpoint=(result.get("proxy") or {}).get("endpoint"),
            error=result.get("error"),
            tested_at=result.get("retrieved_at"),
        )
    except Exception as exc:
        LOGGER.warning("Could not record Yahoo connection test: %s", exc)


def load_csv_market_data(
    upload: BinaryIO | bytes | str,
    symbol: str | None = None,
) -> tuple[pd.DataFrame, dict]:
    """Load a user CSV containing Date plus OHLCV columns."""
    try:
        if hasattr(upload, "read"):
            frame = pd.read_csv(upload)
        elif isinstance(upload, bytes):
            frame = pd.read_csv(io.BytesIO(upload))
        else:
            frame = pd.read_csv(upload)
        original_frame = frame.copy()

        date_candidates = [
            column for column in frame.columns
            if str(column).strip().lower() in {"date", "datetime", "timestamp"}
        ]
        if not date_candidates:
            raise ValueError("CSV must contain a Date, Datetime or Timestamp column")

        date_column = date_candidates[0]
        frame = frame.rename(columns={date_column: "Date"})
        frame["Date"] = pd.to_datetime(frame["Date"], errors="coerce")
        frame = frame.loc[frame["Date"].notna()].set_index("Date")
        if symbol:
            ensure_directories()
            safe_symbol = "".join(c if c.isalnum() or c in "-_" else "_" for c in symbol.upper())
            original_frame.to_csv(UPLOAD_DIR / f"{safe_symbol}_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}.csv", index=False)
        frame = clean_ohlcv(frame)
        if frame.empty:
            raise ValueError("CSV has no valid OHLCV rows")
        if symbol:
            save_historical_dataset(frame, symbol, "Uploaded CSV")

        return frame, {
            "source": "CSV upload",
            "retrieved_at": datetime.now(timezone.utc).isoformat(),
            "symbol": "Uploaded CSV",
            "status": "success",
            "is_real": True,
        }
    except Exception as exc:
        LOGGER.exception("CSV market-data upload failed")
        return pd.DataFrame(columns=OHLCV_COLUMNS), {
            "source": "CSV upload",
            "retrieved_at": datetime.now(timezone.utc).isoformat(),
            "symbol": "Uploaded CSV",
            "status": "error",
            "error": str(exc),
        }
