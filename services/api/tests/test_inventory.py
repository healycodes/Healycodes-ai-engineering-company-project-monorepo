"""Inventory: stock rules, traceability and access.

Runs on a temporary SQLite file. To run it on PostgreSQL, like Supabase, use a
throwaway local database (its inventory tables are deleted):

    TEST_DATABASE_URL=postgresql://postgres:local@localhost:5432/postgres uv run pytest tests/test_inventory.py
"""

import os
from concurrent.futures import ThreadPoolExecutor

import pytest
from sqlalchemy import event, inspect, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, SQLModel

from conftest import register_and_login

TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL", "")
ON_POSTGRES = TEST_DATABASE_URL.startswith("postgresql")


@pytest.fixture
def api(tmp_path, monkeypatch):
    """The API with an empty TinyDB and a freshly seeded inventory."""
    import database
    import models  # noqa: F401
    from fastapi.testclient import TestClient
    from main import app

    if TEST_DATABASE_URL and make_url(TEST_DATABASE_URL).host not in ("localhost", "127.0.0.1"):
        pytest.exit("TEST_DATABASE_URL must be a local database: these tests delete its tables.")

    monkeypatch.setenv("AUTH_DB_PATH", str(tmp_path / "auth.json"))
    monkeypatch.setenv("SUPPLIERS_DB_PATH", str(tmp_path / "suppliers.json"))
    monkeypatch.setenv("SEED_ON_STARTUP", "true")
    monkeypatch.setenv("DATABASE_URL", TEST_DATABASE_URL or f"sqlite:///{tmp_path / 'inventory.db'}")
    database.close_db()
    database.get_engine.cache_clear()
    engine = database.get_engine()
    if not ON_POSTGRES:
        event.listen(engine, "connect", lambda conn, _: conn.execute("PRAGMA foreign_keys=ON"))
    SQLModel.metadata.drop_all(engine)
    with TestClient(app) as client:
        yield client
    engine.dispose()
    database.get_engine.cache_clear()
    database.close_db()


@pytest.fixture
def headers(api):
    return register_and_login(api)


def stock(api, sku):
    return next(a["current_stock"] for a in api.get("/inventory/products").json() if a["sku"] == sku)


def asset_id(api, sku):
    return next(a["id"] for a in api.get("/inventory/products").json() if a["sku"] == sku)


def new_asset(api, headers, sku="NXV-TEST-001"):
    body = {"name": "Test monitor", "sku": sku, "category": "hardware", "office": "Miami"}
    res = api.post("/inventory/products", json=body, headers=headers)
    assert res.status_code == 201, res.text
    return res.json()


def inbound(api, headers, asset, quantity, **extra):
    body = {"asset_id": asset, "quantity": quantity, "supplier": "Office Depot Miami", "office": "Miami", **extra}
    return api.post("/inventory/orders/inbound", json=body, headers=headers)


def outbound(api, headers, asset, quantity, **extra):
    body = {"asset_id": asset, "quantity": quantity, "exit_type": "consumption", "office": "Miami", **extra}
    return api.post("/inventory/orders/outbound", json=body, headers=headers)


# ----------------------------------------------------------------- seed and stock

def test_seeded_stock_is_entries_minus_exits(api):
    products = api.get("/inventory/products").json()
    assert {p["sku"]: p["current_stock"] for p in products} == {
        "NXV-IT-001": 13, "NXV-IT-002": 0, "NXV-PER-001": 0,
        "NXV-PER-002": 17, "NXV-OFF-001": 42, "NXV-TRN-001": 0,
    }
    assert set(products[0]) == {"id", "name", "sku", "category", "office", "current_stock",
                                "product_category", "programme_id", "minimum_stock"}


def test_seed_runs_only_once(api):
    from inventory.seed import seed_if_empty

    assert seed_if_empty() is False
    assert len(api.get("/inventory/products").json()) == 6


def test_new_asset_starts_at_zero_and_orders_change_it(api, headers):
    asset = new_asset(api, headers)
    assert asset["current_stock"] == 0
    assert inbound(api, headers, asset["id"], 10).status_code == 201
    assert inbound(api, headers, asset["id"], 5).status_code == 201
    assert outbound(api, headers, asset["id"], 4).status_code == 201
    assert api.get(f"/inventory/products/{asset['id']}").json()["current_stock"] == 11


def test_stock_is_not_a_column(api):
    import database

    columns = {c["name"] for c in inspect(database.get_engine()).get_columns("asset")}
    assert columns == {"id", "name", "sku", "category", "office", "product_category", "programme_id", "minimum_stock"}


def test_stock_cannot_be_sent_or_edited(api, headers):
    body = {"name": "X", "sku": "X-1", "category": "hardware", "office": "Miami", "current_stock": 99}
    assert api.post("/inventory/products", json=body, headers=headers).status_code == 422
    first = asset_id(api, "NXV-IT-001")
    for method in ("put", "patch"):
        res = getattr(api, method)(f"/inventory/products/{first}", json={"current_stock": 99}, headers=headers)
        assert res.status_code == 405


