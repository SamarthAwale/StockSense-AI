from __future__ import annotations

from typing import Any

import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import balanced_accuracy_score, f1_score


def train_direction_models(
    X_train: pd.DataFrame,
    y_train: pd.Series,
) -> dict[str, Any]:
    """Train Random Forest and optional XGBoost direction classifiers."""
    models: dict[str, Any] = {}
    random_forest = RandomForestClassifier(
        n_estimators=150,
        min_samples_leaf=2,
        class_weight="balanced",
        random_state=42,
        n_jobs=-1,
    )
    random_forest.fit(X_train, y_train)
    models["Random Forest"] = random_forest

    try:
        from xgboost import XGBClassifier

        xgboost = XGBClassifier(
            n_estimators=150,
            max_depth=4,
            learning_rate=0.05,
            subsample=0.8,
            colsample_bytree=0.8,
            objective="binary:logistic",
            eval_metric="logloss",
            random_state=42,
            n_jobs=-1,
        )
        xgboost.fit(X_train, y_train)
        models["XGBoost"] = xgboost
    except Exception:
        models["XGBoost"] = None
    return models


def evaluate_direction_models(
    models: dict[str, Any],
    X_test: pd.DataFrame,
    y_test: pd.Series,
) -> pd.DataFrame:
    rows: list[dict[str, float | str]] = []
    baseline = (X_test["Daily_Return"] >= 0).astype("int8")
    rows.append(
        {
            "Model": "Naive: Momentum",
            "Balanced Accuracy": balanced_accuracy_score(y_test, baseline),
            "F1": f1_score(y_test, baseline, average="binary", zero_division=0),
        }
    )

    for name, model in models.items():
        if model is None:
            continue
        predictions = model.predict(X_test)
        rows.append(
            {
                "Model": name,
                "Balanced Accuracy": balanced_accuracy_score(y_test, predictions),
                "F1": f1_score(y_test, predictions, average="binary", zero_division=0),
            }
        )
    return pd.DataFrame(rows).sort_values("Balanced Accuracy", ascending=False)


def predict_direction(
    model: Any,
    feature_row: pd.DataFrame,
) -> tuple[str, float]:
    if model is None:
        raise ValueError("No trained direction model is available")

    prediction = int(model.predict(feature_row)[0])
    probabilities = model.predict_proba(feature_row)[0]
    classes = list(model.classes_)
    up_probability = (
        float(probabilities[classes.index(1)])
        if 1 in classes
        else 0.0
    )
    return ("UP" if prediction == 1 else "DOWN", up_probability)
