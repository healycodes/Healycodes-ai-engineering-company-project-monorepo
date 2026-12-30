"""The event envelope of docs/telemetry/telemetry-plan.md (section 5)."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StringConstraints

SCHEMA_VERSION = "1.0.0"

Uuid = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")]


class TelemetryEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")

    eventId: Uuid
    timestamp: AwareDatetime
    sessionId: Uuid | Literal["api-direct"]
    userId: Uuid | Literal["anonymous"]
    event_type: str = Field(pattern=r"^[a-z]+(_[a-z]+)+$", max_length=60, examples=["outbound_order_created"])
    schemaVersion: Literal["1.0.0"]
    requestId: Uuid
    properties: dict[str, Any]


class IncomingBatch(BaseModel):
    """The events are not checked here: one bad event would refuse the whole batch.

    telemetry/service.py checks them one by one with TelemetryEvent.
    """

    events: list[Any] = Field(max_length=200)


class BatchStored(BaseModel):
    received: int
    stored: int  # valid events, now in the table. One that was already there also counts
    rejected: int


class ReportPeriod(BaseModel):
    from_: str = Field(alias="from")
    to: str


class Report(BaseModel):
    period: ReportPeriod
    metrics: dict[str, list[dict[str, Any]]]
