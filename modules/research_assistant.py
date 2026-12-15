"""Local rule-based research assistant backed by structured application data."""

from __future__ import annotations

from typing import Any

import pandas as pd


def _money(value: Any) -> str:
    return f"₹{float(value):,.2f}"


class ResearchAssistant:
    """Answer supported research intents without an external language model."""

    def __init__(self, context: dict[str, Any] | None = None):
        self.context = context or {}

    def _missing(self, topic: str) -> str:
        return f"I cannot answer that from the currently available stored data: {topic} is unavailable."

    def answer(self, question: str) -> str:
        if not isinstance(question, str) or not question.strip():
            return "Please ask a question about the selected stock, prediction, portfolio or backtest."
        q = question.casefold()
        c = self.context
        if any(term in q for term in ("portfolio", "holdings", "cash balance")):
            portfolio = c.get("portfolio")
            if not portfolio:
                return self._missing("portfolio state")
            return f"The virtual portfolio is valued at {_money(portfolio['total_value'])}, with cash of {_money(portfolio['cash_balance'])}. Unrealised P&L is {_money(portfolio['unrealized_pnl'])} and realised P&L is {_money(portfolio['realized_pnl'])}. This is paper-trading data, not a live brokerage account."
        if any(term in q for term in ("backtest", "strategy", "historical performance")):
            result = c.get("backtest")
            if not result:
                return self._missing("backtest results")
            if isinstance(result, pd.DataFrame):
                valid = result[result.get("status", pd.Series(index=result.index, dtype=object)).isna()] if "status" in result else result
                if valid.empty:
                    return self._missing("backtest results")
                row = valid.sort_values("total_return_pct", ascending=False).iloc[0]
                return f"Among the available historical simulations, {row['Strategy']} had the highest reported total return of {float(row['total_return_pct']):+.2f}%. These are historical backtest results and do not predict future returns."
            return self._missing("backtest results")
        if "regime" in q or "market condition" in q:
            regime = c.get("regime")
            if not regime:
                return self._missing("market regime")
            return f"The detected market regime is {regime.get('regime', 'unavailable')}. {regime.get('explanation', '')}"
        if any(term in q for term in ("reliable", "confidence", "interval")):
            interval = c.get("interval")
            if not interval:
                return self._missing("prediction interval")
            return f"The calibrated prediction interval is {_money(interval['lower'])} to {_money(interval['upper'])} at {float(interval['coverage']):.0%} coverage. It was calibrated on validation residuals; it is not a guaranteed range or a classification probability."
        if any(term in q for term in ("why", "increase", "decrease", "prediction", "forecast", "negative factors")):
            prediction = c.get("prediction")
            explanation = c.get("explanation")
            if not prediction:
                return self._missing("current prediction")
            direction = prediction.get("direction", "unavailable")
            answer = f"The current model estimate is {_money(prediction['predicted_close'])}, direction {direction}, based on data through {prediction.get('as_of', 'an unavailable date')}. This is a future estimate, not a historical fact."
            if explanation and not explanation.get("positive", pd.DataFrame()).empty:
                positives = ", ".join(explanation["positive"]["feature"].head(3).tolist())
                answer += f" The strongest available positive contributors are {positives}."
            if explanation and not explanation.get("negative", pd.DataFrame()).empty:
                negatives = ", ".join(explanation["negative"]["feature"].head(3).tolist())
                answer += f" Negative contributors include {negatives}."
            return answer
        return "I can answer questions about the current prediction, feature contributions, interval reliability, market regime, portfolio value and backtests."

    def answer_question(self, question: str) -> str:
        return self.answer(question)


def answer_question(question: str, context: dict[str, Any] | None = None) -> str:
    return ResearchAssistant(context).answer(question)
