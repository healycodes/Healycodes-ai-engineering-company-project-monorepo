"""What happens to the events that arrive. For now they are only written to the log.

The next project saves them in Supabase: replace the body of receive().
"""

from __future__ import annotations

import logging

from telemetry.models import TelemetryEvent

log = logging.getLogger("uvicorn.error")  # uvicorn's own log, so the events show in the terminal


def receive(events: list[TelemetryEvent], source: str = "backoffice") -> int:
    log.info("telemetry: %d event(s) from %s: %s", len(events), source,
             ", ".join(event.event_type for event in events))
    return len(events)
