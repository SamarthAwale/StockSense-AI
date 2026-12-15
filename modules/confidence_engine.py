"""Validation-calibrated, conformal-style prediction intervals."""

from __future__ import annotations

from typing import Any, Callable

import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, mean_squared_error


class ConformalIntervalEngine:
    """Absolute-residual interval calibrated on validation data only."""

    def __init__(self, coverage: float = 0.90, min_calibration_samples: int = 5):
        if not 0 < coverage < 1:
            raise ValueError("coverage must be between zero and one")
        if min_calibration_samples < 1:
            raise ValueError("min_calibration_samples must be positive")
        self.coverage = float(coverage)
        self.min_calibration_samples = int(min_calibration_samples)
        self.radius: float | None = None
        self.calibration_observations = 0
        self.calibration_residuals: np.ndarray | None = None

    @property
    def is_fitted(self) -> bool:
        return self.radius is not None

    def fit(self, model: Any, X_validation: pd.DataFrame, y_validation: pd.Series) -> "ConformalIntervalEngine":
        if model is None or not hasattr(model, "predict"):
            raise ValueError("A fitted model with predict() is required")
        if X_validation is None or y_validation is None or len(X_validation) != len(y_validation):
            raise ValueError("Validation features and targets must have equal lengths")
        if len(y_validation) < self.min_calibration_samples:
            raise ValueError(f"At least {self.min_calibration_samples} validation observations are required")
        predictions = np.asarray(model.predict(X_validation), dtype=float).reshape(-1)
        actual = np.asarray(y_validation, dtype=float).reshape(-1)
        residuals = np.abs(actual - predictions)
        if not np.isfinite(residuals).all():
            raise ValueError("Validation predictions contain non-finite values")
        quantile = min(1.0, np.ceil((len(residuals) + 1) * self.coverage) / len(residuals))
        self.radius = float(np.quantile(residuals, quantile, method="higher"))
        self.calibration_residuals = residuals.copy()
        self.calibration_observations = len(residuals)
        return self

    def try_fit(self, model: Any, X_validation: pd.DataFrame, y_validation: pd.Series) -> dict[str, Any]:
        """Fit without raising, suitable for dashboard presentation."""
        try:
            self.fit(model, X_validation, y_validation)
            return {"status": "success", "coverage": self.coverage, "radius": self.radius, "calibration_observations": self.calibration_observations}
        except (ValueError, TypeError, AttributeError) as exc:
            return {"status": "unavailable", "coverage": self.coverage, "error": str(exc), "calibration_observations": 0}

    def predict_interval(self, predicted_price: float) -> tuple[float, float]:
        if self.radius is None:
            raise RuntimeError("ConformalIntervalEngine has not been fitted")
        predicted_price = float(predicted_price)
        if not np.isfinite(predicted_price):
            raise ValueError("predicted_price must be finite")
        return predicted_price - self.radius, predicted_price + self.radius

    def evaluate(self, model: Any, X_test: pd.DataFrame, y_test: pd.Series) -> dict[str, float]:
        if self.radius is None:
            raise RuntimeError("ConformalIntervalEngine has not been fitted")
        predictions = np.asarray(model.predict(X_test), dtype=float).reshape(-1)
        return self.evaluate_predictions(predictions, y_test)

    def evaluate_predictions(self, predictions: np.ndarray, y_test: pd.Series) -> dict[str, float]:
        """Evaluate without mutating the validation-calibrated radius."""
        if self.radius is None:
            raise RuntimeError("ConformalIntervalEngine has not been fitted")
        predicted = np.asarray(predictions, dtype=float).reshape(-1)
        actual = np.asarray(y_test, dtype=float).reshape(-1)
        if len(predicted) != len(actual) or len(actual) == 0:
            raise ValueError("Test predictions and targets must have equal non-zero lengths")
        lower, upper = predicted - self.radius, predicted + self.radius
        return {
            "coverage": float(((actual >= lower) & (actual <= upper)).mean()),
            "radius": float(self.radius),
            "average_interval_width": float(np.mean(upper - lower)),
            "median_absolute_error": float(np.median(np.abs(actual - predicted))),
            "mean_absolute_error": float(mean_absolute_error(actual, predicted)),
            "observations": int(len(actual)),
            "calibration_observations": int(self.calibration_observations),
        }


def compare_regression_intervals(workflow: dict[str, Any], coverage: float = 0.90) -> pd.DataFrame:
    """Compare models on chronological test data with validation-only intervals."""
    split = workflow.get("split", {})
    Xv, yv, Xt, yt = (split.get(key) for key in ("X_validation", "y_close_validation", "X_test", "y_close_test"))
    if any(value is None for value in (Xv, yv, Xt, yt)):
        return pd.DataFrame()
    candidates: dict[str, Callable[[], np.ndarray]] = {}
    validation_predictions: dict[str, np.ndarray] = {}
    for name, model in workflow.get("regression_models", {}).items():
        if model is not None:
            candidates[name] = lambda model=model: np.asarray(model.predict(Xt), dtype=float)
            validation_predictions[name] = np.asarray(model.predict(Xv), dtype=float)
    candidates["Naive: Today Close"] = lambda: Xt["Close_Lag_1"].to_numpy(dtype=float)
    validation_predictions["Naive: Today Close"] = Xv["Close_Lag_1"].to_numpy(dtype=float)
    rows = []
    for name, predict_test in candidates.items():
        test_predictions = predict_test()
        engine = ConformalIntervalEngine(coverage=coverage)
        adapter = type("ValidationPredictionAdapter", (), {"predict": lambda self, _: validation_predictions[name]})()
        fit_result = engine.try_fit(adapter, Xv, yv)
        if fit_result["status"] == "success":
            interval = engine.evaluate_predictions(test_predictions, yt)
            interval_coverage, interval_width = interval["coverage"], interval["average_interval_width"]
        else:
            interval_coverage, interval_width = np.nan, np.nan
        rows.append({
            "Model": name,
            "MAE": float(mean_absolute_error(yt, test_predictions)),
            "RMSE": float(np.sqrt(mean_squared_error(yt, test_predictions))),
            "Interval coverage": interval_coverage,
            "Interval width": interval_width,
            "Calibration": fit_result.get("status"),
        })
    return pd.DataFrame(rows).sort_values("MAE").reset_index(drop=True)