# ----------------------------------------------------------------- outbound rules

def test_exit_over_stock_is_rejected_and_not_saved(api, headers):
    laptop = asset_id(api, "NXV-IT-001")
    before = len(api.get("/inventory/orders", headers=headers).json())
    res = outbound(api, headers, laptop, 14, exit_type="allocation", assigned_to="EMP-0009")
    assert res.status_code == 400
    assert res.json()["detail"] == (
        "Insufficient stock for asset 'Laptop 14\" Business'. Available: 13, requested: 14."
    )
    assert stock(api, "NXV-IT-001") == 13
    assert len(api.get("/inventory/orders", headers=headers).json()) == before


def test_exit_can_use_all_the_stock(api, headers):
    assert outbound(api, headers, asset_id(api, "NXV-OFF-001"), 42).status_code == 201
    assert stock(api, "NXV-OFF-001") == 0


@pytest.mark.parametrize("extra", [
    {"exit_type": "allocation"},
    {"exit_type": "allocation", "assigned_to": None},
    {"exit_type": "allocation", "assigned_to": "   "},
    {"exit_type": "consumption", "assigned_to": "EMP-0009"},
    {"exit_type": "gift"},
])
def test_assigned_to_must_match_the_exit_type(api, headers, extra):
    assert outbound(api, headers, asset_id(api, "NXV-IT-001"), 1, **extra).status_code == 422


@pytest.mark.parametrize("quantity", [0, -5, 1.5, "many"])
def test_quantity_must_be_a_positive_whole_number(api, headers, quantity):
    laptop = asset_id(api, "NXV-IT-001")
    assert inbound(api, headers, laptop, quantity).status_code == 422
    assert outbound(api, headers, laptop, quantity).status_code == 422


@pytest.mark.skipif(not ON_POSTGRES, reason="SQLite has no row locks")
def test_two_people_cannot_take_the_same_last_units(api, headers):
    asset = new_asset(api, headers)["id"]
    inbound(api, headers, asset, 5)
    with ThreadPoolExecutor(8) as pool:
        codes = list(pool.map(lambda _: outbound(api, headers, asset, 1).status_code, range(20)))
    assert codes.count(201) == 5
    assert codes.count(400) == 15
    assert stock(api, "NXV-TEST-001") == 0


# ----------------------------------------------------------------- traceability and access

def test_orders_store_the_uuid_of_the_logged_in_user(api, headers):
    me = api.get("/auth/me", headers=headers).json()
    asset = new_asset(api, headers)["id"]
    assert inbound(api, headers, asset, 3).json()["user_uuid"] == me["uuid"]
    assert outbound(api, headers, asset, 1).json()["user_uuid"] == me["uuid"]


def test_user_uuid_cannot_be_faked(api, headers):
    laptop = asset_id(api, "NXV-IT-001")
    assert inbound(api, headers, laptop, 1, user_uuid="someone-else").status_code == 422


def test_seeded_orders_belong_to_a_disabled_tinydb_user(api, headers):
    from users import service

    owner = service.get_user_by_email("inventory-seed@nexova.dev")
    assert owner.is_active is False
    assert {o["user_uuid"] for o in api.get("/inventory/orders", headers=headers).json()} == {owner.uuid}


def test_account_without_uuid_gets_a_permanent_one(api, headers):
    from database import users_table
    from tinydb.operations import delete

    user_id = api.get("/auth/me", headers=headers).json()["id"]
    users_table().update(delete("uuid"), doc_ids=[user_id])
    first = api.get("/auth/me", headers=headers).json()["uuid"]
    assert first and api.get("/auth/me", headers=headers).json()["uuid"] == first


def test_writes_and_orders_need_a_login(api):
    assert api.post("/inventory/products", json={}).status_code == 401
    assert api.post("/inventory/orders/inbound", json={}).status_code == 401
    assert api.post("/inventory/orders/outbound", json={}).status_code == 401
    assert api.get("/inventory/orders").status_code == 401
    assert api.get("/inventory/products").status_code == 200


# ----------------------------------------------------------------- orders list, errors, database

def test_orders_include_asset_data(api, headers):
    orders = api.get("/inventory/orders", headers=headers).json()
    assert len(orders) == 7
    assert [o["created_at"] for o in orders] == sorted((o["created_at"] for o in orders), reverse=True)
    entry = next(o for o in orders if o["order_type"] == "inbound")
    assert entry["asset"]["sku"].startswith("NXV-") and entry["supplier"]
    assert {o["exit_type"] for o in orders if o["order_type"] == "outbound"} == {"allocation", "consumption"}


def test_filter_by_office(api, headers):
    assert {p["office"] for p in api.get("/inventory/products?office=Miami").json()} == {"Miami"}
    orders = api.get("/inventory/orders?office=Valencia", headers=headers).json()
    assert orders and {o["office"] for o in orders} == {"Valencia"}
    assert api.get("/inventory/products?office=Madrid").status_code == 422


