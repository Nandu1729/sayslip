"""Copies of the database taken before anything wipes it, and a way to put one back.

    python -m app.backup list
    python -m app.backup restore            # the newest copy
    python -m app.backup restore <file>
"""
from __future__ import annotations

import os
import sqlite3
import sys
from pathlib import Path

from . import db

KEEP = 20


def backup_dir() -> Path:
    configured = os.environ.get("BACKUP_DIR")
    if configured:
        return Path(configured)
    path = db.db_path()
    return (Path("data") if path == ":memory:" else Path(path).parent) / "backups"


def backups() -> list[Path]:
    return sorted(backup_dir().glob("sayslip-*.db"))


def backup(reason: str = "manual") -> Path:
    """Write a consistent copy of the live database and keep the newest few."""
    folder = backup_dir()
    folder.mkdir(parents=True, exist_ok=True)
    stamp = db.now().astimezone(db.IST).strftime("%Y%m%d-%H%M%S")
    target = folder / f"sayslip-{stamp}-{reason}.db"
    n = 1
    while target.exists():
        n += 1
        target = folder / f"sayslip-{stamp}-{reason}-{n}.db"
    with db._lock:
        copy = sqlite3.connect(target)
        try:
            db.conn().backup(copy)
        finally:
            copy.close()
    for old in backups()[:-KEEP]:
        old.unlink(missing_ok=True)
    return target


def restore(source: Path | None = None) -> Path:
    """Replace the live data with a backup copy. Takes a copy of the current data first."""
    source = source or (backups()[-1] if backups() else None)
    if source is None or not Path(source).is_file():
        raise FileNotFoundError("No backup to restore")
    backup("before-restore")
    with db._lock:
        copy = sqlite3.connect(source)
        try:
            copy.backup(db.conn())
        finally:
            copy.close()
    return Path(source)


def main(args: list[str]) -> int:
    if args[:1] == ["list"]:
        for path in backups():
            print(path)
        return 0
    if args[:1] == ["restore"]:
        restored = restore(Path(args[1]) if len(args) > 1 else None)
        print(f"Restored {restored}. Reload the pages.")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
