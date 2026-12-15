"""Leakage-aware training and evaluation workflow for the dashboard."""

from __future__ import annotations

from time import perf_counter
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    f1_score,
    mean_absolute_error,
    mean_squared_error,
    precision_score,
    recall_score,
)

from modules.preprocessing import chronological_split, prepare_supervised_data


def _xgb_models() -> tuple[Any | None, Any | None]:
    """Build optional XGBoost estimators without making it a hard dependency."""
    try:
        from xgboost import XGBClassifier, XGBRegressor

        return (
            XGBRegressor(
                n_estimators=180,
                max_depth=4,
                learning_rate=0.05,
                subsample=0.85,
                colsample_bytree=0.85,
                objective="reg:squarederror",
                random_state=42,
                n_jobs=1,
            ),
            XGBClassifier(
                n_estimators=180,
                max_depth=4,
                learning_rate=0.05,
                subsample=0.85,
                colsample_bytree=0.85,
                objective="binary:logistic",
                eval_metric="logloss",
                random_state=42,
                n_jobs=1,
            ),
        )
    except Exception:
        return None, None


def _regression_estimators() -> dict[str, Any]:
    xgb_regressor, _ = _xgb_models()
    estimators: dict[str, Any] = {
        "Linear Regression": LinearRegression(),
        "Random Forest": RandomForestRegressor(
            n_estimators=180, min_samples_leaf=2, random_state=42, n_jobs=1
        ),
    }
    if xgb_regressor is not None:
        estimators["XGBoost"] = xgb_regressor
    return estimators


def _classification_estimators() -> dict[str, Any]:
    _, xgb_classifier = _xgb_models()
    estimators: dict[str, Any] = {
        "Random Forest": RandomForestClassifier(
            n_estimators=180,
            min_samples_leaf=2,
            class_weight="balanced",
            random_state=42,
            n_jobs=1,
        ),
    }
    if xgb_classifier is not None:
        estimators["XGBoost"] = xgb_classifier
    return estimators


def _regression_metrics(actual: pd.Series, predicted: np.ndarray) -> dict[str, float]:
    return {
        "MAE": float(mean_absolute_error(actual, predicted)),
        "RMSE": float(np.sqrt(mean_squared_error(actual, predicted))),
    }


def _classification_metrics(actual: pd.Series, predicted: np.ndarray) -> dict[str, float]:
    return {
        "Accuracy": float(accuracy_score(actual, predicted)),
        "Balanced Accuracy": float(balanced_accuracy_score(actual, predicted)),
        "Precision": float(precision_score(actual, predicted, zero_division=0)),
        "Recall": float(recall_score(actual, predicted, zero_division=0)),
        "F1": float(f1_score(actual, predicted, zero_division=0)),
    }


