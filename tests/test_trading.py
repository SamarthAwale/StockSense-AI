from pathlib import Path

import pytest

from database.db_manager import DatabaseManager
from modules.virtual_trading import VirtualTradingEngine


@pytest.fixture
def database_path():
    path = Path("data") / "test_milestone5_portfolio.sqlite3"
    for suffix in ("", "-wal", "-shm"):
        candidate = Path(f"{path}{suffix}")
        if candidate.exists():
            candidate.unlink()
    yield path
    for suffix in ("", "-wal", "-shm"):
        candidate = Path(f"{path}{suffix}")
        if candidate.exists():
            candidate.unlink()


def test_initial_capital_and_database_persistence(database_path):
    db = DatabaseManager(database_path)
    engine = VirtualTradingEngine(db)
    assert engine.snapshot()["cash_balance"] == pytest.approx(100_000)
    assert VirtualTradingEngine(db).snapshot()["cash_balance"] == pytest.approx(100_000)


def test_buy_sell_costs_average_price_and_realized_pnl(database_path):
    engine = VirtualTradingEngine(DatabaseManager(database_path), brokerage_rate=0.001, transaction_charge_rate=0.0002, slippage_rate=0.01)
    bought = engine.buy("INFY.NS", 10, 100, timestamp="2026-01-01T00:00:00+00:00")
    assert bought["execution_price"] == pytest.approx(101)
    snapshot = engine.snapshot({"INFY.NS": 110})
    assert snapshot["holdings"].iloc[0]["average_price"] == pytest.approx(101)
    sold = engine.sell("INFY.NS", 5, 120, timestamp="2026-01-02T00:00:00+00:00")
    assert sold["realized_pnl"] > 0
    after = engine.snapshot({"INFY.NS": 120})
    assert after["holdings"].iloc[0]["quantity"] == pytest.approx(5)
    assert after["realized_pnl"] == pytest.approx(sold["realized_pnl"])
    assert len(engine.transaction_history()) == 2


def test_invalid_orders_and_cash_holdings_validation(database_path):
    engine = VirtualTradingEngine(DatabaseManager(database_path), brokerage_rate=0.001, transaction_charge_rate=0.0002, slippage_rate=0.01)
    with pytest.raises(ValueError, match="positive"):
        engine.buy("TCS.NS", 0, 100)
    with pytest.raises(ValueError, match="cash"):
        engine.buy("TCS.NS", 10_000, 100)
    with pytest.raises(ValueError, match="holdings"):
        engine.sell("TCS.NS", 1, 100)


def test_multiple_stocks_and_unrealized_pnl(database_path):
    engine = VirtualTradingEngine(DatabaseManager(database_path), brokerage_rate=0.001, transaction_charge_rate=0.0002, slippage_rate=0.01)
    engine.buy("INFY.NS", 2, 100)
    engine.buy("TCS.NS", 3, 200)
    snapshot = engine.snapshot({"INFY.NS": 110, "TCS.NS": 190})
    assert set(snapshot["holdings"]["symbol"]) == {"INFY.NS", "TCS.NS"}
    assert snapshot["unrealized_pnl"] != 0
