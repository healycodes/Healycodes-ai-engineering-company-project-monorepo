"""Execution log (reporting.pipeline_runs): which weeks each run covers, and how it went.

Without Prefect, so the API can read the log and start a run without loading it.
"""

from __future__ import annotations

import json
import uuid
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Connection
from sqlalchemy.exc import IntegrityError

from pipelines.db import get_engine

PIPELINE = "weekly_office_program_performance"
WINDOW_WEEKS = 4
DEAD_AFTER = timedelta(minutes=30)
WEEK = timedelta(days=7)

SCHEMA_SQL = Path(__file__).with_name("schema.sql")


class AlreadyRunning(Exception):
    """Another run is in progress."""

    def __init__(self, run_id: uuid.UUID | None):
        super().__init__(f"Another run is in progress: {run_id}")
        self.run_id = run_id


class RunLost(Exception):
    """This run was closed by another one, because it took too long. It must not write anything."""


# ------------------------------------------------------------------ weeks

def current_week(today: date | None = None) -> date:
    """The Monday of this week, in UTC. The weeks before it are closed."""
    today = today or datetime.now(timezone.utc).date()
    return today - timedelta(days=today.weekday())


def check_week(week_start: date) -> None:
    if week_start.weekday() != 0:
        raise ValueError("week_start must be a Monday.")
    if week_start >= current_week():
        raise ValueError("That week isn't closed yet. The report only has complete weeks.")


def tables_exist(connection: Connection) -> bool:
    return connection.execute(text("select to_regclass('reporting.pipeline_runs')")).scalar() is not None


def default_window(weeks: int = WINDOW_WEEKS) -> tuple[date, date]:
    """The last closed weeks. Longer if the pipeline was stopped, so no week is left out."""
    end = current_week()
    start = end - weeks * WEEK
    with get_engine().connect() as connection:
        done_until = tables_exist(connection) and connection.execute(text(
            "select max(window_end) from reporting.pipeline_runs"
            " where pipeline = :pipeline and status = 'completed' and trigger <> 'backfill'"), {"pipeline": PIPELINE}).scalar()
    return min(start, done_until or start), end


# ------------------------------------------------------------------ life of a run

def create_tables() -> None:
    with get_engine().connect() as connection:
        ready = tables_exist(connection)
    if not ready:
        with get_engine().begin() as connection:
            connection.exec_driver_sql(SCHEMA_SQL.read_text())


def open_run(run_id: uuid.UUID, trigger: str, window: tuple[date, date], triggered_by: str | None = None) -> None:
    """Write the run in the log. Raises AlreadyRunning if there is another one in progress."""
    create_tables()
    in_progress = text("select run_id from reporting.pipeline_runs where pipeline = :pipeline and status = 'running'")
    try:
        with get_engine().begin() as connection:
            connection.execute(text(
                "update reporting.pipeline_runs set status = 'failed', finished_at = now(),"
                " error = 'No answer for 30 minutes. Closed by the next run'"
                " where pipeline = :pipeline and status = 'running' and started_at < now() - :limit"),
                {"pipeline": PIPELINE, "limit": DEAD_AFTER})
            connection.execute(text(
                "insert into reporting.pipeline_runs"
                " (run_id, pipeline, trigger, triggered_by, status, phase, window_start, window_end)"
                " values (:run_id, :pipeline, :trigger, :triggered_by, 'running', 'starting', :start, :end)"),
                {"run_id": run_id, "pipeline": PIPELINE, "trigger": trigger, "triggered_by": triggered_by,
                 "start": window[0], "end": window[1]})
    except IntegrityError as error:
        with get_engine().connect() as connection:
            other = connection.execute(in_progress, {"pipeline": PIPELINE}).scalar()
        # A retry can find its own row, when only the answer of the first try was lost.
        if other != run_id:
            raise AlreadyRunning(other) from error


def set_phase(run_id: uuid.UUID, phase: str) -> None:
    _update(run_id, "phase = :phase", phase=phase)


def close_run(run_id: uuid.UUID, *, events_read: int, events_rejected: int, orders_expected: int | None,
              warnings: list[str]) -> None:
    _update(run_id, "status = 'completed', phase = 'done', finished_at = now(), events_read = :events_read,"
            " events_rejected = :events_rejected, orders_expected = :orders_expected, warnings = cast(:warnings as jsonb)",
            events_read=events_read, events_rejected=events_rejected, orders_expected=orders_expected,
            warnings=json.dumps(warnings))


def fail_run(run_id: uuid.UUID, error: str) -> None:
    """The phase stays as it was: it says where the run stopped."""
    _update(run_id, "status = 'failed', finished_at = now(), error = :error", error=error)


def _update(run_id: uuid.UUID, changes: str, **values: Any) -> None:
    # Only a running run: one that was already closed keeps what it says.
    with get_engine().begin() as connection:
        connection.execute(text(f"update reporting.pipeline_runs set {changes} where run_id = :run_id and status = 'running'"),
                           {"run_id": run_id, **values})


# ------------------------------------------------------------------ for the API

def request_run(week_start: date | None = None, triggered_by: str | None = None) -> uuid.UUID:
    """Open a run asked for by a person. A week_start calculates only that week again."""
    if week_start:
        check_week(week_start)
    window = (week_start, week_start + WEEK) if week_start else default_window()
    run_id = uuid.uuid4()
    open_run(run_id, "backfill" if week_start else "manual", window, triggered_by)
    return run_id


def run_to_continue(run_id: uuid.UUID) -> uuid.UUID | None:
    """For a queue, that can deliver the same request more than once. None if it is already done.

    A run that failed keeps its record: the new attempt is a new run, for the same weeks.
    """
    with get_engine().connect() as connection:
        asked = connection.execute(text(
            "select status, trigger, triggered_by, window_start, window_end, started_at from reporting.pipeline_runs"
            " where run_id = :run_id"), {"run_id": run_id}).mappings().one()
        done_since = connection.execute(text(
            "select exists (select 1 from reporting.pipeline_runs where pipeline = :pipeline and status = 'completed'"
            " and window_start = :start and window_end = :end and started_at >= :since)"),
            {"pipeline": PIPELINE, "start": asked["window_start"], "end": asked["window_end"], "since": asked["started_at"]}).scalar()
    if done_since:
        return None
    if asked["status"] == "running":
        return run_id
    again = uuid.uuid4()
    open_run(again, asked["trigger"], (asked["window_start"], asked["window_end"]), asked["triggered_by"])
    return again


def get_latest_run() -> dict[str, Any] | None:
    """The last run that started, or None if there has never been one."""
    with get_engine().connect() as connection:
        if not tables_exist(connection):
            return None
        row = connection.execute(text(
            "select * from reporting.pipeline_runs where pipeline = :pipeline order by started_at desc limit 1"),
            {"pipeline": PIPELINE}).mappings().first()
    return dict(row) if row else None


def get_window(run_id: uuid.UUID) -> tuple[date, date]:
    with get_engine().connect() as connection:
        return tuple(connection.execute(text(
            "select window_start, window_end from reporting.pipeline_runs where run_id = :run_id"), {"run_id": run_id}).one())
