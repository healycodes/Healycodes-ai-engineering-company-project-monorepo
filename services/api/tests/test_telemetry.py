"""Telemetry storage, and the events that the API itself records."""

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

import pytest
import sqlalchemy
from sqlalchemy import inspect, select, text

from conftest import bearer, me_id, register_and_login
from models import TelemetryRecord
from telemetry.contract import EVENTS
from test_inventory import ON_POSTGRES, api, asset_id, headers  # noqa: F401  (fixtures)

SCHEMAS = json.loads((Path(__file__).parents[3] / "docs/telemetry/event-schemas.json").read_text())["definitions"]


def example(event_type="outbound_order_created") -> dict:
    """The example of the plan, with its own id (in the plan they all share one)."""
    return {**json.loads(json.dumps(SCHEMAS[event_type]["examples"][0])), "eventId": str(uuid.uuid4())}


@pytest.fixture
def recorded(monkeypatch):
    """The events the API creates by itself."""
    from telemetry import service

    events = []
    monkeypatch.setattr(service, "store_own", events.append)
    return events


def assert_matches_plan(event) -> None:
    """Same keys as the allowlist, and each value of a type the schema accepts."""
    properties = SCHEMAS[event.event_type]["properties"]["properties"]
    assert set(event.properties) == set(properties["properties"])
    for key, value in event.properties.items():
        if "enum" in properties["properties"][key]:
            assert value in properties["properties"][key]["enum"], key


def send(api, *events):  # noqa: F811
    return api.post("/telemetry/events", json={"events": list(events)})


def rows(where="1=1") -> list[dict]:
    import database

    with database.get_engine().connect() as conn:
        found = conn.execute(select(TelemetryRecord.__table__).where(text(where)).order_by(text("timestamp")))
        return [dict(row._mapping) for row in found]


