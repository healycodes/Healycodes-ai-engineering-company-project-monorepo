"""Telemetry receiver: saves the valid events of a batch and counts the rest."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlmodel import Session

from database import get_db
from telemetry import service
from telemetry.models import BatchStored, IncomingBatch

router = APIRouter(prefix="/telemetry", tags=["telemetry"])


# Public: a failed login has no token yet, and navigator.sendBeacon can't send headers.
@router.post("/events", response_model=BatchStored, summary="Store a batch of events")
def receive_events(batch: IncomingBatch, session: Session = Depends(get_db)) -> BatchStored:
    return service.store_batch(session, batch.events)
