"""Dead letter queue (table dead_letter_tasks): what failed for good, so nothing disappears in silence."""

from __future__ import annotations

import json
import logging
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import redis
from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError

SCHEMA_SQL = Path(__file__).with_name("dead_letters.sql")
WAITING = "nexova:dead-letters"  # Redis list: the ones that the database couldn't take

log = logging.getLogger("nexova.tasks")


def create_table(engine: Engine) -> None:
    for wait in (0.2, 0.5, 1, None):
        with engine.connect() as connection:
            if connection.execute(text("select to_regclass('dead_letter_tasks')")).scalar() is not None:
                return
        try:
            with engine.begin() as connection:
                connection.exec_driver_sql(SCHEMA_SQL.read_text())
        except SQLAlchemyError:  # two workers creating it at once: the second look finds it
            if wait is None:
                raise
            time.sleep(wait)


def _insert(engine: Engine, letter: dict[str, Any]) -> None:
    create_table(engine)
    with engine.begin() as connection:
        connection.execute(text(
            "insert into dead_letter_tasks (task_id, task_name, args, attempt, error, failed_at)"
            " values (:task_id, :task_name, cast(:args as jsonb), :attempt, :error, :failed_at) on conflict (task_id) do nothing"),
            {**letter, "args": json.dumps(letter["args"])})


def record(engine_of, client: redis.Redis, *, task_id: str, task_name: str, args: list, attempt: int, error: str) -> None:
    """Saves a failed task. The database can be the reason of the failure, so there is a second place: Redis."""
    letter = {"task_id": task_id, "task_name": task_name, "args": args, "attempt": attempt,
              "error": re.sub(r"://[^@\s]+@", "://***@", error)[:1000],  # never a password
              "failed_at": datetime.now(timezone.utc).isoformat()}
    try:
        _insert(engine_of(), letter)
    except Exception:
        client.rpush(WAITING, json.dumps(letter))
        log.error("task_id=%s | The database didn't answer. The dead letter waits in Redis (%s)", task_id, WAITING)


def save_waiting(engine_of, client: redis.Redis) -> int:
    """Moves to the database the ones that wait in Redis. Called when a worker starts."""
    create_table(engine_of())  # so the table is there from the first start, also when nothing has failed
    saved = 0
    while (raw := client.lindex(WAITING, 0)) is not None:
        _insert(engine_of(), json.loads(raw))
        client.lpop(WAITING)
        saved += 1
    return saved


def latest(engine: Engine, limit: int = 20) -> list[dict[str, Any]]:
    """The last ones, newest first."""
    create_table(engine)
    with engine.connect() as connection:
        rows = connection.execute(text("select * from dead_letter_tasks order by failed_at desc limit :limit"), {"limit": limit})
        return [dict(row) for row in rows.mappings()]