class TestStorage:
    def test_happy_batch_without_login(self, api):  # noqa: F811
        res = send(api, example(), example("user_login_failed"))
        assert res.status_code == 200
        assert res.json() == {"received": 2, "stored": 2, "rejected": 0}
        assert len(rows()) == 2

    def test_happy_a_row_follows_the_plan(self, api):  # noqa: F811
        event = example("outbound_order_created")
        send(api, event)
        [row] = rows()
        assert set(row) == {"id", "timestamp", "service", "event_type", "level", "value", "message", "tags"}
        assert row["id"] == uuid.UUID(event["eventId"])
        assert row["timestamp"].replace(tzinfo=timezone.utc) == datetime.fromisoformat(event["timestamp"].replace("Z", "+00:00"))
        assert (row["service"], row["event_type"], row["level"]) == ("backoffice", "outbound_order_created", "info")
        assert (row["value"], row["message"]) == (event["properties"]["quantity"], None)
        envelope = {k: event[k] for k in ("eventId", "sessionId", "userId", "requestId", "schemaVersion")}
        assert row["tags"] == {**event["properties"], **envelope}

    def test_happy_every_example_of_the_plan_is_stored(self, api):  # noqa: F811
        examples = [example(name) for name in EVENTS]
        assert send(api, *examples).json() == {"received": 26, "stored": 26, "rejected": 0}
        for row in rows():
            plan = SCHEMAS[row["event_type"]]
            assert row["level"] == plan["x-level"]
            expected = example(row["event_type"])["properties"][plan["x-value"]] if plan["x-value"] else None
            assert (None if row["value"] is None else float(row["value"])) == expected

    def test_happy_mixed_batch_keeps_the_valid_events(self, api):  # noqa: F811
        bad = {**example(), "userId": "ana@nexova.dev"}
        res = send(api, bad, example(), "not an event", None, example("page_viewed"))
        assert res.status_code == 200
        assert res.json() == {"received": 5, "stored": 2, "rejected": 3}
        assert {row["event_type"] for row in rows()} == {"outbound_order_created", "page_viewed"}

    def test_one_insert_per_batch(self, api):  # noqa: F811
        import database

        inserts = []
        listener = lambda conn, cursor, statement, *rest: inserts.append(statement)  # noqa: E731
        sqlalchemy.event.listen(database.get_engine(), "before_cursor_execute", listener)
        send(api, *[example() for _ in range(20)])
        assert len([s for s in inserts if s.startswith("INSERT INTO telemetry_events")]) == 1
        assert len(rows()) == 20

    def test_edge_a_repeated_batch_is_stored_once(self, api):  # noqa: F811
        event = example()
        for _ in range(2):  # the browser got no answer the first time
            assert send(api, event).json() == {"received": 1, "stored": 1, "rejected": 0}
        assert len(rows()) == 1

    def test_edge_an_id_repeated_inside_a_batch_is_rejected(self, api):  # noqa: F811
        event = example()
        other = {**example("page_viewed"), "eventId": event["eventId"]}
        assert send(api, event, other).json() == {"received": 2, "stored": 1, "rejected": 1}
        assert [row["event_type"] for row in rows()] == ["outbound_order_created"]

    def test_edge_empty_and_all_invalid(self, api):  # noqa: F811
        assert send(api).json() == {"received": 0, "stored": 0, "rejected": 0}
        assert send(api, {}).json() == {"received": 1, "stored": 0, "rejected": 1}
        assert rows() == []

    @pytest.mark.parametrize("change", [
        {"eventId": "1"}, {"timestamp": "30/12/2026"}, {"timestamp": "2026-12-30T10:00:00"},
        {"timestamp": "0001-01-01T00:00:00+14:00"}, {"userId": "ana@nexova.dev"}, {"event_type": "Clicked"},
        {"event_type": "not_planned"}, {"schemaVersion": "9"}, {"email": "a@b.c"}, {"properties": {}},
        {"properties": None},
    ])
    def test_failure_wrong_event(self, api, change):  # noqa: F811
        assert send(api, {**example(), **change}).json() == {"received": 1, "stored": 0, "rejected": 1}

    @pytest.mark.parametrize("field", ["eventId", "timestamp", "sessionId", "userId", "event_type",
                                       "schemaVersion", "requestId", "properties"])
    def test_failure_missing_field(self, api, field):  # noqa: F811
        event = example()
        del event[field]
        assert send(api, event).json()["rejected"] == 1

    @pytest.mark.parametrize("change", [
        {"assigned_to": "Ana"}, {"office": "madrid"}, {"quantity": "2"}, {"quantity": 0}, {"quantity": None},
        {"programme_id": "Ana Pérez"},
    ])
    def test_failure_wrong_properties(self, api, change):  # noqa: F811
        event = example()
        event["properties"].update(change)
        assert send(api, event).json()["rejected"] == 1

    def test_failure_text_that_postgres_cannot_store_does_not_stop_the_batch(self, api):  # noqa: F811
        event = example("frontend_error_captured")
        event["properties"]["source"] = "a\x00.tsx:1:1"
        assert send(api, event, example()).json() == {"received": 2, "stored": 1, "rejected": 1}

    @pytest.mark.parametrize("body", [{}, {"events": "x"}, {"events": [{}] * 201}, []])
    def test_failure_unreadable_batch(self, api, body):  # noqa: F811
        assert api.post("/telemetry/events", json=body).status_code == 422

    def test_log_says_why_but_never_what(self, api, caplog):  # noqa: F811
        event = example()
        event["properties"]["ana@nexova.dev"] = "secret"
        with caplog.at_level("INFO", logger="uvicorn.error"):
            send(api, event, {**example(), "userId": "ben@nexova.dev"})
        assert "received 2, stored 0, rejected 2" in caplog.text
        assert "extra_forbidden" in caplog.text and "userId" in caplog.text
        assert "nexova.dev" not in caplog.text and "secret" not in caplog.text

    def test_without_a_database_it_is_503_so_the_browser_tries_again(self, client):
        assert client.post("/telemetry/events", json={"events": [example()]}).status_code == 503

    def test_nothing_changes_or_deletes_an_event(self, api):  # noqa: F811
        paths = api.get("/openapi.json").json()["paths"]
        assert {path: list(methods) for path, methods in paths.items() if "telemetry" in path} == {
            "/telemetry/events": ["post"], "/telemetry/report": ["get"]}

    def test_table_has_its_indexes(self, api):  # noqa: F811
        import database

        found = {i["name"]: i["column_names"] for i in inspect(database.get_engine()).get_indexes("telemetry_events")}
        assert found == {"ix_telemetry_events_timestamp": ["timestamp"],
                         "ix_telemetry_events_event_type": ["event_type"], "ix_telemetry_events_tags": ["tags"]}

    @pytest.mark.skipif(not ON_POSTGRES, reason="needs PostgreSQL")
    def test_table_in_postgres(self, api):  # noqa: F811
        import database

        with database.get_engine().begin() as conn:
            columns = {name: (kind, nullable, default) for name, kind, nullable, default in conn.execute(text(
                "SELECT column_name, data_type, is_nullable, column_default FROM information_schema.columns"
                " WHERE table_name = 'telemetry_events'"))}
            conn.execute(text("INSERT INTO telemetry_events (timestamp, service, event_type) VALUES (now(), 'api', 'x_y')"))
            defaults = conn.execute(text("SELECT id IS NOT NULL, level, tags FROM telemetry_events")).one()
            gin = conn.execute(text("SELECT indexdef FROM pg_indexes WHERE indexname = 'ix_telemetry_events_tags'")).scalar()
            rls = conn.execute(text("SELECT relrowsecurity FROM pg_class WHERE relname = 'telemetry_events'")).scalar()
        assert columns == {
            "id": ("uuid", "NO", "gen_random_uuid()"),
            "timestamp": ("timestamp with time zone", "NO", None),
            "service": ("text", "NO", None),
            "event_type": ("text", "NO", None),
            "level": ("text", "NO", "'info'::text"),
            "value": ("numeric", "YES", None),
            "message": ("text", "YES", None),
            "tags": ("jsonb", "NO", "'{}'::jsonb"),
        }
        assert tuple(defaults) == (True, "info", {})
        assert "USING gin (tags)" in gin and rls


