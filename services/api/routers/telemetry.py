"""Telemetry receiver. Checks the format and answers 200. Saving comes in the next project."""

from __future__ import annotations

from fastapi import APIRouter

from telemetry import service
from telemetry.models import BatchReceived, TelemetryBatch

router = APIRouter(prefix="/telemetry", tags=["telemetry"])


# Public: a failed login has no token yet, and navigator.sendBeacon can't send headers.
@router.post("/events", response_model=BatchReceived, summary="Receive a batch of events")
def receive_events(batch: TelemetryBatch) -> BatchReceived:
    return BatchReceived(received=service.receive(batch.events))
