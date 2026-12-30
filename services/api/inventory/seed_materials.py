"""Add the sample training material suggested by the telemetry BRIEFING (section 5).

    uv run seed-materials

It is a command, not part of the first start, because it is only sample data. Safe to run
many times: an asset whose SKU already exists is skipped, together with its orders.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlmodel import Session, select

from database import create_tables, get_engine, inventory_configured
from inventory.seed import seed_if_empty, seed_user
from models import Asset, AssetEntry, AssetExit

# name, sku, category, office, product_category, programme_id, minimum_stock
ASSETS = [
    ("B2B sales certification kit", "NXV-CRT-001", "training_materials", "Valencia", "certification", "b2b-sales", 10),
    ("B2B sales certification kit", "NXV-CRT-002", "training_materials", "Miami", "certification", "b2b-sales", 10),
    ("B2B sales workbook", "NXV-TRN-002", "training_materials", "Miami", "training_kit", "b2b-sales", 10),
    ("Basic leadership kit", "NXV-TRN-003", "training_materials", "Valencia", "training_kit", "basic-leadership", 10),
    ("Support onboarding manual", "NXV-ONB-001", "training_materials", "Valencia", "onboarding_equipment", "customer-support", 5),
    ("Access credential", "NXV-ONB-002", "hardware", "Miami", "onboarding_equipment", "customer-support", 5),
]

# sku, days ago, quantity, supplier, unit cost. The last one of NXV-CRT-001 costs 25% more.
ENTRIES = [
    ("NXV-CRT-001", 56, 40, "Imprenta Levante S.L.", 8.0),
    ("NXV-CRT-001", 35, 30, "Imprenta Levante S.L.", 8.0),
    ("NXV-CRT-001", 7, 20, "Imprenta Levante S.L.", 10.0),
    ("NXV-CRT-002", 52, 30, "Sunshine Print Miami", 9.5),
    ("NXV-CRT-002", 24, 20, "Sunshine Print Miami", 9.5),
    ("NXV-TRN-002", 49, 35, "Sunshine Print Miami", 6.0),
    ("NXV-TRN-002", 21, 25, "Sunshine Print Miami", 6.2),
    ("NXV-TRN-003", 47, 30, "Imprenta Levante S.L.", 12.0),
    ("NXV-TRN-003", 19, 20, "Imprenta Levante S.L.", 12.0),
    ("NXV-ONB-001", 44, 25, "Imprenta Levante S.L.", 4.0),
    ("NXV-ONB-002", 42, 20, "Office Depot Miami", 3.5),
    ("NXV-ONB-002", 14, 15, "Office Depot Miami", 3.5),
]

# sku, days ago, quantity, exit type, assigned to
EXITS = [
    ("NXV-CRT-001", 50, 25, "consumption", None),
    ("NXV-CRT-001", 28, 30, "consumption", None),
    ("NXV-CRT-002", 45, 18, "consumption", None),
    ("NXV-CRT-002", 17, 25, "consumption", None),
    ("NXV-TRN-002", 40, 20, "consumption", None),
    ("NXV-TRN-002", 12, 22, "consumption", None),
    ("NXV-TRN-003", 38, 15, "consumption", None),
    ("NXV-TRN-003", 10, 20, "consumption", None),
    ("NXV-ONB-001", 36, 10, "consumption", None),
    ("NXV-ONB-001", 9, 11, "consumption", None),
    ("NXV-ONB-002", 33, 1, "allocation", "EMP-0011"),
    ("NXV-ONB-002", 6, 1, "allocation", "EMP-0012"),
]


def seed_materials() -> int:
    """Returns how many assets were added."""
    seed_if_empty()  # the first six assets load only into an empty table, so they go first
    owner = seed_user()
    now = datetime.now(timezone.utc)
    with Session(get_engine()) as db:
        existing = set(db.exec(select(Asset.sku)))
        added = {
            sku: Asset(name=name, sku=sku, category=category, office=office, product_category=product_category,
                       programme_id=programme_id, minimum_stock=minimum_stock)
            for name, sku, category, office, product_category, programme_id, minimum_stock in ASSETS
            if sku not in existing
        }
        db.add_all(added.values())
        db.flush()  # gives each asset its id
        for sku, days, quantity, supplier, unit_cost in ENTRIES:
            if asset := added.get(sku):
                db.add(AssetEntry(asset_id=asset.id, quantity=quantity, supplier=supplier, unit_cost=unit_cost,
                                  office=asset.office, user_uuid=owner, created_at=now - timedelta(days=days)))
        for sku, days, quantity, exit_type, assigned_to in EXITS:
            if asset := added.get(sku):
                db.add(AssetExit(asset_id=asset.id, quantity=quantity, exit_type=exit_type, assigned_to=assigned_to,
                                 office=asset.office, user_uuid=owner, created_at=now - timedelta(days=days)))
        db.commit()
    return len(added)


def main() -> None:
    if not inventory_configured():
        raise SystemExit("DATABASE_URL is not set. Add it to services/api/.env")
    create_tables()
    added = seed_materials()
    print(f"Added {added} assets with their orders." if added else "The sample material was already there.")


if __name__ == "__main__":
    main()
