import numpy as np
import pandas as pd

from modules.data_collection import clean_ohlcv, load_csv_market_data
from modules.preprocessing import chronological_split, prepare_supervised_data


def test_clean_ohlcv_removes_duplicates_and_invalid_rows():
    index = pd.to_datetime(["2025-01-01", "2025-01-01", "2025-01-02"])
    frame = pd.DataFrame(
        {
            "Open": [100, 101, 103],
            "High": [105, 106, 108],
            "Low": [99, 100, 102],
            "Close": [104, 105, 107],
            "Volume": [1000, 1100, 1200],
        },
        index=index,
    )
    cleaned = clean_ohlcv(frame)
    assert len(cleaned) == 2
    assert cleaned.index.is_monotonic_increasing
    assert cleaned["Volume"].isna().sum() == 0


def test_csv_loader_accepts_valid_ohlcv():
    csv = (
        "Date,Open,High,Low,Close,Volume\n"
        "2025-01-01,100,105,99,104,1000\n"
        "2025-01-02,104,108,103,107,1200\n"
    )
    frame, metadata = load_csv_market_data(csv.encode("utf-8"))
    assert metadata["status"] == "success"
    assert len(frame) == 2
    assert list(frame.columns) == ["Open", "High", "Low", "Close", "Volume"]


def test_chronological_split_is_not_shuffled():
    dates = pd.date_range("2024-01-01", periods=100, freq="D")
    close = pd.Series(100 + np.arange(100), index=dates)
    features = pd.DataFrame({"Close_Lag_1": close.shift(1)}, index=dates).dropna()
    close = close.loc[features.index]
    direction = (close.diff().fillna(1) > 0).astype("int8")
    split = chronological_split(features, close, direction)
    assert split["X_train"].index[-1] < split["X_validation"].index[0]
    assert split["X_validation"].index[-1] < split["X_test"].index[0]


def test_targets_are_next_day_close_and_direction():
    dates = pd.date_range("2024-01-01", periods=80, freq="B")
    close = 100 + np.sin(np.arange(80) / 5) * 5 + np.arange(80) * 0.2
    frame = pd.DataFrame(
        {
            "Open": close,
            "High": close + 1,
            "Low": close - 1,
            "Close": close,
            "Volume": np.full(80, 100000),
        },
        index=dates,
    )
    features, target_close, target_direction = prepare_supervised_data(frame)
    assert len(features) == len(target_close) == len(target_direction)
    assert set(target_direction.unique()).issubset({0, 1})
