import numpy as np
import pandas as pd
import pytest

from modules.confidence_engine import ConformalIntervalEngine


class Model:
    def __init__(self, predictions):
        self.predictions = np.asarray(predictions, dtype=float)

    def predict(self, X):
        return self.predictions[: len(X)]


def test_90_and_95_intervals_and_test_coverage():
    Xv = pd.DataFrame({"x": range(10)})
    yv = pd.Series(np.arange(10, dtype=float))
    model = Model(np.arange(10, dtype=float) - 1)
    e90 = ConformalIntervalEngine(0.90).fit(model, Xv, yv)
    e95 = ConformalIntervalEngine(0.95).fit(model, Xv, yv)
    assert e90.radius == pytest.approx(1.0)
    assert e95.radius == pytest.approx(1.0)
    metrics = e90.evaluate_predictions(np.array([100.0, 100.0]), pd.Series([100.5, 102.0]))
    assert metrics["coverage"] == pytest.approx(0.5)
    assert metrics["average_interval_width"] == pytest.approx(2.0)


def test_insufficient_calibration_data_is_safe():
    engine = ConformalIntervalEngine(min_calibration_samples=5)
    result = engine.try_fit(Model([1, 2]), pd.DataFrame({"x": [1, 2]}), pd.Series([1, 2]))
    assert result["status"] == "unavailable"
    with pytest.raises(ValueError):
        engine.fit(Model([1, 2]), pd.DataFrame({"x": [1, 2]}), pd.Series([1, 2]))


def test_invalid_model_and_no_test_leakage():
    with pytest.raises(ValueError):
        ConformalIntervalEngine().fit(None, pd.DataFrame({"x": [1]}), pd.Series([1]))
    Xv = pd.DataFrame({"x": range(5)})
    engine = ConformalIntervalEngine(min_calibration_samples=5).fit(Model([0] * 5), Xv, pd.Series([1] * 5))
    radius = engine.radius
    engine.evaluate_predictions(np.array([0.0]), pd.Series([1.0]))
    assert engine.radius == radius
