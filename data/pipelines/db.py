"""Connection to Supabase for the pipelines."""

from __future__ import annotations

import os
from functools import lru_cache

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine, make_url


def _database_url() -> str:
    """DATABASE_URL, as in the API. On a Prefect server without it: the Secret block nexova-supabase."""
    url = os.getenv("DATABASE_URL", "").strip()
    if url:
        return url
    from prefect.blocks.system import Secret

    try:
        return Secret.load("nexova-supabase").get()
    except ValueError as error:
        raise RuntimeError("Set DATABASE_URL, or create the Prefect Secret block nexova-supabase.") from error


@lru_cache
def get_engine() -> Engine:
    url = make_url(_database_url())
    if url.drivername in ("postgres", "postgresql"):
        url = url.set(drivername="postgresql+psycopg2")  # the driver installed here
    return create_engine(url, pool_pre_ping=True, pool_size=2, connect_args={"connect_timeout": 10})
