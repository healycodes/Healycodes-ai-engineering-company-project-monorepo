"""Database tables (SQLModel) stored in Supabase: the inventory, the telemetry events and the RFP tickets.

Names and fields follow inventory/nexova-BRIEFING.md. Two rules to keep:

- Asset has no stock column. Stock is always entries minus exits.
- There is no user table. `user_uuid` holds the uuid of a TinyDB user.

The API never returns these classes. See schemas.py for what it returns.
"""

import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any

from sqlalchemy import DDL, JSON, CheckConstraint, Column, DateTime, Index, Numeric, Text, Uuid, event, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlmodel import Field, SQLModel


def _now() -> datetime:
    return datetime.now(timezone.utc)


class Asset(SQLModel, table=True):
    __tablename__ = "asset"

    id: int | None = Field(default=None, primary_key=True)
    name: str
    sku: str = Field(unique=True, index=True)
    category: str
    office: str = Field(index=True)
    # Added for telemetry (telemetry/nexova-BRIEFING.md). Empty = not training or onboarding material.
    product_category: str | None = None
    programme_id: str | None = None
    minimum_stock: int = Field(default=5, sa_column_kwargs={"server_default": text("5")})


class AssetEntry(SQLModel, table=True):
    """A delivery received. Adds stock."""

    __tablename__ = "asset_entry"
    __table_args__ = (CheckConstraint("quantity > 0", name="asset_entry_quantity_positive"),)

    id: int | None = Field(default=None, primary_key=True)
    asset_id: int = Field(foreign_key="asset.id", index=True)
    quantity: int
    supplier: str
    unit_cost: float | None = None  # in the currency of the office
    office: str
    created_at: datetime = Field(default_factory=_now, sa_type=DateTime(timezone=True))
    user_uuid: str


class AssetExit(SQLModel, table=True):
    """Units given to an employee or consumed. Removes stock."""

    __tablename__ = "asset_exit"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="asset_exit_quantity_positive"),
        CheckConstraint(
            "(exit_type = 'allocation' AND assigned_to IS NOT NULL)"
            " OR (exit_type = 'consumption' AND assigned_to IS NULL)",
            name="asset_exit_assigned_to_matches_type",
        ),
    )

    id: int | None = Field(default=None, primary_key=True)
    asset_id: int = Field(foreign_key="asset.id", index=True)
    quantity: int
    exit_type: str
    assigned_to: str | None = None
    office: str
    created_at: datetime = Field(default_factory=_now, sa_type=DateTime(timezone=True))
    user_uuid: str


class TelemetryRecord(SQLModel, table=True):
    """One telemetry event (docs/telemetry/telemetry-plan.md, section 5). Only ever added."""

    __tablename__ = "telemetry_events"
    __table_args__ = (
        Index("ix_telemetry_events_timestamp", "timestamp"),
        Index("ix_telemetry_events_event_type", "event_type"),
        Index("ix_telemetry_events_tags", "tags", postgresql_using="gin"),
    )

    id: uuid.UUID = Field(sa_column=Column(Uuid, primary_key=True, server_default=text("(gen_random_uuid())")))
    timestamp: datetime = Field(sa_column=Column(DateTime(timezone=True), nullable=False))
    service: str = Field(sa_column=Column(Text, nullable=False))
    event_type: str = Field(sa_column=Column(Text, nullable=False))
    level: str = Field(sa_column=Column(Text, nullable=False, server_default=text("'info'")))
    value: Decimal | None = Field(default=None, sa_column=Column(Numeric))
    message: str | None = Field(default=None, sa_column=Column(Text))
    tags: dict[str, Any] = Field(
        sa_column=Column(JSON().with_variant(JSONB, "postgresql"), nullable=False, server_default=text("'{}'")))


class Rfp(SQLModel, table=True):
    """A proposal request from a client: what its document says."""

    __tablename__ = "rfp"

    id: int | None = Field(default=None, primary_key=True)
    client_name: str
    client_hq: str
    services_requested: list[str] = Field(sa_column=Column(JSON().with_variant(JSONB, "postgresql"), nullable=False))
    scope: str | None = None
    deadline: date | None = None
    budget_range: str | None = None
    departments_needed: list[str] = Field(sa_column=Column(JSON().with_variant(JSONB, "postgresql"), nullable=False))


class RfpTicket(SQLModel, table=True):
    """The work on one proposal request. It starts as `analyzing`."""

    __tablename__ = "rfp_ticket"

    id: int | None = Field(default=None, primary_key=True)
    rfp_id: int = Field(foreign_key="rfp.id", unique=True)
    status: str = "analyzing"
    raw_pdf_path: str | None = None
    created_at: datetime = Field(default_factory=_now, sa_type=DateTime(timezone=True))
    updated_at: datetime = Field(default_factory=_now, sa_type=DateTime(timezone=True))


# Supabase publishes new tables on a public web API. Row level security closes that door:
# only this backend, which owns the tables, can read or write them.
for _model in (Asset, AssetEntry, AssetExit, TelemetryRecord, Rfp, RfpTicket):
    event.listen(
        _model.__table__,
        "after_create",
        DDL("ALTER TABLE %(fullname)s ENABLE ROW LEVEL SECURITY").execute_if(dialect="postgresql"),
    )
