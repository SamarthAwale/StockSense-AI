from __future__ import annotations

import pandas as pd


FEATURE_DESCRIPTIONS = {
    "SMA_20": "20-trading-day simple moving average of close.",
    "SMA_50": "50-trading-day simple moving average of close.",
    "SMA_200": "200-trading-day simple moving average of close.",
    "EMA_12": "12-trading-day exponential moving average of close.",
    "EMA_26": "26-trading-day exponential moving average of close.",
    "EMA_20": "20-trading-day exponential moving average of close.",
    "RSI_14": "14-trading-day relative strength index.",
    "MACD": "12-day EMA minus 26-day EMA.",
    "MACD_signal": "9-trading-day EMA of MACD.",
    "Bollinger_Middle": "20-trading-day simple moving average.",
    "Bollinger_Upper": "Upper 2-standard-deviation Bollinger Band.",
    "Bollinger_Lower": "Lower 2-standard-deviation Bollinger Band.",
    "ATR_14": "14-trading-day average true range.",
    "Volume_SMA_20": "20-trading-day average volume.",
    "Daily_Return": "Percentage close-to-close return.",
    "Rolling_Volatility_20": "20-trading-day standard deviation of daily returns.",
    "Volume_Change": "Percentage change in trading volume.",
    "Close_Lag_1": "Close price from one trading day earlier.",
    "Close_Lag_2": "Close price from two trading days earlier.",
    "Close_Lag_5": "Close price from five trading days earlier.",
    "Volume_Lag_1": "Trading volume from one trading day earlier.",
}


def add_indicators(frame: pd.DataFrame) -> pd.DataFrame:
    """Add only information that would have been available on each date."""
    if frame is None or frame.empty:
        return frame.copy() if frame is not None else pd.DataFrame()

    frame = frame.copy().sort_index()
    close = frame["Close"]

    frame["SMA_20"] = close.rolling(window=20, min_periods=20).mean()
    frame["SMA_50"] = close.rolling(window=50, min_periods=50).mean()
    frame["SMA_200"] = close.rolling(window=200, min_periods=200).mean()
    frame["EMA_20"] = close.ewm(span=20, adjust=False).mean()
    frame["EMA_12"] = close.ewm(span=12, adjust=False).mean()
    frame["EMA_26"] = close.ewm(span=26, adjust=False).mean()

    delta = close.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    average_gain = gain.ewm(alpha=1 / 14, adjust=False, min_periods=14).mean()
    average_loss = loss.ewm(alpha=1 / 14, adjust=False, min_periods=14).mean()
    relative_strength = average_gain / average_loss.replace(0, pd.NA)
    frame["RSI_14"] = 100 - (100 / (1 + relative_strength))

    frame["MACD"] = frame["EMA_12"] - frame["EMA_26"]
    frame["MACD_signal"] = frame["MACD"].ewm(span=9, adjust=False).mean()

    frame["Bollinger_Middle"] = frame["SMA_20"]
    rolling_std = close.rolling(window=20, min_periods=20).std()
    frame["Bollinger_Upper"] = frame["Bollinger_Middle"] + 2 * rolling_std
    frame["Bollinger_Lower"] = frame["Bollinger_Middle"] - 2 * rolling_std

    previous_close = close.shift(1)
    true_range = pd.concat(
        [frame["High"] - frame["Low"],
         (frame["High"] - previous_close).abs(),
         (frame["Low"] - previous_close).abs()],
        axis=1,
    ).max(axis=1)
    frame["ATR_14"] = true_range.rolling(window=14, min_periods=14).mean()
    frame["Volume_SMA_20"] = frame["Volume"].rolling(window=20, min_periods=20).mean()

    frame["Daily_Return"] = close.pct_change(fill_method=None)
    frame["Rolling_Volatility_20"] = (
        frame["Daily_Return"].rolling(window=20, min_periods=20).std()
    )
    frame["Volume_Change"] = frame["Volume"].pct_change(fill_method=None)
    for lag in (1, 2, 5):
        frame[f"Close_Lag_{lag}"] = close.shift(lag)
    frame["Volume_Lag_1"] = frame["Volume"].shift(1)
    return frame
