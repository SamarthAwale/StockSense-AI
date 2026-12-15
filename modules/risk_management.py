"""Shared, validated educational trade-plan and position-sizing calculations."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from math import floor


@dataclass(frozen=True)
class TradePlan:
    direction: str
    entry_low: float
    entry_high: float
    entry: float
    stop_loss: float
    target_1: float
    target_2: float
    risk_per_share: float
    reward_per_share_target_1: float
    reward_per_share_target_2: float
    risk_reward_target_1: float
    risk_reward_target_2: float
    setup_risk: str

    def as_dict(self) -> dict:
        return asdict(self)


def build_long_trade_plan(
    current_price: float,
    atr: float | None,
    support: float | None,
    resistance: float | None,
    volatility: float | None = None,
) -> TradePlan | None:
    """Build a long-only educational scenario from current, ATR and structure."""
    if current_price <= 0 or atr is None or atr <= 0:
        return None
    entry = float(current_price)
    support_level = float(support) if support and support > 0 else entry - 1.5 * float(atr)
    resistance_level = float(resistance) if resistance and resistance > entry else entry + 2.0 * float(atr)
    stop = min(entry - 1.25 * float(atr), support_level - 0.10 * float(atr))
    if stop <= 0 or stop >= entry:
        return None
    risk = entry - stop
    target_1 = max(entry + 1.5 * risk, resistance_level)
    target_2 = max(entry + 2.5 * risk, target_1 + 0.5 * risk)
    reward_1, reward_2 = target_1 - entry, target_2 - entry
    risk_pct = (float(volatility) * 100) if volatility and volatility > 0 else (risk / entry * 100)
    setup_risk = "High" if risk_pct > 4 else "Moderate" if risk_pct > 2 else "Lower"
    return TradePlan("LONG", max(support_level, entry - 0.5 * atr), entry, entry, stop, target_1, target_2, risk, reward_1, reward_2, reward_1 / risk, reward_2 / risk, setup_risk)


def position_size(
    capital: float,
    risk_percent: float,
    plan: TradePlan | None,
    brokerage_rate: float = 0.001,
    transaction_charge_rate: float = 0.0002,
    lot_size: int = 1,
) -> dict:
    if capital <= 0 or not 0 < risk_percent <= 100 or plan is None or plan.risk_per_share <= 0:
        return {"quantity": 0, "max_planned_loss": 0.0, "investment": 0.0, "charges": 0.0, "profit_target_1": 0.0, "profit_target_2": 0.0}
    max_loss = capital * risk_percent / 100
    quantity = floor(max_loss / plan.risk_per_share / max(1, lot_size)) * max(1, lot_size)
    investment = quantity * plan.entry
    charges = investment * (brokerage_rate + transaction_charge_rate)
    return {
        "quantity": int(quantity),
        "max_planned_loss": float(quantity * plan.risk_per_share),
        "investment": float(investment + charges),
        "charges": float(charges),
        "profit_target_1": float(quantity * plan.reward_per_share_target_1 - charges),
        "profit_target_2": float(quantity * plan.reward_per_share_target_2 - charges),
    }


def assessment_from_signals(
    current_price: float,
    sma_20: float | None,
    sma_50: float | None,
    rsi: float | None,
    expected_change_pct: float | None,
    volume_ratio: float | None,
) -> dict[str, str]:
    score = 0
    reasons: list[str] = []
    if sma_20 and current_price > sma_20:
        score += 1; reasons.append("price is above its 20-day average")
    elif sma_20:
        score -= 1; reasons.append("price is below its 20-day average")
    if sma_50 and current_price > sma_50:
        score += 1
    elif sma_50:
        score -= 1
    if rsi is not None:
        if rsi > 70:
            score -= 1; reasons.append("momentum is becoming overextended")
        elif rsi < 30:
            reasons.append("selling pressure may be creating a rebound setup")
        else:
            score += 1 if rsi >= 50 else -1
    if expected_change_pct is not None:
        score += 1 if expected_change_pct > 0 else -1 if expected_change_pct < 0 else 0
    if volume_ratio is not None and volume_ratio >= 1.0:
        reasons.append("volume is confirming recent activity")
    label = "Favorable setup" if score >= 2 else "Unfavorable setup — caution advised" if score <= -2 else "Neutral setup — wait for confirmation"
    explanation = "The setup is based on " + ", ".join(reasons[:3]) + "." if reasons else "There is not enough aligned technical evidence for a strong conclusion."
    return {"label": label, "confidence": "High" if abs(score) >= 3 and len(reasons) >= 3 else "Medium" if reasons else "Low", "explanation": explanation}
