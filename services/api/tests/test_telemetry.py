"""Telemetry receiver, and the events that the API itself records."""

import json
import uuid
from pathlib import Path

import pytest

from conftest import bearer, me_id, register_and_login
from test_inventory import api, asset_id, headers  # noqa: F401  (fixtures)

SCHEMAS = json.loads((Path(__file__).parents[3] / "docs/telemetry/event-schemas.json").read_text())["definitions"]


def example(event_type="outbound_order_created") -> dict:
    return json.loads(json.dumps(SCHEMAS[event_type]["examples"][0]))


@pytest.fixture
def recorded(monkeypatch):
    """The events the API creates by itself."""
    from telemetry import service

    events = []
    monkeypatch.setattr(service, "receive", lambda batch, source="backoffice": events.extend(batch) or len(batch))
    return events


def assert_matches_plan(event) -> None:
    """Same keys as the allowlist, and each value of a type the schema accepts."""
    properties = SCHEMAS[event.event_type]["properties"]["properties"]
    assert set(event.properties) == set(properties["properties"])
    for key, value in event.properties.items():
        if "enum" in properties["properties"][key]:
            assert value in properties["properties"][key]["enum"], key


class TestReceiver:
    def test_happy_batch_without_login(self, client):
        res = client.post("/telemetry/events", json={"events": [example(), example("user_login_failed")]})
        assert res.status_code == 200
        assert res.json() == {"received": 2}

    def test_happy_every_example_of_the_plan_is_accepted(self, client):
        batch = [value["examples"][0] for value in SCHEMAS.values() if "examples" in value]
        assert client.post("/telemetry/events", json={"events": batch}).json() == {"received": 26}

    def test_logs_the_count_and_the_types(self, client, caplog):
        with caplog.at_level("INFO", logger="uvicorn.error"):
            client.post("/telemetry/events", json={"events": [example(), example("page_viewed")]})
        assert "2 event(s) from backoffice: outbound_order_created, page_viewed" in caplog.text

    @pytest.mark.parametrize("change", [
        {"eventId": "1"}, {"timestamp": "30/12/2026"}, {"timestamp": "2026-12-30T10:00:00"},
        {"userId": "ana@nexova.dev"}, {"event_type": "Clicked"}, {"schemaVersion": "9"}, {"email": "a@b.c"},
    ])
    def test_failure_wrong_format(self, client, change):
        assert client.post("/telemetry/events", json={"events": [{**example(), **change}]}).status_code == 422

    @pytest.mark.parametrize("field", ["eventId", "timestamp", "sessionId", "userId", "event_type",
                                       "schemaVersion", "requestId", "properties"])
    def test_failure_missing_field(self, client, field):
        event = example()
        del event[field]
        assert client.post("/telemetry/events", json={"events": [event]}).status_code == 422

    def test_edge_empty_and_too_big(self, client):
        assert client.post("/telemetry/events", json={"events": []}).json() == {"received": 0}
        assert client.post("/telemetry/events", json={"events": [example()] * 201}).status_code == 422

    def test_browser_can_send_with_beacon(self, client):
        res = client.options("/telemetry/events", headers={
            "Origin": "http://localhost:3001", "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type"})
        assert res.headers["access-control-allow-credentials"] == "true"
        assert res.headers["access-control-allow-origin"] == "http://localhost:3001"
        other = client.options("/telemetry/events", headers={
            "Origin": "https://evil.example", "Access-Control-Request-Method": "POST"})
        assert "access-control-allow-origin" not in other.headers


class TestDirectStockEdits:
    @pytest.mark.parametrize("method", ["put", "patch"])
    def test_edit_is_refused_and_recorded(self, api, headers, recorded, method):  # noqa: F811
        laptop, session, request = asset_id(api, "NXV-IT-001"), str(uuid.uuid4()), str(uuid.uuid4())
        res = getattr(api, method)(f"/inventory/products/{laptop}", json={"current_stock": 99},
                                   headers={**headers, "X-Session-ID": session, "X-Request-ID": request})
        assert res.status_code == 405
        event = recorded[0]
        assert_matches_plan(event)
        assert event.properties == {
            "office": "valencia", "product_id": laptop, "product_category": "onboarding_equipment",
            "programme_id": "onboarding", "quantity": 99, "currency": "EUR", "method": method.upper(), "status": 405}
        assert (event.sessionId, event.requestId) == (session, request)
        assert event.userId == api.get("/auth/me", headers=headers).json()["uuid"]

    def test_call_from_another_tool(self, api, recorded):  # noqa: F811
        assert api.delete("/inventory/products/9999").status_code == 405
        assert_matches_plan(recorded[0])
        assert (recorded[0].sessionId, recorded[0].userId) == ("api-direct", "anonymous")

    def test_stock_sent_with_a_new_asset(self, api, headers, recorded):  # noqa: F811
        body = {"name": "X", "sku": "X-1", "category": "hardware", "office": "Miami", "current_stock": 50}
        assert api.post("/inventory/products", json=body, headers=headers).status_code == 422
        assert_matches_plan(recorded[0])
        assert (recorded[0].properties["quantity"], recorded[0].properties["currency"]) == (50, "USD")

    def test_other_mistakes_are_not_stock_edits(self, api, headers, recorded):  # noqa: F811
        assert api.post("/inventory/products", json={"name": "X"}, headers=headers).status_code == 422
        assert recorded == []


class TestPermissionDenied:
    def test_403_is_recorded_without_the_user_id_in_the_path(self, client, recorded):
        ana, ben = register_and_login(client), register_and_login(client)
        assert client.get(f"/users/{me_id(client, ben)}", headers=ana).status_code == 403
        assert_matches_plan(recorded[0])
        assert recorded[0].properties == {"endpoint": "/users/{id}", "method": "GET"}

    def test_401_is_not(self, client, recorded):
        assert client.get("/users", headers=bearer("broken")).status_code == 401
        assert recorded == []

    def test_a_telemetry_error_never_breaks_the_request(self, client, monkeypatch):
        from telemetry import service

        monkeypatch.setattr(service, "receive", lambda *a, **k: 1 / 0)
        ana, ben = register_and_login(client), register_and_login(client)
        assert client.get(f"/users/{me_id(client, ben)}", headers=ana).status_code == 403
