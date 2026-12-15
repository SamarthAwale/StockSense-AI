"""Historical, reproducible beginner-friendly stock analysis reports."""

from __future__ import annotations

from datetime import date, datetime, timezone

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error

from modules.indicators import add_indicators
from modules.preprocessing import FEATURE_COLUMNS, prepare_supervised_data
from modules.risk_management import assessment_from_signals, build_long_trade_plan, position_size


def build_stock_report(
    frame: pd.DataFrame,
    symbol: str,
    analysis_date: date | str,
    horizon: str = "Swing (1–4 weeks)",
    capital: float = 50_000.0,
    risk_percent: float = 1.0,
) -> dict:
    """Create a report using only rows available on the selected analysis date."""
    if frame is None or frame.empty:
        raise ValueError("A real historical dataset is required")
    selected = pd.Timestamp(analysis_date).normalize()
    data = frame.copy().sort_index()
    data.index = pd.to_datetime(data.index).normalize()
    available = data.loc[data.index <= selected]
    if available.empty or selected not in set(available.index):
        raise ValueError("The selected date has no actual market record in this dataset")
    indicators = add_indicators(available)
    row = indicators.loc[selected].iloc[-1] if isinstance(indicators.loc[selected], pd.DataFrame) else indicators.loc[selected]
    previous_rows = indicators.loc[:selected]
    previous = previous_rows.iloc[-2] if len(previous_rows) > 1 else row
    current = float(row["Close"])
    daily_change = (current / float(previous["Close"]) - 1) * 100 if float(previous["Close"]) else 0.0
    support = float(previous_rows["Low"].tail(20).min()) if len(previous_rows) >= 5 else None
    resistance = float(previous_rows["High"].tail(20).max()) if len(previous_rows) >= 5 else None
    volume_ratio = float(row["Volume"] / row["Volume_SMA_20"]) if pd.notna(row.get("Volume_SMA_20")) and row["Volume_SMA_20"] else None

    features, targets, _ = prepare_supervised_data(available)
    usable = features.index < selected
    model = None
    predicted = None
    validation_error = None
    current_feature_row = indicators.loc[[selected], FEATURE_COLUMNS].replace([np.inf, -np.inf], np.nan).dropna()
    if not current_feature_row.empty and usable.sum() >= 60:
        train_x, train_y = features.loc[usable], targets.loc[usable]
        model = RandomForestRegressor(n_estimators=100, max_depth=8, min_samples_leaf=5, random_state=42, n_jobs=1)
        model.fit(train_x, train_y)
        predicted = float(model.predict(current_feature_row)[0])
        validation_count = min(20, max(0, len(train_x) // 5))
        if validation_count >= 5:
            validation_model = RandomForestRegressor(n_estimators=50, max_depth=8, min_samples_leaf=5, random_state=42, n_jobs=1)
            validation_model.fit(train_x.iloc[:-validation_count], train_y.iloc[:-validation_count])
            validation_error = float(mean_absolute_error(train_y.iloc[-validation_count:], validation_model.predict(train_x.iloc[-validation_count:])))
    expected_change = (predicted / current - 1) * 100 if predicted is not None and current else None
    assessment = assessment_from_signals(current, row.get("SMA_20"), row.get("SMA_50"), row.get("RSI_14"), expected_change, volume_ratio)
    plan = build_long_trade_plan(current, row.get("ATR_14"), support, resistance, row.get("Rolling_Volatility_20"))
    sizing = position_size(capital, risk_percent, plan)
    return {
        "symbol": symbol,
        "analysis_date": selected.date().isoformat(),
        "horizon": horizon,
        "current_price": current,
        "daily_change_pct": daily_change,
        "predicted_price": predicted,
        "expected_change_pct": expected_change,
        "validation_mae": validation_error,
        "model_status": "Available" if model is not None else "Insufficient history for model estimate",
        "assessment": assessment,
        "plan": plan.as_dict() if plan else None,
        "position": sizing,
        "indicators": {key: (None if pd.isna(row.get(key)) else float(row.get(key))) for key in ["SMA_20", "SMA_50", "SMA_200", "RSI_14", "MACD", "MACD_signal", "ATR_14", "Rolling_Volatility_20", "Volume_SMA_20"]},
        "support": support,
        "resistance": resistance,
        "volume_ratio": volume_ratio,
        "feature_row": current_feature_row,
        "model": model,
        "history": indicators,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "data_quality": "Actual historical OHLCV through selected date; report is not real-time.",
    }
