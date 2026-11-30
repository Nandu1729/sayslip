"""SQLite storage and demo seed data."""
from __future__ import annotations

import json
import os
import sqlite3
import threading
import unicodedata
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

_lock = threading.RLock()
_conn: sqlite3.Connection | None = None


def now() -> datetime:
    """Current time. Tests replace this to move the clock."""
    return datetime.now(timezone.utc)


def iso(dt: datetime | None = None) -> str:
    return (dt or now()).isoformat(timespec="seconds")


SCHEMA = """
CREATE TABLE IF NOT EXISTS contractors (id INTEGER PRIMARY KEY, name TEXT, site TEXT);
CREATE TABLE IF NOT EXISTS workers (id INTEGER PRIMARY KEY, name TEXT, lang TEXT, aliases TEXT);
CREATE TABLE IF NOT EXISTS entries (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  contractor_id INTEGER, worker_id INTEGER, day TEXT,
  wage INTEGER DEFAULT 0, advance INTEGER DEFAULT 0,
  deduction INTEGER DEFAULT 0, paid_today INTEGER DEFAULT 0,
  status TEXT DEFAULT 'draft', flag TEXT DEFAULT '', transcript TEXT DEFAULT '',
  token TEXT, token_expires TEXT, stage TEXT DEFAULT 'consent',
  unclear_count INTEGER DEFAULT 0, cannot_talk_count INTEGER DEFAULT 0,
  created_at TEXT, sent_at TEXT);
CREATE TABLE IF NOT EXISTS seals (
  id INTEGER PRIMARY KEY AUTOINCREMENT, entry_id INTEGER UNIQUE,
  record TEXT, sealed_at TEXT, prev_hash TEXT, seal_hash TEXT);
CREATE TABLE IF NOT EXISTS disputes (
  id INTEGER PRIMARY KEY AUTOINCREMENT, entry_id INTEGER,
  claimed_amount INTEGER, reply_transcript TEXT, status TEXT DEFAULT 'open',
  created_at TEXT, resolved_at TEXT);
CREATE TABLE IF NOT EXISTS audit_log (
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, entry_id INTEGER, event TEXT, detail TEXT);
-- Sealed records are append-only: the database itself refuses edits.
CREATE TRIGGER IF NOT EXISTS seals_no_update BEFORE UPDATE ON seals
  BEGIN SELECT RAISE(ABORT, 'sealed records are append-only'); END;
CREATE TRIGGER IF NOT EXISTS seals_no_delete BEFORE DELETE ON seals
  WHEN (SELECT COUNT(*) FROM entries WHERE id = OLD.entry_id) > 0
  BEGIN SELECT RAISE(ABORT, 'sealed records are append-only'); END;
"""

CONTRACTORS = [(1, "Raju Mestri", "Sri Sai Residency, Hyderabad"),
               (2, "Salim Thekedar", "Sri Sai Residency, Hyderabad")]

# Aliases cover the spellings and scripts a speech engine may return.
WORKERS = [
    (1, "Lakshmi", "te", ["lakshmi", "laxmi", "lakshmamma", "లక్ష్మి", "లక్ష్మీ", "लक्ष्मी"]),
    (2, "Ramesh", "hi", ["ramesh", "రమేష్", "రమేశ్", "रमेश"]),
    (3, "Saraswati", "te", ["saraswati", "saraswathi", "sarswati", "సరస్వతి", "सरस्वती"]),
    (4, "Imran", "hi", ["imran", "ఇమ్రాన్", "इमरान"]),
    (5, "Mary", "en", ["mary", "meri", "మేరీ", "मैरी"]),
]


def db_path() -> str:
    return os.environ.get("DATABASE_PATH", "data/sayslip.db")


def conn() -> sqlite3.Connection:
    global _conn
    with _lock:
        if _conn is None:
            path = db_path()
            if path != ":memory:":
                Path(path).parent.mkdir(parents=True, exist_ok=True)
            _conn = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
            _conn.row_factory = sqlite3.Row
            _conn.executescript(SCHEMA)
            seed()
        return _conn


def close() -> None:
    global _conn
    with _lock:
        if _conn is not None:
            _conn.close()
            _conn = None


def q(sql: str, args: tuple = ()) -> list[dict]:
    with _lock:
        return [dict(r) for r in conn().execute(sql, args).fetchall()]


def one(sql: str, args: tuple = ()) -> dict | None:
    rows = q(sql, args)
    return rows[0] if rows else None


def run(sql: str, args: tuple = ()) -> int:
    with _lock:
        return conn().execute(sql, args).lastrowid or 0


@contextmanager
def transaction() -> Iterator[None]:
    with _lock:
        connection = conn()
        connection.execute("BEGIN IMMEDIATE")
        with connection:
            yield


def log(entry_id: int | None, event: str, detail: str = "") -> None:
    run("INSERT INTO audit_log (ts, entry_id, event, detail) VALUES (?,?,?,?)",
        (iso(), entry_id, event, detail))


def seed() -> None:
    """Load demo people. Safe to call any number of times."""
    c = _conn
    assert c is not None
    for row in CONTRACTORS:
        c.execute("INSERT OR IGNORE INTO contractors (id, name, site) VALUES (?,?,?)", row)
    for wid, name, lang, aliases in WORKERS:
        c.execute("INSERT OR IGNORE INTO workers (id, name, lang, aliases) VALUES (?,?,?,?)",
                  (wid, name, lang, json.dumps(aliases, ensure_ascii=False)))


def reset() -> None:
    """Wipe all wage data and start the demo again."""
    with _lock:
        c = conn()
        for table in ("entries", "seals", "disputes", "audit_log"):
            c.execute(f"DELETE FROM {table}")
        seed()


def workers() -> list[dict]:
    out = []
    for w in q("SELECT * FROM workers ORDER BY id"):
        w["aliases"] = [unicodedata.normalize("NFC", a).lower() for a in json.loads(w["aliases"])]
        out.append(w)
    return out
