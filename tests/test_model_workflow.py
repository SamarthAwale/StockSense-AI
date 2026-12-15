import numpy as np
import pandas as pd
import pytest

pytest.importorskip("sklearn")

from modules.model_workflow import next_day_prediction, train_workflow


def _market_frame(rows: int = 220) -> pd.DataFrame:
    dates = pd.date_range("2024-01-01", periods=rows, freq="B")
    rng = np.random.default_rng(11)
    close = 100 * np.exp(np.cumsum(rng.normal(0.0003, 0.01, rows)))
    return pd.DataFrame(
        {
            "Open": close * 0.999,
            "High": close * 1.01,
            "Low": close * 0.99,
            "Close": close,
            "Volume": rng.integers(100_000, 500_000, rows),
        },
        index=dates,
    )


def test_workflow_uses_chronological_holdout_and_returns_leaderboards():
    frame = _market_frame()
    workflow = train_workflow(frame)
    split = workflow["split"]

    assert split["X_train"].index[-1] < split["X_validation"].index[0]
    assert split["X_validation"].index[-1] < split["X_test"].index[0]
    assert {"Model", "Test MAE", "Test RMSE"}.issubset(workflow["regression_leaderboard"])
    assert {"Model", "Test Balanced Accuracy", "Test F1"}.issubset(workflow["direction_leaderboard"])


def test_next_day_prediction_contains_current_price_and_direction():
    frame = _market_frame()
    workflow = train_workflow(frame)
    prediction = next_day_prediction(workflow, frame)

    assert prediction["current_close"] == pytest.approx(frame["Close"].iloc[-1])
    assert prediction["direction"] in {"UP", "DOWN"}
    assert 0 <= prediction["up_probability"] <= 1
