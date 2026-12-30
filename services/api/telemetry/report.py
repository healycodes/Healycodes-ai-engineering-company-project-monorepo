"""Puts the metrics of telemetry/analysis.py together, and keeps the result for 60 seconds."""

from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone
from threading import Lock
from typing import Any

from telemetry import analysis

TTL_SECONDS = 60
DEFAULT_PERIOD = timedelta(days=7)

Period = tuple[datetime | None, datetime | None]

_cache: dict[Period, tuple[float, dict[str, Any]]] = {}  # period asked for -> (when it expires, report)
_lock = Lock()  # two requests at once must not calculate the same report twice


def _utc(value: datetime | None) -> datetime | None:
    """A date without a time zone is read as UTC."""
    if value is None:
        return None
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def _resolve(asked: Period) -> tuple[datetime, datetime]:
    end = asked[1] or datetime.now(timezone.utc)
    start = asked[0] or end - DEFAULT_PERIOD
    if start >= end:
        raise ValueError("start_date must be before end_date.")
    return start, end


def _build(start: datetime, end: datetime) -> dict[str, Any]:
    return {
        "period": {"from": start.isoformat(), "to": end.isoformat()},
        "metrics": {
            "events_per_day": analysis.events_per_day(start, end),
            "error_rate_by_type": analysis.error_rate_by_type(start, end),
            "api_latency_per_day": analysis.api_latency_per_day(start, end),
            "auth_failure_rate": analysis.auth_failure_rate(start, end),
        },
    }


def get_report(start_date: datetime | None = None, end_date: datetime | None = None) -> dict[str, Any]:
    """The report of a period, by default the last 7 days. Raises ValueError if the period makes no sense."""
    try:
        # The key is what was asked for, not the resolved dates: "the last 7 days" moves
        # every microsecond, so it would never be found in the cache.
        asked = (_utc(start_date), _utc(end_date))
        with _lock:
            now = time.monotonic()
            for key in [key for key, (expires, _) in _cache.items() if expires <= now]:
                del _cache[key]
            if asked not in _cache:
                report = _build(*_resolve(asked))
                _cache[asked] = (time.monotonic() + TTL_SECONDS, report)
            return _cache[asked][1]
    except OverflowError as error:
        raise ValueError("The dates are out of range.") from error


def clear_cache() -> None:
    _cache.clear()
