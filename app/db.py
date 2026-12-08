"""SQLite storage and demo seed data."""
from __future__ import annotations

import json
import os
import sqlite3
import threading
import unicodedata
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

_lock = threading.RLock()
_conn: sqlite3.Connection | None = None


def now() -> datetime:
    """Current time. Tests replace this to move the clock."""
    return datetime.now(timezone.utc)


# Wage days follow the site's clock. India has one time zone and no daylight saving.
IST = timezone(timedelta(hours=5, minutes=30), "IST")


def today() -> str:
    """The wage day in India time: a line recorded at 00:15 IST belongs to that new day."""
    return now().astimezone(IST).date().isoformat()


def iso(dt: datetime | None = None) -> str:
    return (dt or now()).isoformat(timespec="seconds")


SCHEMA = """
CREATE TABLE IF NOT EXISTS contractors (id INTEGER PRIMARY KEY, name TEXT, site TEXT);
CREATE TABLE IF NOT EXISTS workers (id INTEGER PRIMARY KEY, name TEXT, lang TEXT, aliases TEXT);
CREATE TABLE IF NOT EXISTS entries (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  contractor_id INTEGER, worker_id INTEGER, day TEXT, draft_name TEXT NOT NULL DEFAULT '',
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
DEMO_WORKERS = json.loads((Path(__file__).resolve().parent.parent / "config" / "demo-workers.json").read_text("utf-8"))
DEMO_NAMES = frozenset(name.casefold() for _, name, _, _ in DEMO_WORKERS)


def demo_roster() -> bool:
    return os.environ.get("DEMO_ROSTER_ONLY", "1") != "0"


def db_path() -> str:
    return os.environ.get("DATABASE_PATH", "data/sayslip.db")


def conn() -> sqlite3.Connection:
    global _conn
    with _lock:
        if _conn is None:
            path = db_path()
            if path != ":memory:":
                Path(path).parent.mkdir(parents=True, exist_ok=True)
            connection = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
            connection.row_factory = sqlite3.Row
            try:
                connection.executescript(SCHEMA)
                connection.execute("BEGIN IMMEDIATE")
                with connection:
                    if not any(row["name"] == "draft_name" for row in connection.execute("PRAGMA table_info(entries)")):
                        connection.execute("ALTER TABLE entries ADD COLUMN draft_name TEXT NOT NULL DEFAULT ''")
                    seed(connection)
            except BaseException:
                connection.close()
                raise
            _conn = connection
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
    """Run a block as one all-or-nothing unit that no other request can interleave with.

    Nested use joins the outer transaction, so service functions can call each other.
    """
    with _lock:
        connection = conn()
        if connection.in_transaction:
            yield
            return
        connection.execute("BEGIN IMMEDIATE")
        with connection:
            yield


def log(entry_id: int | None, event: str, detail: str = "") -> None:
    run("INSERT INTO audit_log (ts, entry_id, event, detail) VALUES (?,?,?,?)",
        (iso(), entry_id, event, detail))


def seed(connection: sqlite3.Connection) -> None:
    """Load the prototype roster without reassigning existing worker IDs."""
    for row in CONTRACTORS:
        connection.execute("INSERT OR IGNORE INTO contractors (id, name, site) VALUES (?,?,?)", row)
    if demo_roster():
        seed_demo_workers(connection)


def seed_demo_workers(connection: sqlite3.Connection) -> None:
    for _, name, lang, aliases in DEMO_WORKERS:
        worker = connection.execute("SELECT id, aliases FROM workers WHERE name = ? COLLATE NOCASE ORDER BY id LIMIT 1",
                                    (name,)).fetchone()
        if worker is None:
            connection.execute("INSERT INTO workers (name, lang, aliases) VALUES (?,?,?)",
                               (name, lang, json.dumps(aliases, ensure_ascii=False)))
        else:
            current = json.loads(worker[1])
            merged = list(dict.fromkeys([*current, *aliases]))
            if merged != current:
                connection.execute("UPDATE workers SET aliases = ? WHERE id = ?",
                                   (json.dumps(merged, ensure_ascii=False), worker[0]))


def reset() -> int:
    """Wipe all wage data and start the demo again. Returns how many lines were removed."""
    with transaction():
        c = conn()
        removed = c.execute("SELECT COUNT(*) FROM entries").fetchone()[0]
        for table in ("entries", "seals", "disputes", "audit_log"):
            c.execute(f"DELETE FROM {table}")
        seed(c)
        return removed


def workers() -> list[dict]:
    out = []
    for w in q("SELECT * FROM workers ORDER BY id"):
        w["aliases"] = [unicodedata.normalize("NFC", a).casefold() for a in json.loads(w["aliases"])]
        out.append(w)
    return out


def selectable_workers() -> list[dict]:
    return [worker for worker in workers() if not demo_roster() or worker["name"].casefold() in DEMO_NAMES]
