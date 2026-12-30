"""Checks the events that arrive and saves the valid ones in Supabase (table telemetry_events).

Events are facts: they are only ever added. There is no code that changes or deletes one.
"""

from __future__ import annotations

import logging
import uuid
from datetime import timezone
from typing import Any

from pydantic import ValidationError
from sqlalchemy.dialects import postgresql, sqlite
from sqlmodel import Session

from database import get_engine, inventory_configured
from models import TelemetryRecord
from telemetry.contract import EVENTS
from telemetry.models import BatchStored, TelemetryEvent

log = logging.getLogger("uvicorn.error")  # uvicorn's own log, so the events show in the terminal


def _to_row(event: TelemetryEvent, source: str) -> dict[str, Any]:
    """One event as a row, as section 5 of the plan says. Raises ValueError if it breaks the contract."""
    rule = EVENTS.get(event.event_type)
    if rule is None:
        raise ValueError("event_type is not in the plan")
    rule.properties.model_validate(event.properties)
    if "\x00" in str(event.properties.get("source", "")):
        raise ValueError("source has a character that PostgreSQL can't store")
    try:
        timestamp = event.timestamp.astimezone(timezone.utc)
    except OverflowError as error:
        raise ValueError("timestamp is out of range") from error
    return {
        # The browser repeats a batch when it doesn't get the answer. Same id = same row.
        "id": uuid.UUID(event.eventId),
        "timestamp": timestamp,
        "service": source,
        "event_type": event.event_type,
        "level": rule.level,
        "value": event.properties[rule.value] if rule.value else None,
        "message": None,
        "tags": {
            **event.properties,
            "eventId": event.eventId,
            "sessionId": event.sessionId,
            "userId": event.userId,
            "requestId": event.requestId,
            "schemaVersion": event.schemaVersion,
        },
    }


def _reason(error: ValueError) -> str:
    """Where and why, without the value: a rejected event can contain anything."""
    if isinstance(error, ValidationError):
        first = error.errors(include_input=False, include_url=False, include_context=False)[0]
        # An unknown key is text from outside, so it is not logged either.
        field = "" if first["type"] == "extra_forbidden" else ".".join(str(part) for part in first["loc"])
        return f"{first['type']} {field}".strip()
    return str(error)


def _insert(session: Session, rows: list[dict[str, Any]]) -> None:
    """All the rows in one INSERT. A row that is already there is left as it is."""
    dialect = sqlite if session.get_bind().dialect.name == "sqlite" else postgresql
    session.execute(dialect.insert(TelemetryRecord).values(rows).on_conflict_do_nothing())
    session.commit()


def store_batch(session: Session, raw_events: list[Any]) -> BatchStored:
    """Save the valid events of a batch. An invalid one is counted and never stops the others."""
    rows: dict[uuid.UUID, dict[str, Any]] = {}
    reasons: list[str] = []
    for raw in raw_events:
        try:
            row = _to_row(TelemetryEvent.model_validate(raw), "backoffice")
            if row["id"] in rows:
                raise ValueError("eventId is repeated in the batch")
            rows[row["id"]] = row
        except ValueError as error:  # Pydantic's ValidationError is a ValueError
            reasons.append(_reason(error))
    if rows:
        _insert(session, list(rows.values()))
    log.info("telemetry: received %d, stored %d, rejected %d", len(raw_events), len(rows), len(reasons))
    if reasons:
        log.warning("telemetry: rejected because of: %s", "; ".join(sorted(set(reasons))))
    return BatchStored(received=len(raw_events), stored=len(rows), rejected=len(reasons))


def store_own(event: TelemetryEvent) -> None:
    """Save an event created by this API."""
    if not inventory_configured():
        log.warning("telemetry: %s was not stored, DATABASE_URL is not set", event.event_type)
        return
    with Session(get_engine()) as session:
        _insert(session, [_to_row(event, "api")])
