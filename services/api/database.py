"""TinyDB setup for the supplier directory.

The JSON file path can be changed with SUPPLIERS_DB_PATH (tests use a temp file).
"""

from __future__ import annotations

import os
from pathlib import Path
from threading import Lock

from tinydb import TinyDB

DEFAULT_DB_PATH = Path(__file__).resolve().parent / "data" / "suppliers.json"

_db: TinyDB | None = None
_db_path: Path | None = None
lock = Lock()  # TinyDB is not thread-safe; FastAPI runs sync routes in a thread pool


def db_path() -> Path:
    return Path(os.getenv("SUPPLIERS_DB_PATH", DEFAULT_DB_PATH))


def get_db() -> TinyDB:
    """Return the shared TinyDB instance, reopening it if the path changed."""
    global _db, _db_path
    path = db_path()
    if _db is None or _db_path != path:
        if _db is not None:
            _db.close()
        path.parent.mkdir(parents=True, exist_ok=True)
        _db = TinyDB(path, indent=2, ensure_ascii=False)
        _db_path = path
    return _db


def suppliers_table():
    return get_db().table("suppliers")


def close_db() -> None:
    global _db, _db_path
    if _db is not None:
        _db.close()
    _db, _db_path = None, None
