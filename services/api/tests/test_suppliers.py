from datetime import datetime

import pytest
from fastapi.testclient import TestClient

import database
from conftest import register_and_login
from main import app
from seed import SUPPLIERS_SEED, seed


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("SUPPLIERS_DB_PATH", str(tmp_path / "suppliers.json"))
    database.close_db()
    with TestClient(app) as c:  # lifespan seeds the empty database
        c.headers.update(register_and_login(c))  # supplier routes need a token
        yield c
    database.close_db()


NEW = {
    "name": "Personio",
    "country": "Spain",
    "categories": ["payroll_and_hr_software"],
    "monthly_rate": 450,
    "currency": "EUR",
    "status": "active",
    "contract_renewal_date": "2027-02-01",
    "contact_email": "sales@personio.com",
}


def test_starts_with_briefing_suppliers(client):
    data = client.get("/suppliers").json()
    assert len(data) == len(SUPPLIERS_SEED) == 15
    assert {s["name"] for s in data} == {s["name"] for s in SUPPLIERS_SEED}
    assert all(s["id"] and s["updated_at"] for s in data)


def test_seed_twice_no_duplicates(client):
    assert seed() == (0, 15)
    assert len(client.get("/suppliers").json()) == 15


def test_filter_by_country(client):
    usa = client.get("/suppliers", params={"country": "USA"}).json()
    assert len(usa) == 7 and all(s["country"] == "USA" for s in usa)


def test_filter_by_category_and_both(client):
    ats = client.get("/suppliers", params={"category": "ats_software"}).json()
    assert {s["name"] for s in ats} == {"Workable", "Greenhouse"}
    both = client.get("/suppliers", params={"category": "ats_software", "country": "Spain"}).json()
    assert [s["name"] for s in both] == ["Workable"]


def test_filter_unknown_values_422(client):
    assert client.get("/suppliers", params={"country": "France"}).status_code == 422
    assert client.get("/suppliers", params={"category": "catering"}).status_code == 422


def test_create_returns_object_with_id(client):
    res = client.post("/suppliers", json=NEW)
    assert res.status_code == 201
    body = res.json()
    assert body["id"] == 16 and body["name"] == "Personio" and body["updated_at"]
    assert client.get("/suppliers/16").json()["name"] == "Personio"


@pytest.mark.parametrize("patch", [
    {"country": None},
    {"status": "paused"},
    {"monthly_rate": 0},
    {"monthly_rate": -10},
    {"categories": []},
    {"categories": ["catering"]},
    {"currency": "USD"},                     # Spain must be EUR
    {"contact_email": "not-an-email"},
    {"contract_renewal_date": "31/12/2026"},
    {"updated_at": "2020-01-01T00:00:00"},   # system field, not accepted from the client
])
def test_create_rejects_invalid_422(client, patch):
    body = {**NEW, **patch}
    body = {k: v for k, v in body.items() if v is not None}
    res = client.post("/suppliers", json=body)
    assert res.status_code == 422, patch
    assert len(client.get("/suppliers").json()) == 15  # nothing reached TinyDB


def test_create_duplicate_409(client):
    res = client.post("/suppliers", json={**NEW, "name": "workable"})
    assert res.status_code == 409


def test_get_missing_404(client):
    assert client.get("/suppliers/999").status_code == 404


def test_update_rate_records_timestamp(client):
    before = client.get("/suppliers/1").json()
    res = client.patch("/suppliers/1/rate", json={"monthly_rate": 1290})
    assert res.status_code == 200
    after = res.json()
    assert after["monthly_rate"] == 1290
    assert datetime.fromisoformat(after["updated_at"]) >= datetime.fromisoformat(before["updated_at"])


def test_update_rate_invalid(client):
    assert client.patch("/suppliers/1/rate", json={"monthly_rate": 0}).status_code == 422
    assert client.patch("/suppliers/1/rate", json={"monthly_rate": -5}).status_code == 422
    assert client.patch("/suppliers/1/rate", json={"monthly_rate": 1, "updated_at": "x"}).status_code == 422
    assert client.patch("/suppliers/999/rate", json={"monthly_rate": 10}).status_code == 404


def test_update_status(client):
    res = client.patch("/suppliers/5/status", json={"status": "active"})
    assert res.status_code == 200 and res.json()["status"] == "active"
    assert client.patch("/suppliers/5/status", json={"status": "deleted"}).status_code == 422
    assert client.patch("/suppliers/999/status", json={"status": "active"}).status_code == 404


def test_delete(client):
    assert client.delete("/suppliers/3").status_code == 204
    assert client.get("/suppliers/3").status_code == 404
    assert client.delete("/suppliers/3").status_code == 404


def test_persists_after_restart(client):
    client.patch("/suppliers/2/rate", json={"monthly_rate": 515})
    database.close_db()  # simulate a server restart: reopen the JSON file
    with TestClient(app, headers=dict(client.headers)) as again:
        assert again.get("/suppliers/2").json()["monthly_rate"] == 515
        assert len(again.get("/suppliers").json()) == 15
