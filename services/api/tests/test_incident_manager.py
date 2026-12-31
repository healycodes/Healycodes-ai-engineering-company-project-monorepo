"""Centralized incident manager: model rules, endpoints, errors and the CSV seed."""

import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from database import incidents_table, seed_imports_table
from incidents.seed import seed_from_csv
from main import app
from tests.conftest import register_and_login

CSV = Path(__file__).resolve().parents[3] / "scripts" / "incidents-nexova.csv"

VALID = {
    "title": "ATS not syncing candidates",
    "description": "Since 9:00 new applications don't reach Workable.",
    "category": "technical_failure",
    "origin": "branch",
    "branch": "valencia_operations",
}


@pytest.fixture
def client():
    incidents_table().truncate()
    seed_imports_table().truncate()
    with TestClient(app) as c:
        c.headers.update(register_and_login(c, email=f"im-{uuid.uuid4().hex[:10]}@nexova.dev"))
        yield c


def test_needs_login():
    with TestClient(app) as c:
        assert c.get("/api/incidents").status_code == 401
        assert c.post("/api/incidents", json=VALID).status_code == 401
        assert c.get("/api/incidents/summary").status_code == 401


def test_create_sets_system_fields(client):
    res = client.post("/api/incidents", json=VALID)
    assert res.status_code == 201
    body = res.json()
    assert body["status"] == "open"
    assert body["id"] >= 1
    assert body["created_at"] == body["updated_at"]
    assert client.get(f"/api/incidents/{body['id']}").json() == body


def test_create_cannot_set_id_or_dates(client):
    res = client.post("/api/incidents", json={**VALID, "id": 99, "created_at": "2020-01-01T00:00:00Z"})
    assert res.status_code == 400
    fields = {e["field"] for e in res.json()["detail"]["errors"]}
    assert fields == {"id", "created_at"}


def test_create_cannot_start_resolved(client):
    res = client.post("/api/incidents", json={**VALID, "status": "resolved"})
    assert res.status_code == 400
    assert res.json()["detail"]["errors"][0]["field"] == "status"


@pytest.mark.parametrize("field", ["title", "description", "category", "origin", "branch"])
def test_missing_field_is_400_with_its_name(client, field):
    body = {k: v for k, v in VALID.items() if k != field}
    res = client.post("/api/incidents", json=body)
    assert res.status_code == 400
    err = res.json()["detail"]["errors"]
    assert err[0]["field"] == field
    assert "required" in err[0]["message"]


def test_blank_title_and_bad_branch(client):
    res = client.post("/api/incidents", json={**VALID, "title": "   ", "branch": "madrid"})
    assert res.status_code == 400
    errors = {e["field"]: e["message"] for e in res.json()["detail"]["errors"]}
    assert errors["title"] == "Title is required."
    assert "Branch must be one of" in errors["branch"]


def test_title_too_long(client):
    res = client.post("/api/incidents", json={**VALID, "title": "x" * 121})
    assert res.status_code == 400
    assert "too long" in res.json()["detail"]["errors"][0]["message"]


def test_not_found(client):
    res = client.get("/api/incidents/9999")
    assert res.status_code == 404
    assert "not found" in res.json()["detail"]
    assert client.patch("/api/incidents/9999/status", json={"status": "in_progress"}).status_code == 404


def test_id_must_be_a_number(client):
    res = client.get("/api/incidents/abc")
    assert res.status_code == 400
    assert res.json()["detail"]["errors"][0]["field"] == "incident_id"


def test_lifecycle(client):
    new = client.post("/api/incidents", json=VALID).json()
    moved = client.patch(f"/api/incidents/{new['id']}/status", json={"status": "in_progress"})
    assert moved.status_code == 200
    assert moved.json()["status"] == "in_progress"
    assert moved.json()["updated_at"] >= new["updated_at"]
    done = client.patch(f"/api/incidents/{new['id']}/status", json={"status": "resolved"})
    assert done.json()["status"] == "resolved"
    # a final state can't move
    res = client.patch(f"/api/incidents/{new['id']}/status", json={"status": "open"})
    assert res.status_code == 400
    assert res.json()["detail"]["errors"][0]["field"] == "status"


