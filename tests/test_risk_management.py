import pandas as pd

from modules.risk_management import assessment_from_signals, build_long_trade_plan, position_size
from modules.stock_report import build_stock_report


def test_long_trade_plan_is_internally_consistent():
    plan = build_long_trade_plan(100, 4, 94, 106, 0.02)
    assert plan is not None
    assert plan.stop_loss < plan.entry < plan.target_1 < plan.target_2
    assert plan.risk_per_share == plan.entry - plan.stop_loss
    assert plan.risk_reward_target_1 == plan.reward_per_share_target_1 / plan.risk_per_share


def test_position_size_respects_max_loss_and_charges():
    plan = build_long_trade_plan(100, 4, 94, 106)
    sizing = position_size(50_000, 1, plan)
    assert sizing["quantity"] > 0
    assert sizing["max_planned_loss"] <= 500
    assert sizing["charges"] > 0


def test_invalid_plan_and_assessment_are_safe():
    assert build_long_trade_plan(100, 0, 94, 106) is None
    result = assessment_from_signals(100, 95, 90, 55, 2, 1.2)
    assert result["label"] == "Favorable setup"


def test_historical_report_rejects_unavailable_date():
    frame = pd.DataFrame({"Open": [99, 100], "High": [101, 102], "Low": [98, 99], "Close": [100, 101], "Volume": [1000, 1100]}, index=pd.to_datetime(["2025-01-01", "2025-01-02"]))
    try:
        build_stock_report(frame, "TEST.NS", "2025-01-03")
    except ValueError as exc:
        assert "no actual market record" in str(exc)
    else:
        raise AssertionError("Unavailable historical date should be rejected")
