"""Telemetry: saves the events that arrive, and serves the technical report about them."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlmodel import Session

from auth.dependencies import get_current_user
from database import get_db, require_database
from telemetry import service
from telemetry.models import BatchStored, IncomingBatch, Report
from telemetry.report import get_report

router = APIRouter(prefix="/telemetry", tags=["telemetry"])


# Public: a failed login has no token yet, and navigator.sendBeacon can't send headers.
@router.post("/events", response_model=BatchStored, summary="Store a batch of events")
def receive_events(batch: IncomingBatch, session: Session = Depends(get_db)) -> BatchStored:
    return service.store_batch(session, batch.events)


@router.get("/report", response_model=Report, summary="Technical report of a period",
            dependencies=[Depends(get_current_user), Depends(require_database)])
def read_report(
    start_date: Annotated[datetime | None, Query(description="ISO 8601, included. By default, 7 days before the end")] = None,
    end_date: Annotated[datetime | None, Query(description="ISO 8601, not included. By default, now")] = None,
) -> dict:
    """The calculation is in telemetry/analysis.py. The same period is calculated once every 60 seconds."""
    try:
        return get_report(start_date, end_date)
    except ValueError as error:
        raise HTTPException(422, detail=str(error)) from error
