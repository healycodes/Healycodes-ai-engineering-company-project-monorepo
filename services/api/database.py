"""TinyDB setup.

- Supplier directory: SUPPLIERS_DB_PATH (default data/suppliers.json)
- Incident manager: INCIDENTS_DB_PATH (default data/incidents.json)
- Users and profiles: AUTH_DB_PATH (default data/auth.json). Users and profiles
  live in TinyDB only, also after a relational database is added.

Tests point both variables at temporary files.
"""

from __future__ import annotations

import os
from pathlib import Path
from threading import RLock

from tinydb import TinyDB

DATA_DIR = Path(__file__).resolve().parent / "data"
DEFAULT_DB_PATH = DATA_DIR / "suppliers.json"
DEFAULT_AUTH_DB_PATH = DATA_DIR / "auth.json"
DEFAULT_INCIDENTS_DB_PATH = DATA_DIR / "incidents.json"

_open: dict[str, tuple[Path, TinyDB]] = {}
lock = RLock()  # TinyDB is not thread-safe; FastAPI runs sync routes in a thread pool


def _get(name: str, env_var: str, default: Path) -> TinyDB:
    """Return the shared TinyDB instance for one file, reopening it if the path changed."""
    path = Path(os.getenv(env_var, default))
    current = _open.get(name)
    if current is None or current[0] != path:
        if current is not None:
            current[1].close()
        path.parent.mkdir(parents=True, exist_ok=True)
        _open[name] = (path, TinyDB(path, indent=2, ensure_ascii=False))
    return _open[name][1]


def db_path() -> Path:
    return Path(os.getenv("SUPPLIERS_DB_PATH", DEFAULT_DB_PATH))


def get_db() -> TinyDB:
    return _get("suppliers", "SUPPLIERS_DB_PATH", DEFAULT_DB_PATH)


def suppliers_table():
    return get_db().table("suppliers")


def get_auth_db() -> TinyDB:
    return _get("auth", "AUTH_DB_PATH", DEFAULT_AUTH_DB_PATH)


def users_table():
    return get_auth_db().table("users")


def profiles_table():
    return get_auth_db().table("profiles")


def password_resets_table():
    """One row per reset link: hashed token id, user, expiry and when it was used."""
    return get_auth_db().table("password_resets")


def get_incidents_db() -> TinyDB:
    return _get("incidents", "INCIDENTS_DB_PATH", DEFAULT_INCIDENTS_DB_PATH)


def incidents_table():
    return get_incidents_db().table("incidents")


def seed_imports_table():
    """CSV ticket_id -> incident id. Duplicate control for the seed; ticket_id is not part of Incident."""
    return get_incidents_db().table("seed_imports")


def close_db() -> None:
    for _, db in _open.values():
        db.close()
    _open.clear()
