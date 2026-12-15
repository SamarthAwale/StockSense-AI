from pathlib import Path

import pytest

from database.db_manager import DatabaseManager
from modules.authentication import AuthManager, AuthenticationError


@pytest.fixture
def auth_path():
    path = Path("data") / "test_authentication.sqlite3"
    for suffix in ("", "-wal", "-shm"):
        candidate = Path(f"{path}{suffix}")
        if candidate.exists():
            candidate.unlink()
    yield path
    for suffix in ("", "-wal", "-shm"):
        candidate = Path(f"{path}{suffix}")
        if candidate.exists():
            candidate.unlink()


def test_password_hash_authentication_and_invalid_password(auth_path):
    auth = AuthManager(auth_path)
    auth.create_user("admin@example.com", "correct horse battery")
    assert auth.user_count() == 1
    assert auth.authenticate("admin@example.com", "correct horse battery")["role"] == "user"
    assert auth.authenticate("admin@example.com", "wrong password") is None
    assert auth.authenticate("unknown@example.com", "correct horse battery") is None


def test_duplicate_users_and_short_passwords_are_rejected(auth_path):
    auth = AuthManager(auth_path)
    auth.create_user("admin", "long enough password")
    try:
        auth.create_user("ADMIN", "another long password")
        raise AssertionError("duplicate user should fail")
    except AuthenticationError as exc:
        assert "already exists" in str(exc)
    try:
        auth.create_user("new-user", "short")
        raise AssertionError("short password should fail")
    except AuthenticationError as exc:
        assert "8 characters" in str(exc)


def test_auth_tables_can_initialize_alongside_existing_database(auth_path):
    database = DatabaseManager(auth_path)
    database.save_transaction("INFY.NS", "BUY", 1, 100)
    auth = AuthManager(auth_path)
    auth.create_user("researcher", "secure password")
    assert len(database.transaction_history()) == 1
    assert auth.user_count() == 1


def test_registration_validates_fields_and_authenticates_by_email(auth_path):
    auth = AuthManager(auth_path)
    auth.register_user("Aarav Sharma", "aarav", "aarav@example.com", "secure pass", "secure pass")
    user = auth.authenticate("aarav@example.com", "secure pass")
    assert user["full_name"] == "Aarav Sharma"
    assert user["email"] == "aarav@example.com"
    assert user["role"] == "user"
    assert auth.authenticate("aarav@example.com", "wrong pass") is None


@pytest.mark.parametrize(
    ("fields", "message"),
    [
        (("Aarav", "aarav", "aarav@example.com", "secure pass", "different"), "do not match"),
        (("Aarav", "aarav", "not-an-email", "secure pass", "secure pass"), "valid email"),
        (("Aarav", "aarav", "aarav@example.com", "short", "short"), "8 characters"),
    ],
)
def test_registration_rejects_invalid_input(auth_path, fields, message):
    auth = AuthManager(auth_path)
    with pytest.raises(AuthenticationError, match=message):
        auth.register_user(*fields)


def test_registration_rejects_duplicate_username_and_email(auth_path):
    auth = AuthManager(auth_path)
    auth.register_user("Aarav Sharma", "aarav", "aarav@example.com", "secure pass", "secure pass")
    with pytest.raises(AuthenticationError, match="username already exists"):
        auth.register_user("Another User", "AARAV", "another@example.com", "secure pass", "secure pass")
    with pytest.raises(AuthenticationError, match="email address already exists"):
        auth.register_user("Another User", "another", "AARAV@EXAMPLE.COM", "secure pass", "secure pass")
