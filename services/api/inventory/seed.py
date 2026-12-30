"""Load the starting inventory from the BRIEFING into Supabase.

    uv run seed-inventory

Safe to run many times: it only adds data when there are no assets yet.
"""

from __future__ import annotations

import secrets
import uuid

from sqlmodel import Session, select

import users.service as user_service
from database import create_tables, get_engine, inventory_configured
from models import Asset, AssetEntry, AssetExit
from users.models import UserCreate, UserUpdate

# name, sku, category, office
ASSETS = [
    ('Laptop 14" Business', "NXV-IT-001", "hardware", "Valencia"),
    ('Laptop 14" Business', "NXV-IT-002", "hardware", "Miami"),
    ("Ergonomic mouse", "NXV-PER-001", "peripherals", "Valencia"),
    ("USB-C Hub", "NXV-PER-002", "peripherals", "Miami"),
    ("A4 paper ream", "NXV-OFF-001", "office_supplies", "Valencia"),
    ("Leadership training workbook", "NXV-TRN-001", "training_materials", "Valencia"),
]

# The fields added for telemetry: sku -> product_category, programme_id, minimum_stock.
# Paper is not training or onboarding material, so it has no category.
MATERIAL = {
    "NXV-IT-001": ("onboarding_equipment", "onboarding", 5),
    "NXV-IT-002": ("onboarding_equipment", "onboarding", 5),
    "NXV-PER-001": ("onboarding_equipment", "onboarding", 5),
    "NXV-PER-002": ("onboarding_equipment", "onboarding", 5),
    "NXV-OFF-001": (None, None, 20),
    "NXV-TRN-001": ("training_kit", "basic-leadership", 10),
}

# sku, quantity, supplier
ENTRIES = [
    ("NXV-IT-001", 10, "TechDistrib Valencia S.L."),
    ("NXV-IT-001", 5, "TechDistrib Valencia S.L."),
    ("NXV-PER-002", 20, "Office Depot Miami"),
    ("NXV-OFF-001", 50, "Papelería Turia S.L."),
]

# sku, quantity, exit_type, assigned_to
EXITS = [
    ("NXV-IT-001", 2, "allocation", "EMP-0001"),
    ("NXV-PER-002", 3, "allocation", "EMP-0002"),
    ("NXV-OFF-001", 8, "consumption", None),
]

SEED_EMAIL = "inventory-seed@nexova.dev"
# Fixed, so every copy of the project gives the seeded orders the same owner.
SEED_UUID = str(uuid.uuid5(uuid.NAMESPACE_DNS, SEED_EMAIL))


def seed_user() -> str:
    """The TinyDB user that owns the seeded orders. It is disabled, so nobody can log in with it."""
    if user_service.get_user_by_email(SEED_EMAIL) is None:
        user = user_service.create_user(
            UserCreate(email=SEED_EMAIL, password=secrets.token_urlsafe(32), name="Inventory seed"),
            user_uuid=SEED_UUID,
        )
        user_service.update_user(user.id, UserUpdate(is_active=False))
    return SEED_UUID


def seed_if_empty() -> bool:
    """Add the starting data. Returns False if there were already assets."""
    owner = seed_user()
    with Session(get_engine()) as db:
        if db.exec(select(Asset.id)).first() is not None:
            return False
        assets = {}
        for name, sku, category, office in ASSETS:
            product_category, programme_id, minimum_stock = MATERIAL[sku]
            assets[sku] = Asset(name=name, sku=sku, category=category, office=office, programme_id=programme_id,
                                product_category=product_category, minimum_stock=minimum_stock)
        db.add_all(assets.values())
        db.flush()  # gives each asset its id
        for sku, quantity, supplier in ENTRIES:
            asset = assets[sku]
            db.add(AssetEntry(asset_id=asset.id, quantity=quantity, supplier=supplier,
                              office=asset.office, user_uuid=owner))
        for sku, quantity, exit_type, assigned_to in EXITS:
            asset = assets[sku]
            db.add(AssetExit(asset_id=asset.id, quantity=quantity, exit_type=exit_type,
                             assigned_to=assigned_to, office=asset.office, user_uuid=owner))
        db.commit()  # all or nothing
    return True


def main() -> None:
    if not inventory_configured():
        raise SystemExit("DATABASE_URL is not set. Add it to services/api/.env")
    create_tables()
    print("Inventory seeded." if seed_if_empty() else "There were already assets. Nothing added.")


if __name__ == "__main__":
    main()
