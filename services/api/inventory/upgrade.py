"""Add the telemetry columns to inventory tables created before they existed.

create_all() creates missing tables but never changes an existing one. This only adds
columns: no row is deleted and no other value is touched. Safe to run on every start.
"""

from __future__ import annotations

from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine

NEW_COLUMNS = {
    "asset": {
        "product_category": "VARCHAR",
        "programme_id": "VARCHAR",
        "minimum_stock": "INTEGER NOT NULL DEFAULT 5",
    },
    "asset_entry": {"unit_cost": "DOUBLE PRECISION"},
}


def add_missing_columns(engine: Engine) -> list[str]:
    """Returns the columns added, as table.column."""
    # Read first, change after: most starts have nothing to do.
    existing = {table: {c["name"] for c in inspect(engine).get_columns(table)} for table in NEW_COLUMNS}
    missing = [(table, name, kind) for table, columns in NEW_COLUMNS.items()
               for name, kind in columns.items() if name not in existing[table]]
    if not missing:
        return []
    # IF NOT EXISTS: two servers can start at the same time.
    guard = "IF NOT EXISTS " if engine.dialect.name == "postgresql" else ""
    with engine.begin() as conn:
        for table, name, kind in missing:
            conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {guard}{name} {kind}"))
        if ("asset", "product_category", "VARCHAR") in missing:
            from inventory.seed import MATERIAL

            for sku, (product_category, programme_id, minimum_stock) in MATERIAL.items():
                conn.execute(
                    text("UPDATE asset SET product_category = :c, programme_id = :p, minimum_stock = :m WHERE sku = :sku"),
                    {"c": product_category, "p": programme_id, "m": minimum_stock, "sku": sku},
                )
    return [f"{table}.{name}" for table, name, _ in missing]
