"""Local prototype authentication using PBKDF2 password hashes."""

from __future__ import annotations

import hashlib
import hmac
import os
import re
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from config import DATABASE_PATH

USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9_.@+-]{3,120}$")
EMAIL_PATTERN = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
PBKDF2_ITERATIONS = 240_000


class AuthenticationError(ValueError):
    """Raised for invalid or duplicate account operations."""


class AuthManager:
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
            connection.execute("""CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL UNIQUE COLLATE NOCASE,
                password_hash TEXT NOT NULL,
                salt TEXT NOT NULL,
                iterations INTEGER NOT NULL,
                role TEXT NOT NULL DEFAULT 'user',
                created_at TEXT NOT NULL,
                last_login TEXT,
                full_name TEXT NOT NULL DEFAULT '',
                email TEXT
            )""")
            columns = {row[1] for row in connection.execute("PRAGMA table_info(users)").fetchall()}
            if "full_name" not in columns:
                connection.execute("ALTER TABLE users ADD COLUMN full_name TEXT NOT NULL DEFAULT ''")
            if "email" not in columns:
                connection.execute("ALTER TABLE users ADD COLUMN email TEXT")
            connection.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_users_email ON users(email) WHERE email IS NOT NULL")

    @staticmethod
    def _validate_username(username: str) -> str:
        username = username.strip().lower()
        if not USERNAME_PATTERN.fullmatch(username):
            raise AuthenticationError("Use 3-120 letters, numbers or common username characters.")
        return username

    @staticmethod
    def _validate_email(email: str) -> str:
        email = email.strip().lower()
        if not EMAIL_PATTERN.fullmatch(email) or len(email) > 254:
            raise AuthenticationError("Enter a valid email address.")
        return email

    @staticmethod
    def _validate_password(password: str) -> None:
        if len(password) < 8:
            raise AuthenticationError("Password must contain at least 8 characters.")

    @staticmethod
    def _hash_password(password: str, salt: bytes, iterations: int = PBKDF2_ITERATIONS) -> str:
        return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations).hex()

    def user_count(self) -> int:
        with self._connect() as connection:
            return int(connection.execute("SELECT COUNT(*) FROM users").fetchone()[0])

    def create_user(self, username: str, password: str, role: str = "user", *, full_name: str = "", email: str | None = None) -> int:
        username = self._validate_username(username)
        self._validate_password(password)
        if role not in {"admin", "user"}:
            raise AuthenticationError("Unsupported user role.")
        full_name = full_name.strip() or username
        if len(full_name) > 120:
            raise AuthenticationError("Enter your full name.")
        email = self._validate_email(email) if email is not None else None
        salt = os.urandom(16)
        now = datetime.now(timezone.utc).isoformat()
        try:
            with self._connect() as connection:
                cursor = connection.execute(
                    """INSERT INTO users
                    (username, password_hash, salt, iterations, role, created_at, full_name, email)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                    (username, self._hash_password(password, salt), salt.hex(), PBKDF2_ITERATIONS, role, now, full_name, email),
                )
                return int(cursor.lastrowid)
        except sqlite3.IntegrityError as exc:
            if email and "email" in str(exc).lower():
                raise AuthenticationError("That email address already exists.") from exc
            raise AuthenticationError("That username already exists.") from exc

    def register_user(self, full_name: str, username: str, email: str, password: str, confirmation: str, role: str = "user") -> int:
        """Validate and persist a registration request without ever storing plaintext passwords."""
        if not all((full_name.strip(), username.strip(), email.strip(), password, confirmation)):
            raise AuthenticationError("Please complete all required fields.")
        if password != confirmation:
            raise AuthenticationError("Passwords do not match.")
        return self.create_user(username, password, role=role, full_name=full_name, email=email)

    def authenticate(self, username: str, password: str) -> dict[str, str] | None:
        username = username.strip().lower()
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM users WHERE username = ? COLLATE NOCASE OR email = ? COLLATE NOCASE",
                (username, username),
            ).fetchone()
            if row is None:
                return None
            candidate = self._hash_password(password, bytes.fromhex(row["salt"]), int(row["iterations"]))
            if not hmac.compare_digest(candidate, row["password_hash"]):
                return None
            connection.execute("UPDATE users SET last_login = ? WHERE id = ?", (datetime.now(timezone.utc).isoformat(), row["id"]))
            return {"id": str(row["id"]), "username": row["username"], "full_name": row["full_name"] or "", "email": row["email"] or "", "role": row["role"]}


def is_authenticated() -> bool:
    import streamlit as st
    return bool(st.session_state.get("authenticated", False) and st.session_state.get("user"))


def logout() -> None:
    import streamlit as st
    for key in ("authenticated", "user", "auth_view"):
        st.session_state.pop(key, None)