def train_workflow(frame: pd.DataFrame) -> dict[str, Any]:
    """Train all available models using chronological train/validation/test data.

    Model selection uses validation metrics only. Test metrics are generated
    afterward and are never used to choose a model.
    """
    features, target_close, target_direction = prepare_supervised_data(frame)
    split = chronological_split(features, target_close, target_direction)
    result: dict[str, Any] = {"split": split, "feature_columns": list(features.columns)}

    regression_models: dict[str, Any] = {}
    regression_rows: list[dict[str, Any]] = []
    for name, model in _regression_estimators().items():
        started = perf_counter()
        model.fit(split["X_train"], split["y_close_train"])
        elapsed = perf_counter() - started
        validation_prediction = model.predict(split["X_validation"])
        test_prediction = model.predict(split["X_test"])
        validation_metrics = _regression_metrics(split["y_close_validation"], validation_prediction)
        test_metrics = _regression_metrics(split["y_close_test"], test_prediction)
        regression_models[name] = model
        regression_rows.append({
            "Model": name,
            "Validation MAE": validation_metrics["MAE"],
            "Validation RMSE": validation_metrics["RMSE"],
            "Test MAE": test_metrics["MAE"],
            "Test RMSE": test_metrics["RMSE"],
            "Training time (s)": elapsed,
        })

    baseline_validation = split["X_validation"]["Close_Lag_1"].to_numpy()
    baseline_test = split["X_test"]["Close_Lag_1"].to_numpy()
    regression_rows.append({
        "Model": "Naive: Today Close",
        "Validation MAE": _regression_metrics(split["y_close_validation"], baseline_validation)["MAE"],
        "Validation RMSE": _regression_metrics(split["y_close_validation"], baseline_validation)["RMSE"],
        "Test MAE": _regression_metrics(split["y_close_test"], baseline_test)["MAE"],
        "Test RMSE": _regression_metrics(split["y_close_test"], baseline_test)["RMSE"],
        "Training time (s)": 0.0,
    })
    regression_leaderboard = pd.DataFrame(regression_rows).sort_values("Test MAE").reset_index(drop=True)
    best_regression = regression_leaderboard.sort_values("Validation MAE").iloc[0]["Model"]
    result.update({
        "regression_models": regression_models,
        "regression_leaderboard": regression_leaderboard,
        "best_regression": best_regression,
    })

    direction_models: dict[str, Any] = {}
    direction_rows: list[dict[str, Any]] = []
    for name, model in _classification_estimators().items():
        started = perf_counter()
        model.fit(split["X_train"], split["y_direction_train"])
        elapsed = perf_counter() - started
        validation_prediction = model.predict(split["X_validation"])
        test_prediction = model.predict(split["X_test"])
        validation_metrics = _classification_metrics(split["y_direction_validation"], validation_prediction)
        test_metrics = _classification_metrics(split["y_direction_test"], test_prediction)
        direction_models[name] = model
        direction_rows.append({
            "Model": name,
            "Validation Accuracy": validation_metrics["Accuracy"],
            "Validation Balanced Accuracy": validation_metrics["Balanced Accuracy"],
            "Test Accuracy": test_metrics["Accuracy"],
            "Test Balanced Accuracy": test_metrics["Balanced Accuracy"],
            "Test Precision": test_metrics["Precision"],
            "Test Recall": test_metrics["Recall"],
            "Test F1": test_metrics["F1"],
            "Training time (s)": elapsed,
        })

    validation_baseline = (split["X_validation"]["Daily_Return"] >= 0).astype("int8")
    test_baseline = (split["X_test"]["Daily_Return"] >= 0).astype("int8")
    validation_baseline_metrics = _classification_metrics(split["y_direction_validation"], validation_baseline)
    test_baseline_metrics = _classification_metrics(split["y_direction_test"], test_baseline)
    direction_rows.append({
        "Model": "Naive: Momentum",
        "Validation Accuracy": validation_baseline_metrics["Accuracy"],
        "Validation Balanced Accuracy": validation_baseline_metrics["Balanced Accuracy"],
        "Test Accuracy": test_baseline_metrics["Accuracy"],
        "Test Balanced Accuracy": test_baseline_metrics["Balanced Accuracy"],
        "Test Precision": test_baseline_metrics["Precision"],
        "Test Recall": test_baseline_metrics["Recall"],
        "Test F1": test_baseline_metrics["F1"],
        "Training time (s)": 0.0,
    })
    direction_leaderboard = pd.DataFrame(direction_rows).sort_values("Test Balanced Accuracy", ascending=False).reset_index(drop=True)
    best_direction = direction_leaderboard.sort_values("Validation Balanced Accuracy", ascending=False).iloc[0]["Model"]
    result.update({
        "direction_models": direction_models,
        "direction_leaderboard": direction_leaderboard,
        "best_direction": best_direction,
    })
    return result


def next_day_prediction(workflow: dict[str, Any], frame: pd.DataFrame) -> dict[str, Any]:
    """Predict the next trading day using the validation-selected models."""
    features, _, _ = prepare_supervised_data(frame)
    latest_features = features.iloc[[-1]]
    regression_name = workflow["best_regression"]
    direction_name = workflow["best_direction"]
    regression_model = workflow["regression_models"].get(regression_name)
    direction_model = workflow["direction_models"].get(direction_name)
    current_close = float(frame["Close"].iloc[-1])
    if regression_model is None:
        predicted_close = current_close
    else:
        predicted_close = float(regression_model.predict(latest_features)[0])
    if direction_model is None:
        direction_value = int(latest_features["Daily_Return"].iloc[0] >= 0)
        up_probability = float(direction_value)
    else:
        direction_value = int(direction_model.predict(latest_features)[0])
        probabilities = direction_model.predict_proba(latest_features)[0]
        classes = list(direction_model.classes_)
        up_probability = float(probabilities[classes.index(1)]) if 1 in classes else 0.0
    return {
        "current_close": current_close,
        "predicted_close": predicted_close,
        "expected_change_pct": (predicted_close / current_close - 1) * 100,
        "direction": "UP" if direction_value == 1 else "DOWN",
        "up_probability": up_probability,
        "regression_model": regression_name,
        "direction_model": direction_name,
    }
