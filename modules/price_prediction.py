from __future__ import annotations

from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error

from config import MODEL_DIR


def train_regression_models(
    X_train: pd.DataFrame,
    y_train: pd.Series,
    X_validation: pd.DataFrame | None = None,
    y_validation: pd.Series | None = None,
) -> dict[str, Any]:
    """Train Random Forest and, when available, XGBoost regressors."""
    results: dict[str, Any] = {}

    random_forest = RandomForestRegressor(
        n_estimators=150,
        min_samples_leaf=2,
        random_state=42,
        n_jobs=-1,
    )
    random_forest.fit(X_train, y_train)
    results["Random Forest"] = random_forest

    try:
        from xgboost import XGBRegressor

        xgboost = XGBRegressor(
            n_estimators=150,
            max_depth=4,
            learning_rate=0.05,
            subsample=0.8,
            colsample_bytree=0.8,
            objective="reg:squarederror",
            random_state=42,
            n_jobs=-1,
        )
        xgboost.fit(X_train, y_train)
        results["XGBoost"] = xgboost
    except Exception:
        results["XGBoost"] = None

    return results


def evaluate_regression_models(
    models: dict[str, Any],
    X_test: pd.DataFrame,
    y_test: pd.Series,
) -> pd.DataFrame:
    """Calculate test metrics for available models and a naive close baseline."""
    rows: list[dict[str, float | str]] = []

    baseline_predictions = X_test["Close_Lag_1"].to_numpy()
    rows.append(
        {
            "Model": "Naive: Today Close",
            "MAE": mean_absolute_error(y_test, baseline_predictions),
            "RMSE": float(np.sqrt(mean_squared_error(y_test, baseline_predictions))),
        }
    )

    for name, model in models.items():
        if model is None:
            continue
        predictions = model.predict(X_test)
        rows.append(
            {
                "Model": name,
                "MAE": mean_absolute_error(y_test, predictions),
                "RMSE": float(np.sqrt(mean_squared_error(y_test, predictions))),
            }
        )

    return pd.DataFrame(rows).sort_values("MAE")


def predict_next_close(
    model: Any,
    feature_row: pd.DataFrame,
) -> float:
    if model is None:
        raise ValueError("No trained regression model is available")
    return float(model.predict(feature_row)[0])


def save_model(model: Any, symbol: str, model_name: str) -> Path:
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    safe_name = "".join(
        character if character.isalnum() or character in "-_" else "_"
        for character in f"{symbol}_{model_name}"
    )
    path = MODEL_DIR / f"{safe_name}_regression.joblib"
    joblib.dump(model, path)
    return path
