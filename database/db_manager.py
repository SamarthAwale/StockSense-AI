"""Small SQLite persistence layer for predictions and paper-trading records."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from config import DATABASE_PATH


class DatabaseManager:
    def __init__(self, path: str | Path = DATABASE_PATH):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.initialize()

    @contextmanager
    def _connect(self):
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def initialize(self) -> None:
        with self._connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS predictions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    symbol TEXT NOT NULL,
                    prediction_date TEXT NOT NULL,
                    predicted_close REAL NOT NULL,
                    actual_close REAL,
                    direction TEXT NOT NULL,
                    up_probability REAL,
                    model_name TEXT NOT NULL,
                    sentiment_score REAL,
                    interval_lower REAL,
                    interval_upper REAL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS transactions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    symbol TEXT NOT NULL,
                    side TEXT NOT NULL CHECK(side IN ('BUY', 'SELL')),
                    quantity REAL NOT NULL CHECK(quantity > 0),
                    price REAL NOT NULL CHECK(price >= 0),
                    brokerage REAL NOT NULL DEFAULT 0,
                    slippage REAL NOT NULL DEFAULT 0,
                    executed_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS dataset_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    symbol TEXT NOT NULL,
                    source TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    record_count INTEGER NOT NULL DEFAULT 0,
                    validation_status TEXT,
                    quality_score REAL,
                    details TEXT,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS connection_tests (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    symbol TEXT NOT NULL,
                    status TEXT NOT NULL,
                    source TEXT,
                    proxy_endpoint TEXT,
                    error TEXT,
                    tested_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS virtual_portfolios (
                    portfolio_id TEXT PRIMARY KEY,
                    initial_cash REAL NOT NULL CHECK(initial_cash >= 0),
                    cash_balance REAL NOT NULL CHECK(cash_balance >= 0),
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS portfolio_holdings (
                    portfolio_id TEXT NOT NULL,
                    symbol TEXT NOT NULL,
                    quantity REAL NOT NULL CHECK(quantity >= 0),
                    average_price REAL NOT NULL CHECK(average_price >= 0),
                    realized_pnl REAL NOT NULL DEFAULT 0,
                    updated_at TEXT NOT NULL,
                    PRIMARY KEY (portfolio_id, symbol),
                    FOREIGN KEY (portfolio_id) REFERENCES virtual_portfolios(portfolio_id)
                );
                CREATE TABLE IF NOT EXISTS portfolio_transactions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    portfolio_id TEXT NOT NULL,
                    symbol TEXT NOT NULL,
                    side TEXT NOT NULL CHECK(side IN ('BUY', 'SELL')),
                    quantity REAL NOT NULL CHECK(quantity > 0),
                    market_price REAL NOT NULL CHECK(market_price > 0),
                    execution_price REAL NOT NULL CHECK(execution_price > 0),
                    gross_value REAL NOT NULL CHECK(gross_value > 0),
                    brokerage REAL NOT NULL DEFAULT 0,
                    transaction_charges REAL NOT NULL DEFAULT 0,
                    slippage_cost REAL NOT NULL DEFAULT 0,
                    realized_pnl REAL NOT NULL DEFAULT 0,
                    executed_at TEXT NOT NULL,
                    FOREIGN KEY (portfolio_id) REFERENCES virtual_portfolios(portfolio_id)
                );
                CREATE TABLE IF NOT EXISTS portfolio_performance (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    portfolio_id TEXT NOT NULL,
                    recorded_at TEXT NOT NULL,
                    cash_balance REAL NOT NULL,
                    holdings_value REAL NOT NULL,
                    total_value REAL NOT NULL,
                    realized_pnl REAL NOT NULL,
                    unrealized_pnl REAL NOT NULL,
                    FOREIGN KEY (portfolio_id) REFERENCES virtual_portfolios(portfolio_id)
                );
                """
            )

    def save_dataset_event(self, **event: Any) -> int:
        with self._connect() as connection:
            cursor = connection.execute(
                """INSERT INTO dataset_events
                (symbol, source, event_type, record_count, validation_status,
                 quality_score, details, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (event.get("symbol"), event.get("source", "Unknown"),
                 event.get("event_type", "update"), int(event.get("record_count", 0)),
                 event.get("validation_status"), event.get("quality_score"),
                 event.get("details"), event.get("created_at", datetime.now(timezone.utc).isoformat())),
            )
            return int(cursor.lastrowid)

    def dataset_events(self, symbol: str | None = None) -> pd.DataFrame:
        query = "SELECT * FROM dataset_events"
        parameters: tuple[str, ...] = ()
        if symbol:
            query += " WHERE symbol = ?"
            parameters = (symbol,)
        query += " ORDER BY created_at DESC, id DESC"
        with self._connect() as connection:
            return pd.read_sql_query(query, connection, params=parameters)

    def save_connection_test(self, **test: Any) -> int:
        with self._connect() as connection:
            cursor = connection.execute(
                """INSERT INTO connection_tests
                (symbol, status, source, proxy_endpoint, error, tested_at)
                VALUES (?, ?, ?, ?, ?, ?)""",
                (test.get("symbol"), test.get("status"), test.get("source"),
                 test.get("proxy_endpoint"), test.get("error"),
                 test.get("tested_at", datetime.now(timezone.utc).isoformat())),
            )
            return int(cursor.lastrowid)

    def connection_tests(self, symbol: str | None = None) -> pd.DataFrame:
        query = "SELECT * FROM connection_tests"
        parameters: tuple[str, ...] = ()
        if symbol:
            query += " WHERE symbol = ?"
            parameters = (symbol,)
        query += " ORDER BY tested_at DESC, id DESC"
        with self._connect() as connection:
            return pd.read_sql_query(query, connection, params=parameters)

    def save_prediction(self, **prediction: Any) -> int:
        fields = {
            "symbol", "prediction_date", "predicted_close", "actual_close",
            "direction", "up_probability", "model_name", "sentiment_score",
            "interval_lower", "interval_upper",
        }
        values = {key: prediction.get(key) for key in fields}
        values["created_at"] = datetime.now(timezone.utc).isoformat()
        with self._connect() as connection:
            cursor = connection.execute(
                """INSERT INTO predictions
                (symbol, prediction_date, predicted_close, actual_close, direction,
                 up_probability, model_name, sentiment_score, interval_lower,
                 interval_upper, created_at)
                VALUES (:symbol, :prediction_date, :predicted_close, :actual_close,
                        :direction, :up_probability, :model_name, :sentiment_score,
                        :interval_lower, :interval_upper, :created_at)""",
                values,
            )
            return int(cursor.lastrowid)

    def prediction_history(self, symbol: str | None = None) -> pd.DataFrame:
        query = "SELECT * FROM predictions"
        parameters: tuple[str, ...] = ()
        if symbol:
            query += " WHERE symbol = ?"
            parameters = (symbol,)
        query += " ORDER BY prediction_date DESC, id DESC"
        with self._connect() as connection:
            return pd.read_sql_query(query, connection, params=parameters)

    def save_transaction(
        self,
        symbol: str,
        side: str,
        quantity: float,
        price: float,
        brokerage: float = 0.0,
        slippage: float = 0.0,
    ) -> int:
        side = side.upper()
        if side not in {"BUY", "SELL"}:
            raise ValueError("side must be BUY or SELL")
        if quantity <= 0 or price < 0:
            raise ValueError("quantity must be positive and price cannot be negative")
        with self._connect() as connection:
            cursor = connection.execute(
                """INSERT INTO transactions
                (symbol, side, quantity, price, brokerage, slippage, executed_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (symbol, side, quantity, price, brokerage, slippage,
                 datetime.now(timezone.utc).isoformat()),
            )
            return int(cursor.lastrowid)

    def transaction_history(self, symbol: str | None = None) -> pd.DataFrame:
        query = "SELECT * FROM transactions"
        parameters: tuple[str, ...] = ()
        if symbol:
            query += " WHERE symbol = ?"
            parameters = (symbol,)
        query += " ORDER BY executed_at DESC, id DESC"
        with self._connect() as connection:
            return pd.read_sql_query(query, connection, params=parameters)

    def ensure_portfolio(self, portfolio_id: str = "default", initial_cash: float = 100_000.0) -> dict[str, Any]:
        """Create a paper portfolio once, preserving its balance on restart."""
        if not portfolio_id.strip() or initial_cash < 0:
            raise ValueError("portfolio_id must be non-empty and initial_cash cannot be negative")
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as connection:
            connection.execute(
                "INSERT OR IGNORE INTO virtual_portfolios (portfolio_id, initial_cash, cash_balance, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
                (portfolio_id, float(initial_cash), float(initial_cash), now, now),
            )
            row = connection.execute("SELECT * FROM virtual_portfolios WHERE portfolio_id = ?", (portfolio_id,)).fetchone()
            return dict(row)

    def portfolio(self, portfolio_id: str = "default") -> dict[str, Any] | None:
        with self._connect() as connection:
            row = connection.execute("SELECT * FROM virtual_portfolios WHERE portfolio_id = ?", (portfolio_id,)).fetchone()
            return dict(row) if row else None

    def portfolio_holdings(self, portfolio_id: str = "default") -> pd.DataFrame:
        with self._connect() as connection:
            return pd.read_sql_query("SELECT * FROM portfolio_holdings WHERE portfolio_id = ? AND quantity > 0 ORDER BY symbol", connection, params=(portfolio_id,))

    def portfolio_transactions(self, portfolio_id: str = "default") -> pd.DataFrame:
        with self._connect() as connection:
            return pd.read_sql_query("SELECT * FROM portfolio_transactions WHERE portfolio_id = ? ORDER BY executed_at DESC, id DESC", connection, params=(portfolio_id,))

    def portfolio_performance(self, portfolio_id: str = "default") -> pd.DataFrame:
        with self._connect() as connection:
            return pd.read_sql_query("SELECT * FROM portfolio_performance WHERE portfolio_id = ? ORDER BY recorded_at", connection, params=(portfolio_id,))

    def record_portfolio_trade(self, *, portfolio_id: str, symbol: str, side: str, quantity: float,
                               market_price: float, execution_price: float, gross_value: float,
                               brokerage: float, transaction_charges: float, slippage_cost: float,
                               realized_pnl: float, cash_balance: float, holding_quantity: float,
                               average_price: float, holding_realized_pnl: float,
                               executed_at: str | None = None) -> int:
        """Atomically persist a validated trade, cash update and holding update."""
        side = side.upper()
        if side not in {"BUY", "SELL"} or quantity <= 0 or market_price <= 0 or cash_balance < 0 or holding_quantity < 0:
            raise ValueError("Invalid portfolio trade values")
        executed_at = executed_at or datetime.now(timezone.utc).isoformat()
        with self._connect() as connection:
            portfolio = connection.execute("SELECT 1 FROM virtual_portfolios WHERE portfolio_id = ?", (portfolio_id,)).fetchone()
            if portfolio is None:
                raise ValueError("Portfolio does not exist")
            cursor = connection.execute(
                """INSERT INTO portfolio_transactions
                (portfolio_id, symbol, side, quantity, market_price, execution_price, gross_value,
                 brokerage, transaction_charges, slippage_cost, realized_pnl, executed_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (portfolio_id, symbol, side, quantity, market_price, execution_price, gross_value,
                 brokerage, transaction_charges, slippage_cost, realized_pnl, executed_at),
            )
            connection.execute("UPDATE virtual_portfolios SET cash_balance = ?, updated_at = ? WHERE portfolio_id = ?", (cash_balance, executed_at, portfolio_id))
            connection.execute(
                """INSERT INTO portfolio_holdings (portfolio_id, symbol, quantity, average_price, realized_pnl, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(portfolio_id, symbol) DO UPDATE SET quantity=excluded.quantity,
                average_price=excluded.average_price, realized_pnl=excluded.realized_pnl, updated_at=excluded.updated_at""",
                (portfolio_id, symbol, holding_quantity, average_price, holding_realized_pnl, executed_at),
            )
            return int(cursor.lastrowid)

    def save_portfolio_performance(self, *, portfolio_id: str, cash_balance: float, holdings_value: float,
                                   total_value: float, realized_pnl: float, unrealized_pnl: float,
                                   recorded_at: str | None = None) -> int:
        recorded_at = recorded_at or datetime.now(timezone.utc).isoformat()
        with self._connect() as connection:
            cursor = connection.execute(
                """INSERT INTO portfolio_performance
                (portfolio_id, recorded_at, cash_balance, holdings_value, total_value, realized_pnl, unrealized_pnl)
                VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (portfolio_id, recorded_at, cash_balance, holdings_value, total_value, realized_pnl, unrealized_pnl),
            )
            return int(cursor.lastrowid)