def rules(prop: dict) -> dict:
    """The part of a JSON schema that decides if a value is valid, always written the same way."""
    options = prop.get("anyOf", [prop])
    out = {"types": set(), "enum": set()}
    for option in options:
        kinds = option.get("type", [])
        out["types"] |= set([kinds] if isinstance(kinds, str) else kinds)
        out["enum"] |= {value for value in option.get("enum", [option["const"]] if "const" in option else []) if value is not None}
        for key in ("minimum", "maximum", "pattern", "maxLength", "minItems", "maxItems"):
            if key in option:
                out[key] = option[key]
        if "items" in option:
            out["items"] = rules(option["items"])
    return out


class TestContract:
    def test_same_events(self):
        assert set(EVENTS) == {name for name in SCHEMAS if "examples" in SCHEMAS[name]}

    @pytest.mark.parametrize("name", list(EVENTS))
    def test_class_matches_the_json_schema(self, name):
        plan = SCHEMAS[name]["properties"]["properties"]
        code = EVENTS[name].properties.model_json_schema()
        assert set(code.get("required", [])) == set(plan.get("required", []))
        assert {k: rules(v) for k, v in code["properties"].items()} == {k: rules(v) for k, v in plan["properties"].items()}
        assert (EVENTS[name].level, EVENTS[name].value) == (SCHEMAS[name]["x-level"], SCHEMAS[name]["x-value"])

    def test_lists_have_no_repeats(self, api):  # noqa: F811
        event = example("candidate_search_performed")
        event["properties"]["filters_used"] = ["email", "email"]
        assert send(api, event).json()["rejected"] == 1


class TestCors:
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

        monkeypatch.setattr(service, "store_own", lambda event: 1 / 0)
        ana, ben = register_and_login(client), register_and_login(client)
        assert client.get(f"/users/{me_id(client, ben)}", headers=ana).status_code == 403


class TestOwnEventsAreStored:
    def test_refused_edit_and_refused_permission(self, api, headers):  # noqa: F811
        api.patch(f"/inventory/products/{asset_id(api, 'NXV-IT-001')}", json={"current_stock": 99}, headers=headers)
        api.post("/inventory/products", json={"name": "X", "current_stock": 5}, headers=headers)
        assert api.get(f"/users/{me_id(api, register_and_login(api))}", headers=headers).status_code == 403
        stored = rows()
        assert [row["event_type"] for row in stored] == ["direct_stock_edit_rejected"] * 2 + ["permission_denied"]
        assert {(row["service"], row["level"]) for row in stored} == {("api", "warn")}

    def test_without_a_database_the_request_still_gets_its_answer(self, client, caplog):
        ana, ben = register_and_login(client), register_and_login(client)
        assert client.get(f"/users/{me_id(client, ben)}", headers=ana).status_code == 403
        assert "permission_denied was not stored" in caplog.text
