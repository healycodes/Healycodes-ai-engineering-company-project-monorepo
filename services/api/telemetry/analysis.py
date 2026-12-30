"""Technical report on the stored telemetry events: how the system behaves, not how the business does.

One function per question. Each one follows the same steps:

    load (SQL) -> refine (Pandas) -> convert types -> group -> aggregate

They all take the period from the caller: start is included, end is not, both in UTC.
They only read, so the same period always gives the same answer. Days are UTC days.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

import pandas as pd
from sqlalchemy.orm import InstrumentedAttribute
from sqlmodel import select

from database import get_engine
from models import TelemetryRecord
from telemetry.contract import EVENTS

ALL_TYPES = list(EVENTS)
ERROR_TYPES = [name for name, rule in EVENTS.items() if rule.level == "error"]
SLOW_MS = 1_000  # same limit as lib/telemetry.ts, which records every call above it

Records = list[dict[str, Any]]


def _load(start_date: datetime, end_date: datetime, event_types: list[str],
          *columns: InstrumentedAttribute) -> pd.DataFrame:
    """Only the rows and columns that the metric needs. The database does the filtering."""
    query = (
        select(TelemetryRecord.timestamp, *columns)
        .where(TelemetryRecord.event_type.in_(event_types))
        .where(TelemetryRecord.timestamp >= start_date, TelemetryRecord.timestamp < end_date)
    )
    with get_engine().connect() as connection:
        return pd.read_sql_query(query, connection)


def _with_date(df: pd.DataFrame) -> pd.DataFrame:
    """Real dates before any groupby: grouping text or mixed time zones gives wrong days, silently."""
    timestamp = pd.to_datetime(df["timestamp"], utc=True)
    return df.assign(timestamp=timestamp, date=timestamp.dt.strftime("%Y-%m-%d"))


def events_per_day(start_date: datetime, end_date: datetime) -> Records:
    """Which events occur, and how often? A sudden drop means that something stopped reporting."""
    df = _load(start_date, end_date, ALL_TYPES, TelemetryRecord.event_type)
    if df.empty:
        return []
    df = _with_date(df)
    counts = df.groupby(["date", "event_type"])["timestamp"].count()
    return counts.rename("count").reset_index().to_dict(orient="records")


def error_rate_by_type(start_date: datetime, end_date: datetime) -> Records:
    """What share of each day's events are errors, and of which type?

    One row per day and error type, also when there were none: 0 is an answer too.
    """
    df = _load(start_date, end_date, ALL_TYPES, TelemetryRecord.event_type, TelemetryRecord.level)
    if df.empty:
        return []
    df = _with_date(df)
    df["is_error"] = df["level"] == "error"
    total = df.groupby("date")["is_error"].count().rename("total_events")
    errors = df[df["is_error"]].groupby(["date", "event_type"])["is_error"].sum().rename("errors")
    every_row = pd.MultiIndex.from_product([total.index, ERROR_TYPES], names=["date", "event_type"])
    result = errors.reindex(every_row, fill_value=0).astype(int).reset_index().join(total, on="date")
    result["error_rate"] = (result["errors"] / result["total_events"]).round(4)
    return result.to_dict(orient="records")


def api_latency_per_day(start_date: datetime, end_date: datetime) -> Records:
    """How long does each API endpoint take to answer, and is it getting slower?

    The backoffice records every slow call but only 1 in 10 of the rest, so a plain average
    would make the API look slower than it is. Each row counts as 1 / sample_rate calls.
    """
    df = _load(start_date, end_date, ["api_latency_recorded"], TelemetryRecord.value, TelemetryRecord.tags)
    if df.empty:
        return []
    tags = df["tags"].str
    df["duration_ms"] = pd.to_numeric(df["value"], errors="coerce").astype(float)
    df["endpoint"], df["method"] = tags.get("endpoint"), tags.get("method")
    df["sample_rate"] = pd.to_numeric(tags.get("sample_rate"), errors="coerce")
    df = df.dropna(subset=["endpoint", "method", "duration_ms", "sample_rate"])
    df = df[df["sample_rate"] > 0]
    if df.empty:
        return []
    df = _with_date(df)

    keys = ["date", "endpoint", "method"]
    df["calls"] = 1 / df["sample_rate"]
    df["total_ms"] = df["duration_ms"] * df["calls"]
    df["slow_calls"] = df["calls"].where(df["duration_ms"] >= SLOW_MS, 0)
    result = df.groupby(keys).agg(
        samples=("duration_ms", "count"), calls=("calls", "sum"), total_ms=("total_ms", "sum"),
        slow_calls=("slow_calls", "sum"), max_ms=("duration_ms", "max"),
    )
    # p95: the first duration that covers 95% of the calls, from fastest to slowest.
    df = df.sort_values([*keys, "duration_ms"])
    covered = df.groupby(keys)["calls"].cumsum() / df.groupby(keys)["calls"].transform("sum")
    result["p95_ms"] = df[covered >= 0.95 - 1e-9].groupby(keys)["duration_ms"].min()

    result["avg_ms"] = (result["total_ms"] / result["calls"]).round(1)
    result["slow_share"] = (result["slow_calls"] / result["calls"]).round(4)
    result["estimated_calls"] = result["calls"].round().astype(int)
    columns = ["samples", "estimated_calls", "avg_ms", "p95_ms", "max_ms", "slow_share"]
    return result[columns].reset_index().to_dict(orient="records")


def auth_failure_rate(start_date: datetime, end_date: datetime) -> Records:
    """What share of the logins fail each day? A jump means an attack or a broken login."""
    df = _load(start_date, end_date, ["user_login_failed", "user_login_succeeded"], TelemetryRecord.event_type)
    if df.empty:
        return []
    df = _with_date(df)
    df["failed"] = df["event_type"] == "user_login_failed"
    result = df.groupby("date").agg(attempts=("failed", "count"), failed=("failed", "sum"), failure_rate=("failed", "mean"))
    return result.round({"failure_rate": 4}).reset_index().to_dict(orient="records")