@pytest.mark.parametrize("target", ["resolved", "open"])
def test_open_cannot_jump(client, target):
    new = client.post("/api/incidents", json=VALID).json()
    res = client.patch(f"/api/incidents/{new['id']}/status", json={"status": target})
    assert res.status_code == 400


def test_open_can_be_discarded(client):
    new = client.post("/api/incidents", json=VALID).json()
    res = client.patch(f"/api/incidents/{new['id']}/status", json={"status": "discarded"})
    assert res.json()["status"] == "discarded"


def test_unknown_status_value(client):
    new = client.post("/api/incidents", json=VALID).json()
    res = client.patch(f"/api/incidents/{new['id']}/status", json={"status": "closed"})
    assert res.status_code == 400
    assert "Status must be one of" in res.json()["detail"]["errors"][0]["message"]


def test_filters(client):
    client.post("/api/incidents", json=VALID)
    client.post("/api/incidents", json={**VALID, "origin": "internal", "branch": "miami_office"})
    client.post("/api/incidents", json={**VALID, "origin": "customer", "branch": "central", "category": "other"})
    assert len(client.get("/api/incidents").json()) == 3
    assert len(client.get("/api/incidents", params={"origin": "internal"}).json()) == 1
    assert len(client.get("/api/incidents", params={"branch": "central", "status": "open"}).json()) == 1
    assert client.get("/api/incidents", params={"category": "sla_breach"}).json() == []
    bad = client.get("/api/incidents", params={"branch": "madrid"})
    assert bad.status_code == 400
    assert bad.json()["detail"]["errors"][0]["field"] == "branch"


def test_summary_empty_has_zeros(client):
    body = client.get("/api/incidents/summary").json()
    assert body["total"] == 0
    assert body["by_status"] == {"open": 0, "in_progress": 0, "resolved": 0, "discarded": 0}
    assert set(body["by_branch"]) == {"central", "valencia_operations", "miami_office", "remote"}
    assert all(v == 0 for v in body["by_category"].values())


def test_seed_matches_briefing_and_is_idempotent(client):
    first = seed_from_csv(CSV)
    assert (first.read, first.inserted, len(first.invalid)) == (100, 96, 4)
    again = seed_from_csv(CSV)
    assert (again.inserted, again.already_there) == (0, 96)

    s = client.get("/api/incidents/summary").json()
    assert s["total"] == 96
    assert s["by_status"] == {"open": 27, "in_progress": 0, "resolved": 56, "discarded": 13}
    assert {k: v for k, v in s["by_category"].items() if v} == {
        "technical_failure": 49, "process_error": 35, "client_complaint": 12,
    }
    assert s["by_origin"]["customer"] == 96
    # no customer email ends up in the manager
    assert not any("@" in str(doc) for doc in incidents_table().all())


def test_unexpected_error_is_generic_500(client, monkeypatch):
    from incidents import service

    def boom():
        raise RuntimeError("database file is corrupt at /secret/path")

    monkeypatch.setattr(service, "summary", boom)
    with TestClient(app, raise_server_exceptions=False) as c:
        c.headers.update(client.headers)
        res = c.get("/api/incidents/summary")
    assert res.status_code == 500
    assert "secret" not in res.text
    assert "Something went wrong" in res.json()["detail"]


def test_other_routes_keep_422(client):
    # the supplier API keeps FastAPI's default validation shape
    res = client.post("/suppliers", json={})
    assert res.status_code in (401, 422)


def test_the_incident_of_a_ticket_of_the_old_system(client):
    created = client.post("/api/incidents", json=VALID).json()
    seed_imports_table().insert({"ticket_id": "NXV-000482", "incident_id": created["id"]})
    assert client.get("/api/incidents/imported/NXV-000482").json() == created
    assert client.get("/api/incidents/imported/NXV-000999").status_code == 404
    assert client.get("/api/incidents/imported/482").status_code == 400
    client.headers.pop("Authorization")
    assert client.get("/api/incidents/imported/NXV-000482").status_code == 401