@pytest.mark.parametrize("path, limit", [("/inventory/products", 1), ("/inventory/orders", 2)])
def test_no_query_per_row(api, headers, path, limit):
    import database

    queries = []
    listener = lambda *args: queries.append(args[2])  # noqa: E731
    event.listen(database.get_engine(), "before_cursor_execute", listener)
    assert api.get(path, headers=headers).status_code == 200
    event.remove(database.get_engine(), "before_cursor_execute", listener)
    assert len(queries) <= limit


def test_unknown_asset_and_repeated_sku(api, headers):
    assert api.get("/inventory/products/9999").status_code == 404
    assert inbound(api, headers, 9999, 1).status_code == 404
    assert outbound(api, headers, 9999, 1).status_code == 404
    new_asset(api, headers)
    body = {"name": "Copy", "sku": "NXV-TEST-001", "category": "hardware", "office": "Miami"}
    assert api.post("/inventory/products", json=body, headers=headers).status_code == 409


def test_database_enforces_the_link_to_the_asset(api):
    import database
    from models import AssetEntry

    with Session(database.get_engine()) as db:
        db.add(AssetEntry(asset_id=9999, quantity=1, supplier="X", office="Miami", user_uuid="x"))
        with pytest.raises(IntegrityError):
            db.commit()


@pytest.mark.skipif(not ON_POSTGRES, reason="Row level security is a PostgreSQL feature")
def test_tables_are_closed_to_the_public_supabase_api(api):
    import database

    with database.get_engine().connect() as conn:
        rows = conn.execute(text("SELECT relname FROM pg_class WHERE relrowsecurity")).scalars().all()
    assert {"asset", "asset_entry", "asset_exit"} <= set(rows)


def test_without_database_the_rest_of_the_api_still_works(client):
    res = client.get("/inventory/products")
    assert res.status_code == 503
    assert "DATABASE_URL" in res.json()["detail"]
    assert client.get("/api/health").status_code == 200


def test_unreachable_database_gives_503(client, monkeypatch):
    import database
    from main import start_inventory

    monkeypatch.setenv("DATABASE_URL", "postgresql://user:hidden@127.0.0.1:1/none")
    database.get_engine.cache_clear()
    start_inventory(with_seed=True)  # must not raise
    res = client.get("/inventory/products")
    database.get_engine.cache_clear()
    assert res.status_code == 503
    assert "hidden" not in res.text


# ----------------------------------------------------------------- fields added for telemetry

def test_entry_reports_the_average_earlier_cost_of_that_supplier(api, headers):
    asset = new_asset(api, headers)["id"]
    first = inbound(api, headers, asset, 10, unit_cost=10).json()
    assert (first["unit_cost"], first["previous_unit_cost"]) == (10, None)
    inbound(api, headers, asset, 10, unit_cost=20)
    inbound(api, headers, asset, 10, unit_cost=99, supplier="Someone else")
    assert inbound(api, headers, asset, 5, unit_cost=18, supplier="OFFICE DEPOT MIAMI").json()["previous_unit_cost"] == 15


def test_unit_cost_is_optional_but_never_negative(api, headers):
    asset = new_asset(api, headers)["id"]
    assert inbound(api, headers, asset, 1).json()["unit_cost"] is None
    assert inbound(api, headers, asset, 1, unit_cost=-1).status_code == 422


def test_tables_made_before_telemetry_are_upgraded_without_losing_rows(api, headers):
    import database
    from inventory.upgrade import add_missing_columns

    engine = database.get_engine()
    before = api.get("/inventory/products").json()
    with engine.begin() as conn:  # back to the tables of the first version
        for table, column in (("asset", "product_category"), ("asset", "programme_id"),
                              ("asset", "minimum_stock"), ("asset_entry", "unit_cost")):
            conn.execute(text(f"ALTER TABLE {table} DROP COLUMN {column}"))
    assert len(add_missing_columns(engine)) == 4
    assert add_missing_columns(engine) == []
    assert api.get("/inventory/products").json() == before
    assert len(api.get("/inventory/orders", headers=headers).json()) == 7


def test_sample_material_is_added_once(api):
    from inventory.seed_materials import seed_materials

    assert seed_materials() == 6
    assert seed_materials() == 0
    products = api.get("/inventory/products").json()
    assert {p["product_category"] for p in products} == {"training_kit", "certification", "onboarding_equipment", None}
    assert sum(p["current_stock"] < p["minimum_stock"] for p in products if p["sku"][4:7] in ("CRT", "ONB")) >= 2


def test_sample_material_on_an_empty_database_also_loads_the_first_assets(api):
    import database
    from inventory.seed_materials import seed_materials

    engine = database.get_engine()
    SQLModel.metadata.drop_all(engine)
    SQLModel.metadata.create_all(engine)
    seed_materials()
    assert len(api.get("/inventory/products").json()) == 12
