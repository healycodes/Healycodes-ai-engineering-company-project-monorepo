"""The two databases of the API.

TinyDB (JSON files):

- Supplier directory: SUPPLIERS_DB_PATH (default data/suppliers.json)
- Incident manager: INCIDENTS_DB_PATH (default data/incidents.json)
- Users and profiles: AUTH_DB_PATH (default data/auth.json). Users and profiles
  live in TinyDB only, also after a relational database is added.

Supabase (PostgreSQL), through SQLModel:

- Inventory and telemetry events: DATABASE_URL. Each request gets its own session from get_db().

Tests point every variable at temporary databases.
"""

from __future__ import annotations

import os
from collections.abc import Iterator
from functools import lru_cache
from pathlib import Path
from threading import RLock

from fastapi import HTTPException, status
from sqlalchemy.engine import Engine, make_url
from sqlmodel import Session, SQLModel, create_engine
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


def get_suppliers_db() -> TinyDB:
    return _get("suppliers", "SUPPLIERS_DB_PATH", DEFAULT_DB_PATH)


def suppliers_table():
    return get_suppliers_db().table("suppliers")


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


# ----------------------------------------------------------------- Supabase (PostgreSQL)

def inventory_configured() -> bool:
    return bool(os.getenv("DATABASE_URL", "").strip())


@lru_cache
def get_engine() -> Engine:
    """One engine for the whole app. It keeps the pool of connections, not a session."""
    url = make_url(os.environ["DATABASE_URL"].strip())
    if url.drivername in ("postgres", "postgresql"):
        # Supabase's link doesn't name a driver, and SQLAlchemy's default is not the one installed here.
        url = url.set(drivername="postgresql+psycopg2")
    # pool_pre_ping replaces connections that Supabase closed while they were idle.
    return create_engine(url, pool_pre_ping=True)


def create_tables() -> None:
    """Create the Supabase tables that don't exist yet.

    Good enough for development. A shared production database needs migrations (Alembic).
    """
    import models  # noqa: F401  (registers the tables)

    SQLModel.metadata.create_all(get_engine())
    from inventory.upgrade import add_missing_columns

    add_missing_columns(get_engine())


def require_database() -> None:
    if not inventory_configured():
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE,
                            detail="The Supabase database is not configured. Set DATABASE_URL.")


def get_db() -> Iterator[Session]:
    """One session per request. Use it with Depends(get_db)."""
    require_database()
    with Session(get_engine()) as session:
        yield session
