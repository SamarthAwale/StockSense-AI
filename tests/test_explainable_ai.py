import numpy as np
import pandas as pd
import pytest
from sklearn.ensemble import RandomForestRegressor

from modules.explainable_ai import explain_global, explain_prediction


def _model():
    X = pd.DataFrame({"SMA_20": np.arange(30), "RSI_14": np.linspace(30, 70, 30), "Volume_Change": np.ones(30)})
    y = X["SMA_20"] * 2 + X["RSI_14"]
    return RandomForestRegressor(n_estimators=10, random_state=42).fit(X, y), X


def test_shap_output_has_real_feature_names():
    model, X = _model()
    result = explain_prediction(model, X.iloc[[-1]])
    assert result["method"]
    assert set(result["contributions"]["feature"]) == set(X.columns)
    assert result["prediction"] == pytest.approx(model.predict(X.iloc[[-1]])[0])


def test_global_explanation_uses_feature_names():
    model, X = _model()
    result = explain_global(model, X)
    assert set(result["importance"]["feature"]) == set(X.columns)


def test_missing_features_are_rejected():
    model, X = _model()
    with pytest.raises(ValueError, match="missing|Missing"):
        explain_prediction(model, X[["SMA_20", "RSI_14"]].iloc[[-1]])


def test_native_importance_fallback_is_labelled(monkeypatch):
    model, X = _model()
    # The project intentionally permits SHAP to be absent from the runtime.
    # A fake importable module verifies the execution fallback independently
    # of whether optional SHAP is installed in the test environment.
    import sys
    import types
    fake_shap = types.SimpleNamespace(TreeExplainer=lambda _: (_ for _ in ()).throw(RuntimeError("SHAP unavailable")))
    monkeypatch.setitem(sys.modules, "shap", fake_shap)
    result = explain_prediction(model, X.iloc[[-1]])
    assert result["status"] == "fallback"
    assert "native" in result["method"].lower()
    assert result["positive"].empty
