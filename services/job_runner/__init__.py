r"""Status of the scheduled jobs, in the job_runs table.

    pending -> processing -> completed
                         \-> failed

`processing` is also the lock: a job can have only one run in that status. Every other way out of
`processing` releases it. This module doesn't know what a job does, and it doesn't use FastAPI.
"""

from __future__ import annotations

import re
import time
import uuid
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError, OperationalError, ProgrammingError

SCHEMA_SQL = Path(__file__).with_name("schema.sql")
MAX_ERROR = 500


def _table_exists(engine: Engine) -> bool:
    with engine.connect() as connection:
        return connection.execute(text("select to_regclass('job_runs')")).scalar() is not None


def create_table(engine: Engine) -> None:
    """Only does something the first time. Two copies can meet here: the one that loses waits for the other."""
    for _ in range(20):
        if _table_exists(engine):
            return
        try:
            with engine.begin() as connection:
                connection.exec_driver_sql(SCHEMA_SQL.read_text())
        except (IntegrityError, ProgrammingError, OperationalError):
            time.sleep(0.25)
    if not _table_exists(engine):
        raise RuntimeError("The job_runs table could not be created")


# ------------------------------------------------------------------ questions

def _exists(engine: Engine, where: str, **values: Any) -> bool:
    with engine.connect() as connection:
        return bool(connection.execute(text(f"select exists (select 1 from job_runs where {where})"), values).scalar())


def has_processing_lock(engine: Engine, job_name: str) -> bool:
    """Is this job running now, for any date?"""
    return _exists(engine, "job_name = :job_name and status = 'processing'", job_name=job_name)


def has_completed_for_date(engine: Engine, job_name: str, target_date: date) -> bool:
    """Was this job already done for this date?"""
    return _exists(engine, "job_name = :job_name and target_date = :target_date and status = 'completed'",
                   job_name=job_name, target_date=target_date)


def get_runs(engine: Engine, job_name: str, limit: int = 20) -> list[dict[str, Any]]:
    """The last runs, newest first."""
    with engine.connect() as connection:
        rows = connection.execute(text("select * from job_runs where job_name = :job_name order by created_at desc limit :limit"),
                                  {"job_name": job_name, "limit": limit}).mappings()
        return [dict(row) for row in rows]


# ------------------------------------------------------------------ changes

def create_run(engine: Engine, job_name: str, target_date: date) -> uuid.UUID:
    """A new run, `pending`. Nothing has been done yet."""
    with engine.begin() as connection:
        return connection.execute(text(
            "insert into job_runs (job_name, target_date) values (:job_name, :target_date) returning id"),
            {"job_name": job_name, "target_date": target_date}).scalar_one()


def start_run(engine: Engine, run_id: uuid.UUID) -> bool:
    """`pending` -> `processing`, which takes the lock. False if another run has it."""
    try:
        with engine.begin() as connection:
            changed = connection.execute(text(
                "update job_runs set status = 'processing', started_at = now() where id = :id and status = 'pending'"),
                {"id": run_id}).rowcount
    except IntegrityError:
        return False
    return changed == 1


def discard_run(engine: Engine, run_id: uuid.UUID) -> None:
    """For a copy that lost the race: it did no work, so it leaves no record."""
    with engine.begin() as connection:
        connection.execute(text("delete from job_runs where id = :id and status in ('pending', 'processing')"), {"id": run_id})


def complete_run(engine: Engine, run_id: uuid.UUID) -> None:
    _finish(engine, run_id, "completed", None)


def fail_run(engine: Engine, run_id: uuid.UUID, error: str) -> None:
    """Tries for about 15 seconds: the reason of the failure can be a short cut of the same database."""
    for wait in (1, 4, 10, None):
        try:
            return _finish(engine, run_id, "failed", _safe(error))
        except OperationalError:
            if wait is None:
                raise
            time.sleep(wait)


def _finish(engine: Engine, run_id: uuid.UUID, status: str, error: str | None) -> None:
    with engine.begin() as connection:
        connection.execute(text(
            "update job_runs set status = :status, finished_at = now(), error_message = :error"
            " where id = :id and status in ('pending', 'processing')"), {"id": run_id, "status": status, "error": error})


def fail_zombies(engine: Engine, job_name: str, older_than: timedelta) -> int:
    """Close the runs whose process can't exist any more (a power cut, a kill -9). Returns how many.

    `older_than` must be longer than the job can take, so a run that is only slow is never closed.
    """
    with engine.begin() as connection:
        return connection.execute(text(
            "update job_runs set status = 'failed', finished_at = now(),"
            " error_message = 'The process ended without saying so. Closed by a later run'"
            " where job_name = :job_name and status = 'processing' and started_at < now() - :age"),
            {"job_name": job_name, "age": older_than}).rowcount


def _safe(error: str) -> str:
    """The message is kept to audit the run, but never a password that it could contain."""
    return re.sub(r"://[^@\s]+@", "://***@", error)[:MAX_ERROR]
