"""Storage for accounts, activity logs and the market-data cache.

Two interchangeable backends, chosen with the STORAGE environment variable:
  - sqlite (default): a local file at data/crypto.db, for development.
  - firestore: Google Cloud Firestore, for Cloud Run, where containers are ephemeral
    and the web service and the trading job must share state.
"""

import hashlib
import json
import os
import sqlite3
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(override=True)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
STORAGE = os.getenv("STORAGE", "sqlite").strip().lower()
LOG_RETENTION_DAYS = 7


def utc_now() -> str:
    """The current UTC time as ISO 8601, e.g. 2026-11-28T09:30:00Z."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class SqliteStore:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        with self._connect() as conn:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("CREATE TABLE IF NOT EXISTS accounts (name TEXT PRIMARY KEY, account TEXT)")
            conn.execute(
                """CREATE TABLE IF NOT EXISTS logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT, datetime TEXT, type TEXT, message TEXT)"""
            )
            conn.execute("CREATE TABLE IF NOT EXISTS cache (key TEXT PRIMARY KEY, ts REAL, value TEXT)")

    def _connect(self) -> sqlite3.Connection:
        # The desk, its MCP servers and the API are separate processes, so wait on locks.
        return sqlite3.connect(self.path, timeout=30)

    def read_account(self, name: str) -> dict | None:
        with self._connect() as conn:
            row = conn.execute("SELECT account FROM accounts WHERE name = ?", (name,)).fetchone()
        return json.loads(row[0]) if row else None

    def write_account(self, name: str, account: dict) -> None:
        with self._connect() as conn:
            conn.execute(
                """INSERT INTO accounts (name, account) VALUES (?, ?)
                   ON CONFLICT(name) DO UPDATE SET account=excluded.account""",
                (name, json.dumps(account)),
            )

    def write_log(self, name: str, type: str, message: str) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO logs (name, datetime, type, message) VALUES (?, ?, ?, ?)",
                (name, utc_now(), type, message),
            )

    def read_log(self, name: str, last_n: int) -> list[tuple[str, str, str]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT datetime, type, message FROM logs WHERE name = ? ORDER BY id DESC LIMIT ?",
                (name, last_n),
            ).fetchall()
        return list(reversed(rows))

    def cache_get(self, key: str) -> tuple[float, object] | None:
        with self._connect() as conn:
            row = conn.execute("SELECT ts, value FROM cache WHERE key = ?", (key,)).fetchone()
        return (row[0], json.loads(row[1])) if row else None

    def cache_put(self, key: str, value: object) -> None:
        with self._connect() as conn:
            conn.execute(
                """INSERT INTO cache (key, ts, value) VALUES (?, ?, ?)
                   ON CONFLICT(key) DO UPDATE SET ts=excluded.ts, value=excluded.value""",
                (key, time.time(), json.dumps(value)),
            )


class FirestoreStore:
    """Collections: accounts/{name}, logs/{name}/entries/{auto}, cache/{sha256(key)}.

    Values are stored as JSON strings because Firestore can't hold nested arrays,
    such as the portfolio value time series. Log entries carry an expire_at field
    for a Firestore TTL policy, so old logs are deleted automatically.
    """

    def __init__(self):
        from google.cloud import firestore

        self.firestore = firestore
        self.db = firestore.Client(database=os.getenv("FIRESTORE_DATABASE", "(default)"))

    def read_account(self, name: str) -> dict | None:
        doc = self.db.collection("accounts").document(name).get()
        return json.loads(doc.get("data")) if doc.exists else None

    def write_account(self, name: str, account: dict) -> None:
        self.db.collection("accounts").document(name).set({"data": json.dumps(account)})

    def _entries(self, name: str):
        return self.db.collection("logs").document(name).collection("entries")

    def write_log(self, name: str, type: str, message: str) -> None:
        self._entries(name).add({
            "seq": time.time_ns(),
            "datetime": utc_now(),
            "type": type,
            "message": message,
            "expire_at": datetime.now(timezone.utc) + timedelta(days=LOG_RETENTION_DAYS),
        })

    def read_log(self, name: str, last_n: int) -> list[tuple[str, str, str]]:
        query = self._entries(name).order_by("seq", direction=self.firestore.Query.DESCENDING).limit(last_n)
        rows = [(d.get("datetime"), d.get("type"), d.get("message")) for d in query.stream()]
        return list(reversed(rows))

    def _cache_doc(self, key: str):
        return self.db.collection("cache").document(hashlib.sha256(key.encode()).hexdigest())

    def cache_get(self, key: str) -> tuple[float, object] | None:
        doc = self._cache_doc(key).get()
        return (doc.get("ts"), json.loads(doc.get("value"))) if doc.exists else None

    def cache_put(self, key: str, value: object) -> None:
        self._cache_doc(key).set({"key": key, "ts": time.time(), "value": json.dumps(value)})


if STORAGE == "firestore":
    _store = FirestoreStore()
else:
    _store = SqliteStore(Path(os.getenv("SQLITE_PATH", PROJECT_ROOT / "data" / "crypto.db")))


def read_account(name: str) -> dict | None:
    return _store.read_account(name.lower())


def write_account(name: str, account: dict) -> None:
    _store.write_account(name.lower(), account)


def write_log(name: str, type: str, message: str) -> None:
    _store.write_log(name.lower(), type, message)


def read_log(name: str, last_n: int = 10) -> list[tuple[str, str, str]]:
    """The most recent log lines for a trader as (datetime, type, message), oldest first."""
    return _store.read_log(name.lower(), last_n)


def cache_get(key: str, max_age: float | None) -> object | None:
    """A cached value no older than max_age seconds; any age when max_age is None."""
    hit = _store.cache_get(key)
    if not hit or (max_age is not None and time.time() - hit[0] > max_age):
        return None
    return hit[1]


def cache_put(key: str, value: object) -> None:
    _store.cache_put(key, value)
