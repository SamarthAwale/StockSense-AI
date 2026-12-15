"""Transparent, historical-information-only market regime detection."""

from __future__ import annotations

from typing import Any

import pandas as pd

from modules.indicators import add_indicators


def detect_market_regime(frame: pd.DataFrame) -> dict[str, Any]:
    """Classify the latest row using trend, return and volatility evidence."""
    if frame is None or frame.empty or "Close" not in frame:
        return {"regime": "Unavailable", "score": 0.0, "indicators": {}, "explanation": "No historical OHLCV data is available."}
    indicators = add_indicators(frame)
    latest = indicators.iloc[-1]
    close = float(latest["Close"])
    sma20 = latest.get("SMA_20")
    sma50 = latest.get("SMA_50")
    ema20 = latest.get("EMA_20")
    daily_return = latest.get("Daily_Return")
    volatility = latest.get("Rolling_Volatility_20")
    bullish = int(pd.notna(sma20) and close > float(sma20)) + int(pd.notna(sma50) and close > float(sma50)) + int(pd.notna(ema20) and close > float(ema20)) + int(pd.notna(daily_return) and float(daily_return) > 0)
    bearish = int(pd.notna(sma20) and close < float(sma20)) + int(pd.notna(sma50) and close < float(sma50)) + int(pd.notna(ema20) and close < float(ema20)) + int(pd.notna(daily_return) and float(daily_return) < 0)
    score = float(bullish - bearish) / 4.0
    if bullish >= 3:
        regime = "Bullish"
    elif bearish >= 3:
        regime = "Bearish"
    else:
        regime = "Sideways"
    evidence = {"Close": close, "SMA_20": sma20, "SMA_50": sma50, "EMA_20": ema20, "Daily_Return": daily_return, "Rolling_Volatility_20": volatility, "bullish_signals": bullish, "bearish_signals": bearish}
    explanation = f"{bullish} bullish and {bearish} bearish signals from the latest available trading day; volatility is {float(volatility):.2%} over 20 days." if pd.notna(volatility) else f"{bullish} bullish and {bearish} bearish signals; at least 20 returns are needed to estimate volatility."
    return {"regime": regime, "score": score, "indicators": evidence, "as_of": indicators.index[-1], "explanation": explanation}


def regime_history(frame: pd.DataFrame) -> pd.DataFrame:
    """Return a date-indexed regime series using only data through each date."""
    if frame is None or frame.empty:
        return pd.DataFrame(columns=["Regime", "Score"])
    data = add_indicators(frame)
    rows = []
    for index, row in data.iterrows():
        close = float(row["Close"])
        bullish = sum(pd.notna(row.get(column)) and close > float(row[column]) for column in ("SMA_20", "SMA_50", "EMA_20")) + int(pd.notna(row.get("Daily_Return")) and row["Daily_Return"] > 0)
        bearish = sum(pd.notna(row.get(column)) and close < float(row[column]) for column in ("SMA_20", "SMA_50", "EMA_20")) + int(pd.notna(row.get("Daily_Return")) and row["Daily_Return"] < 0)
        rows.append({"Date": index, "Regime": "Bullish" if bullish >= 3 else "Bearish" if bearish >= 3 else "Sideways", "Score": (bullish - bearish) / 4.0})
    return pd.DataFrame(rows).set_index("Date")
