from __future__ import annotations

import numpy as np
import pandas as pd

from modules.indicators import add_indicators


FEATURE_COLUMNS = [
    "SMA_20",
    "SMA_50",
    "EMA_20",
    "RSI_14",
    "MACD",
    "MACD_signal",
    "Daily_Return",
    "Rolling_Volatility_20",
    "Volume_Change",
    "Close_Lag_1",
    "Close_Lag_2",
    "Close_Lag_5",
    "Volume_Lag_1",
]


def prepare_supervised_data(
    frame: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.Series, pd.Series]:
    """Create next-day targets; features contain no future observations."""
    frame = add_indicators(frame)
    frame["Target_Close"] = frame["Close"].shift(-1)
    frame["Target_Direction"] = (
        frame["Target_Close"] > frame["Close"]
    ).astype("int8")

    supervised = frame.dropna(
        subset=FEATURE_COLUMNS + ["Target_Close", "Target_Direction"]
    )
    features = supervised[FEATURE_COLUMNS].replace([np.inf, -np.inf], np.nan).dropna()
    indices = features.index
    return (
        features,
        supervised.loc[indices, "Target_Close"],
        supervised.loc[indices, "Target_Direction"],
    )


def chronological_split(
    features: pd.DataFrame,
    target_close: pd.Series,
    target_direction: pd.Series,
    train_fraction: float = 0.70,
    validation_fraction: float = 0.15,
) -> dict:
    """Return chronological train, validation and test partitions."""
    if not 0 < train_fraction < 1:
        raise ValueError("train_fraction must be between zero and one")
    if train_fraction + validation_fraction >= 1:
        raise ValueError("train_fraction plus validation_fraction must be below one")

    row_count = len(features)
    if row_count < 30:
        raise ValueError("At least 30 supervised rows are required")

    train_end = int(row_count * train_fraction)
    validation_end = int(row_count * (train_fraction + validation_fraction))
    indices = features.index
    return {
        "X_train": features.iloc[:train_end],
        "X_validation": features.iloc[train_end:validation_end],
        "X_test": features.iloc[validation_end:],
        "y_close_train": target_close.loc[indices[:train_end]],
        "y_close_validation": target_close.loc[indices[train_end:validation_end]],
        "y_close_test": target_close.loc[indices[validation_end:]],
        "y_direction_train": target_direction.loc[indices[:train_end]],
        "y_direction_validation": target_direction.loc[indices[train_end:validation_end]],
        "y_direction_test": target_direction.loc[indices[validation_end:]],
    }
