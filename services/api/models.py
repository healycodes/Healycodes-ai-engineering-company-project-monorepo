"""Database tables (SQLModel) for the inventory, stored in Supabase.

Names and fields follow inventory/nexova-BRIEFING.md. Two rules to keep:

- Asset has no stock column. Stock is always entries minus exits.
- There is no user table. `user_uuid` holds the uuid of a TinyDB user.

The API never returns these classes. See schemas.py for what it returns.
"""

from datetime import datetime, timezone

from sqlalchemy import DDL, CheckConstraint, DateTime, event, text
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


# Supabase publishes new tables on a public web API. Row level security closes that door:
# only this backend, which owns the tables, can read or write them.
for _model in (Asset, AssetEntry, AssetExit):
    event.listen(
        _model.__table__,
        "after_create",
        DDL("ALTER TABLE %(fullname)s ENABLE ROW LEVEL SECURITY").execute_if(dialect="postgresql"),
    )
