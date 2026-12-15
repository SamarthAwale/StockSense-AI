"""Local-only paper trading with SQLite-backed portfolio state."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import pandas as pd

from config import SUPPORTED_STOCKS
from database.db_manager import DatabaseManager


class VirtualTradingEngine:
    """Execute validated BUY/SELL orders against historical or user-supplied prices."""

    def __init__(self, database: DatabaseManager | None = None, portfolio_id: str = "default",
                 initial_cash: float = 100_000.0, brokerage_rate: float = 0.001,
                 transaction_charge_rate: float = 0.0002, slippage_rate: float = 0.0005,
                 max_position_size: float | None = None, max_exposure: float = 1.0):
        if brokerage_rate < 0 or transaction_charge_rate < 0 or slippage_rate < 0:
            raise ValueError("Trading costs cannot be negative")
        if not 0 < max_exposure <= 1:
            raise ValueError("max_exposure must be between zero and one")
        self.db = database or DatabaseManager()
        self.portfolio_id = portfolio_id
        self.initial_cash = float(initial_cash)
        self.brokerage_rate = float(brokerage_rate)
        self.transaction_charge_rate = float(transaction_charge_rate)
        self.slippage_rate = float(slippage_rate)
        self.max_position_size = max_position_size
        self.max_exposure = float(max_exposure)
        self.db.ensure_portfolio(portfolio_id, initial_cash)

    @staticmethod
    def _validate_order(symbol: str, quantity: float, market_price: float) -> str:
        symbol = str(symbol).strip().upper()
        if not symbol:
            raise ValueError("A stock symbol is required")
        if quantity <= 0:
            raise ValueError("Quantity must be positive")
        if market_price <= 0:
            raise ValueError("Market price must be positive")
        return symbol

    def _current(self) -> dict[str, Any]:
        portfolio = self.db.portfolio(self.portfolio_id)
        if portfolio is None:
            raise RuntimeError("Portfolio is not available")
        return portfolio

    def _costs(self, gross: float) -> tuple[float, float]:
        return gross * self.brokerage_rate, gross * self.transaction_charge_rate

    def buy(self, symbol: str, quantity: float, market_price: float, timestamp: str | None = None) -> dict[str, Any]:
        symbol = self._validate_order(symbol, quantity, market_price)
        portfolio = self._current()
        holdings = self.db.portfolio_holdings(self.portfolio_id)
        existing = holdings.loc[holdings["symbol"] == symbol]
        existing_quantity = float(existing.iloc[0]["quantity"]) if not existing.empty else 0.0
        execution_price = float(market_price) * (1 + self.slippage_rate)
        gross = execution_price * quantity
        brokerage, charges = self._costs(gross)
        total_cost = gross + brokerage + charges
        if total_cost > float(portfolio["cash_balance"]) + 1e-9:
            raise ValueError("Insufficient virtual cash for this order")
        current_value = sum(float(row.quantity) * float(row.average_price) for row in holdings.itertuples())
        if self.max_position_size is not None and total_cost > float(self.max_position_size):
            raise ValueError("Order exceeds the configured maximum position size")
        if total_cost + current_value > float(portfolio["initial_cash"]) * self.max_exposure + 1e-9:
            raise ValueError("Order exceeds the configured maximum portfolio exposure")
        old_average = float(existing.iloc[0]["average_price"]) if not existing.empty else 0.0
        new_quantity = existing_quantity + quantity
        new_average = ((existing_quantity * old_average) + gross) / new_quantity
        cash = float(portfolio["cash_balance"]) - total_cost
        trade_id = self.db.record_portfolio_trade(
            portfolio_id=self.portfolio_id, symbol=symbol, side="BUY", quantity=float(quantity),
            market_price=float(market_price), execution_price=execution_price, gross_value=gross,
            brokerage=brokerage, transaction_charges=charges, slippage_cost=(execution_price - market_price) * quantity,
            realized_pnl=0.0, cash_balance=cash, holding_quantity=new_quantity,
            average_price=new_average, holding_realized_pnl=float(existing.iloc[0]["realized_pnl"]) if not existing.empty else 0.0,
            executed_at=timestamp,
        )
        self.record_performance({symbol: float(market_price)})
        return {"trade_id": trade_id, "side": "BUY", "symbol": symbol, "quantity": float(quantity), "execution_price": execution_price, "total_cost": total_cost, "cash_balance": cash}

    def sell(self, symbol: str, quantity: float, market_price: float, timestamp: str | None = None) -> dict[str, Any]:
        symbol = self._validate_order(symbol, quantity, market_price)
        portfolio = self._current()
        holdings = self.db.portfolio_holdings(self.portfolio_id)
        existing = holdings.loc[holdings["symbol"] == symbol]
        if existing.empty or float(existing.iloc[0]["quantity"]) + 1e-9 < quantity:
            raise ValueError("Insufficient holdings for this order")
        old_quantity = float(existing.iloc[0]["quantity"])
        old_average = float(existing.iloc[0]["average_price"])
        execution_price = float(market_price) * (1 - self.slippage_rate)
        gross = execution_price * quantity
        brokerage, charges = self._costs(gross)
        proceeds = gross - brokerage - charges
        realized = (execution_price - old_average) * quantity - brokerage - charges
        new_quantity = old_quantity - quantity
        new_average = old_average if new_quantity > 1e-9 else 0.0
        realized_total = float(existing.iloc[0]["realized_pnl"]) + realized
        cash = float(portfolio["cash_balance"]) + proceeds
        trade_id = self.db.record_portfolio_trade(
            portfolio_id=self.portfolio_id, symbol=symbol, side="SELL", quantity=float(quantity),
            market_price=float(market_price), execution_price=execution_price, gross_value=gross,
            brokerage=brokerage, transaction_charges=charges, slippage_cost=(market_price - execution_price) * quantity,
            realized_pnl=realized, cash_balance=cash, holding_quantity=max(0.0, new_quantity),
            average_price=new_average, holding_realized_pnl=realized_total, executed_at=timestamp,
        )
        self.record_performance({symbol: float(market_price)})
        return {"trade_id": trade_id, "side": "SELL", "symbol": symbol, "quantity": float(quantity), "execution_price": execution_price, "proceeds": proceeds, "realized_pnl": realized, "cash_balance": cash}

    def snapshot(self, current_prices: dict[str, float] | None = None) -> dict[str, Any]:
        current_prices = {key.upper(): float(value) for key, value in (current_prices or {}).items()}
        portfolio = self._current()
        holdings = self.db.portfolio_holdings(self.portfolio_id).copy()
        if holdings.empty:
            rows = []
        else:
            rows = []
            for row in holdings.itertuples():
                price = current_prices.get(row.symbol, float(row.average_price))
                value = float(row.quantity) * price
                rows.append({"symbol": row.symbol, "quantity": float(row.quantity), "average_price": float(row.average_price), "current_price": price, "market_value": value, "unrealized_pnl": (price - float(row.average_price)) * float(row.quantity), "realized_pnl": float(row.realized_pnl)})
        holdings_table = pd.DataFrame(rows, columns=["symbol", "quantity", "average_price", "current_price", "market_value", "unrealized_pnl", "realized_pnl"])
        holdings_value = float(holdings_table["market_value"].sum()) if not holdings_table.empty else 0.0
        realized = float(holdings_table["realized_pnl"].sum()) if not holdings_table.empty else 0.0
        unrealized = float(holdings_table["unrealized_pnl"].sum()) if not holdings_table.empty else 0.0
        total = float(portfolio["cash_balance"]) + holdings_value
        return {"portfolio_id": self.portfolio_id, "cash_balance": float(portfolio["cash_balance"]), "invested_amount": holdings_value, "holdings_value": holdings_value, "total_value": total, "realized_pnl": realized, "unrealized_pnl": unrealized, "total_return_pct": (total / float(portfolio["initial_cash"]) - 1) * 100, "holdings": holdings_table}

    def record_performance(self, current_prices: dict[str, float] | None = None) -> dict[str, Any]:
        snapshot = self.snapshot(current_prices)
        self.db.save_portfolio_performance(portfolio_id=self.portfolio_id, cash_balance=snapshot["cash_balance"], holdings_value=snapshot["holdings_value"], total_value=snapshot["total_value"], realized_pnl=snapshot["realized_pnl"], unrealized_pnl=snapshot["unrealized_pnl"])
        return snapshot

    def transaction_history(self) -> pd.DataFrame:
        return self.db.portfolio_transactions(self.portfolio_id)

    def performance_history(self) -> pd.DataFrame:
        return self.db.portfolio_performance(self.portfolio_id)
