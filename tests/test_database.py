from pathlib import Path

from database.db_manager import DatabaseManager


def test_database_persists_predictions_and_transactions():
    path = Path("data") / "test_stocksense.sqlite3"
    for suffix in ("", "-wal", "-shm"):
        candidate = Path(f"{path}{suffix}")
        if candidate.exists():
            candidate.unlink()
    try:
        database = DatabaseManager(path)
        prediction_id = database.save_prediction(
            symbol="INFY.NS",
            prediction_date="2026-01-02",
            predicted_close=1500.0,
            actual_close=None,
            direction="UP",
            up_probability=0.62,
            model_name="Random Forest",
        )
        transaction_id = database.save_transaction("INFY.NS", "BUY", 2, 1490)

        assert prediction_id == 1
        assert transaction_id == 1
        assert len(database.prediction_history("INFY.NS")) == 1
        assert database.transaction_history("INFY.NS").iloc[0]["side"] == "BUY"
    finally:
        for suffix in ("", "-wal", "-shm"):
            candidate = Path(f"{path}{suffix}")
            if candidate.exists():
                candidate.unlink()
