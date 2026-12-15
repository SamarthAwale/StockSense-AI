import numpy as np
import pandas as pd

from modules.regime_detection import detect_market_regime, regime_history


def _frame(values):
    close = np.asarray(values, dtype=float)
    index = pd.date_range("2024-01-01", periods=len(close), freq="B")
    return pd.DataFrame({"Open": close, "High": close + 1, "Low": close - 1, "Close": close, "Volume": 1000}, index=index)


def test_regime_detects_bullish_without_future_data():
    result = detect_market_regime(_frame(np.arange(1, 81)))
    assert result["regime"] == "Bullish"
    assert result["as_of"] == pd.Timestamp("2024-04-19")


def test_regime_detects_bearish_and_history_is_date_indexed():
    result = detect_market_regime(_frame(np.arange(80, 0, -1)))
    assert result["regime"] == "Bearish"
    history = regime_history(_frame(np.arange(80, 0, -1)))
    assert history.index.is_monotonic_increasing
    assert set(history["Regime"].unique()).issubset({"Bullish", "Bearish", "Sideways"})


def test_regime_handles_missing_data():
    result = detect_market_regime(pd.DataFrame())
    assert result["regime"] == "Unavailable"
