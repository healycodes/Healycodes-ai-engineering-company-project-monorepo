"""Endpoints of the business reports.

They only check permissions and shape the answer. What they serve is made in data/pipelines/.
"""

from __future__ import annotations

import sys
import uuid
from datetime import date, datetime
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.exc import OperationalError

import task_queue
from auth.dependencies import get_current_user
from database import require_database
from users.models import Role, User

DATA = Path(__file__).resolve().parents[3] / "data"
if str(DATA) not in sys.path:
    sys.path.append(str(DATA))  # `pipelines` and `process`

from pipelines import queries, runs  # noqa: E402

router = APIRouter(prefix="/reporting", tags=["reporting"], dependencies=[Depends(require_database)])


class Entry(BaseModel):
    office: str
    programme_id: str
    total_material_cost: float
    kits_delivered_count: int
    shortage_events_count: int
    cost_variance_events_count: int
    currency: str


class WeeklyPerformance(BaseModel):
    week_start: date
    entries: list[Entry]


class PipelineRun(BaseModel):
    run_id: uuid.UUID
    trigger: str
    status: str
    phase: str
    window_start: date
    window_end: date
    started_at: datetime
    finished_at: datetime | None
    events_read: int | None
    events_rejected: int | None
    orders_expected: int | None
    rows_written: int | None
    changed_rows: list[dict[str, Any]]
    warnings: list[str]
    error: str | None


class RunRequest(BaseModel):
    week_start: date | None = None  # empty = the last closed weeks


class RunStarted(BaseModel):
    task_id: str  # for GET /tasks/{task_id}
    run_id: uuid.UUID
    status: str


def require_manager(current: User = Depends(get_current_user)) -> User:
    if current.role not in (Role.ADMIN, Role.MANAGER):
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Only managers and admins can start the pipeline.")
    return current


def _ask(function, *args):
    """Calls data/pipelines, and says plainly when Supabase can't be reached."""
    try:
        return function(*args)
    except OperationalError as error:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE,
                            detail="The reports are not available right now. Please try again in a moment.") from error


@router.get("/weekly-office-program-performance", response_model=WeeklyPerformance,
            summary="KPIs of a week, by office and programme", dependencies=[Depends(get_current_user)])
def weekly_office_program_performance(week_start: date | None = None) -> dict:
    """By default, the most recent week calculated. A week without activity has no entries."""
    if week_start and week_start.weekday() != 0:
        raise HTTPException(422, detail="week_start must be a Monday.")
    report = _ask(queries.get_weekly_performance, week_start)
    if report is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="That week has not been calculated yet." if week_start
                            else "There is no report yet. The pipeline has never finished a run.")
    return report


@router.get("/pipeline-runs/latest", response_model=PipelineRun,
            summary="Status of the last run", dependencies=[Depends(get_current_user)])
def latest_pipeline_run() -> dict:
    run = _ask(runs.get_latest_run)
    if run is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="The pipeline has never run.")
    return run


@router.post("/pipeline-runs", response_model=RunStarted, status_code=status.HTTP_202_ACCEPTED, summary="Start a run")
def start_pipeline_run(body: RunRequest | None = None, current: User = Depends(require_manager)) -> RunStarted:
    """Answers at once: a worker does the work. Follow it with GET /tasks/{task_id}."""
    try:
        run_id = _ask(runs.request_run, body.week_start if body else None, current.uuid)
    except ValueError as error:
        raise HTTPException(422, detail=str(error)) from error
    except runs.AlreadyRunning as error:
        raise HTTPException(status.HTTP_409_CONFLICT, detail=f"{error}.") from error
    try:
        task_id = task_queue.enqueue("pipeline.run_weekly_performance", str(run_id))
    except task_queue.QueueUnavailable as error:
        runs.fail_run(run_id, "The task queue was not available")
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(error)) from error
    return RunStarted(task_id=task_id, run_id=run_id, status="pending")
