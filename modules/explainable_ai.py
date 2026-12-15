"""SHAP explanations with a transparent native-importance fallback."""

from __future__ import annotations

from typing import Any, Iterable

import numpy as np
import pandas as pd


def _validate_features(model: Any, feature_row: pd.DataFrame, feature_names: Iterable[str] | None = None) -> list[str]:
    if not isinstance(feature_row, pd.DataFrame) or feature_row.empty:
        raise ValueError("feature_row must be a non-empty pandas DataFrame")
    names = list(feature_names or feature_row.columns)
    missing = [name for name in names if name not in feature_row.columns]
    if missing:
        raise ValueError(f"Missing required features: {', '.join(missing)}")
    model_names = getattr(model, "feature_names_in_", None)
    if model_names is not None:
        model_names = list(model_names)
        missing_from_row = [name for name in model_names if name not in feature_row.columns]
        if missing_from_row:
            raise ValueError(f"Feature schema mismatch; missing: {', '.join(missing_from_row)}")
        names = model_names
    if not np.isfinite(feature_row[names].to_numpy(dtype=float)).all():
        raise ValueError("Explanation features must be finite")
    return names


def _tree_values(model: Any, feature_row: pd.DataFrame) -> tuple[np.ndarray, float]:
    import shap

    explanation = shap.TreeExplainer(model)(feature_row)
    values = np.asarray(explanation.values)
    if values.ndim == 3:
        values = values[:, :, 1 if values.shape[2] > 1 else 0]
    values = values.reshape(len(feature_row), -1)[0]
    expected = np.asarray(explanation.base_values).reshape(-1)[0]
    return values.astype(float), float(expected)


def _feature_table(names: list[str], values: np.ndarray, limit: int | None = None) -> pd.DataFrame:
    frame = pd.DataFrame({"feature": names, "contribution": values, "absolute_contribution": np.abs(values)})
    frame = frame.sort_values("contribution", ascending=False)
    return frame.head(limit).reset_index(drop=True) if limit else frame.reset_index(drop=True)


def explain_prediction(model: Any, feature_row: pd.DataFrame, feature_names: Iterable[str] | None = None, top_n: int = 5) -> dict[str, Any]:
    """Explain one actual input row; never fabricate signed fallback values."""
    if model is None or not hasattr(model, "predict"):
        raise ValueError("A fitted prediction model is required")
    names = _validate_features(model, feature_row, feature_names)
    row = feature_row[names]
    prediction = float(np.asarray(model.predict(row)).reshape(-1)[0])
    try:
        values, expected = _tree_values(model, row)
        table = _feature_table(names, values)
        return {
            "status": "success", "method": "SHAP TreeExplainer", "prediction": prediction,
            "base_value": expected, "feature_values": row.iloc[0].to_dict(), "contributions": table,
            "positive": table[table["contribution"] > 0].head(top_n).reset_index(drop=True),
            "negative": table[table["contribution"] < 0].sort_values("contribution").head(top_n).reset_index(drop=True),
            "warning": None,
        }
    except Exception as exc:
        importance = getattr(model, "feature_importances_", None)
        if importance is None:
            raise RuntimeError(f"SHAP explanation unavailable and model has no native feature importance: {exc}") from exc
        table = _feature_table(names, np.asarray(importance, dtype=float))
        empty = pd.DataFrame(columns=table.columns)
        return {
            "status": "fallback", "method": "Native model feature importance (global; no signed local contributions)",
            "prediction": prediction, "base_value": None, "feature_values": row.iloc[0].to_dict(),
            "contributions": table, "positive": empty, "negative": empty, "warning": str(exc),
        }


def explain_global(model: Any, features: pd.DataFrame, feature_names: Iterable[str] | None = None, max_rows: int = 200) -> dict[str, Any]:
    """Calculate global mean absolute importance on actual feature rows."""
    if not isinstance(features, pd.DataFrame) or features.empty:
        raise ValueError("features must be a non-empty pandas DataFrame")
    names = _validate_features(model, features.iloc[[0]], feature_names)
    sample = features[names].tail(max_rows)
    try:
        import shap
        values = np.asarray(shap.TreeExplainer(model)(sample).values)
        if values.ndim == 3:
            values = values[:, :, 1 if values.shape[2] > 1 else 0]
        return {"status": "success", "method": "SHAP TreeExplainer", "importance": _feature_table(names, np.abs(values).mean(axis=0)), "warning": None}
    except Exception as exc:
        native = getattr(model, "feature_importances_", None)
        if native is None:
            raise RuntimeError(f"SHAP global explanation unavailable and no native importance exists: {exc}") from exc
        return {"status": "fallback", "method": "Native model feature importance", "importance": _feature_table(names, np.asarray(native, dtype=float)), "warning": str(exc)}
