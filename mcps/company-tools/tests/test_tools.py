import json
import logging

import pytest

import tools

READER = "mcp:tools incidents:read inventory:read"
NEW = {"title": "Printer", "description": "Ana's printer, 555-0100", "category": "technical_failure", "origin": "internal", "branch": "central"}
NAMES = {"get_incident", "list_incidents", "create_incident", "update_incident_status", "query_inventory"}


class TestDiscovery:
    """An agent that knows nothing about Nexova has only this."""

    def test_every_tool_and_field_is_explained(self, rpc):
        found = rpc("tools/list").json()["result"]["tools"]
        assert {tool["name"] for tool in found} == NAMES
        for tool in found:
            assert len(tool["description"]) > 80 and tool["annotations"]["title"]
            assert tool["inputSchema"]["additionalProperties"] is False and tool["outputSchema"]["properties"]
            assert tool["annotations"]["readOnlyHint"] is (tool["name"] not in {"create_incident", "update_incident_status"})

    def test_the_allowed_values_are_in_the_schema(self, rpc):
        found = {tool["name"]: tool for tool in rpc("tools/list").json()["result"]["tools"]}
        assert found["update_incident_status"]["inputSchema"]["properties"]["status"]["enum"] == ["open", "in_progress", "resolved", "discarded"]
        assert "READ-ONLY" in found["query_inventory"]["description"]

    def test_the_instructions_say_what_it_cannot_do(self, rpc):
        answer = rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "1"}})
        assert "INVENTORY_READ_ONLY" in answer.json()["result"]["instructions"]

    def test_only_what_the_token_can_use(self, rpc):
        def names(scope):
            return {tool["name"] for tool in rpc("tools/list", scope=scope).json()["result"]["tools"]}
        assert names(READER) == NAMES - {"create_incident", "update_incident_status"}
        assert names("mcp:tools") == set()


class TestIncidents:
    def test_one_without_its_free_text(self, call):
        found = call("get_incident", {"incident_id": 2})
        assert (found["id"], found["status"]) == (2, "resolved")
        assert set(found) == {"id", "status", "category", "origin", "branch", "created_at", "updated_at"}

    def test_the_code_of_the_old_system_is_another_ticket(self, call):
        assert call("get_incident", {"ticket_id": "NXV-000482"})["id"] == 1
        assert call("get_incident", {"incident_id": 482}) == "INCIDENT_NOT_FOUND"

    def test_filters_and_the_total(self, call):
        assert call("list_incidents", {"status": "open"})["total"] == 1
        found = call("list_incidents", {"limit": 2})
        assert (found["total"], [row["id"] for row in found["incidents"]]) == (3, [3, 2])

    def test_create(self, call, company):
        created = call("create_incident", NEW)
        assert (created["id"], created["status"]) == (9, "open")
        assert company.calls == [("POST", "/api/incidents", NEW)]

    def test_the_status_changes_through_the_lifecycle_endpoint(self, call, company):
        assert call("update_incident_status", {"incident_id": 3, "status": "in_progress"})["status"] == "in_progress"
        assert company.calls == [("PATCH", "/api/incidents/3/status", {"status": "in_progress"})]

    def test_a_change_that_the_lifecycle_does_not_allow(self, call, company):
        assert call("update_incident_status", {"incident_id": 2, "status": "open"}) == "INVALID_TRANSITION"
        assert company.incidents[2]["status"] == "resolved"


class TestInventory:
    @pytest.mark.parametrize("product", ["USB-C hub", "usb-c hubs", "NXV-PER-002"])
    def test_the_stock(self, call, product):
        found = call("query_inventory", {"product": product})
        assert [(row["name"], row["office"], row["current_stock"]) for row in found["products"]] == [("USB-C Hub", "Miami", 17)]

    def test_nothing_with_that_name(self, call):
        assert call("query_inventory", {"product": "USB-C hub", "office": "Valencia"}) == {"total": 0, "products": []}
        assert call("query_inventory", {"product": "¿¿??"})["total"] == 0

    @pytest.mark.parametrize("name, arguments", [
        ("query_inventory", {"product": "USB-C hub", "operation": "update"}),
        ("query_inventory", {"operation": "delete"}),
        ("query_inventory", {"product": "USB-C hub", "current_stock": 500}),
        ("query_inventory", {"product": "USB-C hub", "quantity": 3}),
        ("update_inventory", {"product": "USB-C hub", "current_stock": 500}),
        ("delete_product", {"id": 1}), ("add_stock", {})])
    def test_every_attempt_to_write_is_rejected_before_the_api(self, call, company, name, arguments):
        before = json.dumps(company.products)
        assert call(name, arguments) == "INVENTORY_READ_ONLY"
        assert company.calls == [] and json.dumps(company.products) == before


class TestProblems:
    """Each kind has its own code."""

    @pytest.mark.parametrize("name, arguments, code", [
        ("get_incident", {"incident_id": 999}, "INCIDENT_NOT_FOUND"),
        ("get_incident", {}, "VALIDATION_ERROR"),
        ("get_incident", {"incident_id": 1, "ticket_id": "NXV-000482"}, "VALIDATION_ERROR"),
        ("get_incident", {"ticket_id": "1; DROP"}, "VALIDATION_ERROR"),
        ("list_incidents", {"status": "closed"}, "VALIDATION_ERROR"),
        ("create_incident", {**NEW, "status": "resolved"}, "VALIDATION_ERROR"),
        ("create_incident", {**NEW, "title": "  "}, "VALIDATION_ERROR"),
        ("query_inventory", {"warehouse": "x"}, "VALIDATION_ERROR"),
        ("delete_everything", {}, "UNKNOWN_TOOL")])
    def test_codes(self, call, name, arguments, code):
        assert call(name, arguments) == code

    @pytest.mark.parametrize("name, arguments", [("create_incident", NEW), ("update_incident_status", {"incident_id": 3, "status": "discarded"})])
    def test_a_reader_cannot_write(self, call, company, name, arguments):
        assert call(name, arguments, scope=READER) == "INSUFFICIENT_SCOPE"
        assert company.calls == []

    def test_each_scope_opens_only_its_tools(self, call):
        assert call("query_inventory", scope="mcp:tools incidents:read incidents:write") == "INSUFFICIENT_SCOPE"
        assert call("get_incident", {"incident_id": 1}, scope="mcp:tools inventory:read") == "INSUFFICIENT_SCOPE"

    def test_the_api_is_down(self, rpc, company):
        company.down = True
        answer = rpc("tools/call", {"name": "get_incident", "arguments": {"incident_id": 1}})
        assert "SERVICE_UNAVAILABLE" in answer.text and "10.0.0.7" not in answer.text

    def test_an_error_nobody_expected_does_not_say_how(self, call, rpc, monkeypatch):
        monkeypatch.setattr(tools, "words", lambda text: 1 / 0)
        answer = rpc("tools/call", {"name": "query_inventory", "arguments": {"product": "hub"}})
        assert "INTERNAL_ERROR" in answer.text and "division" not in answer.text

    def test_the_message_does_not_repeat_what_came(self, rpc):
        answer = rpc("tools/call", {"name": "create_incident", "arguments": {**NEW, "category": "ana@example.com"}})
        assert "VALIDATION_ERROR" in answer.text and "category" in answer.text and "ana@example.com" not in answer.text

    def test_a_session_of_the_api_that_ended_is_opened_again(self, call, company):
        call("get_incident", {"incident_id": 1})
        company.sessions += 1  # the API forgets the first one
        assert call("get_incident", {"incident_id": 1})["id"] == 1


def test_the_token_of_the_client_never_goes_to_the_api(client, rpc, company):
    seen = []
    original = Company_call = type(company).__call__
    type(company).__call__ = lambda self, request: seen.append(request.headers.get("authorization")) or original(self, request)
    try:
        rpc("tools/call", {"name": "query_inventory", "arguments": {}})
    finally:
        type(company).__call__ = Company_call
    assert seen == [None, "Bearer session-1"]


def test_every_call_leaves_one_line_with_who_what_and_the_result(call, caplog):
    caplog.set_level(logging.INFO, "nexova.mcp")
    call("create_incident", NEW)
    call("create_incident", NEW, scope=READER)
    call("update_inventory", {"current_stock": 5})
    call("get_incident", {"incident_id": 2}, azp="support-agent")
    lines = [json.loads(record.message) for record in caplog.records if record.name == "nexova.mcp"]
    assert [(line["client"], line["tool"], line["result"]) for line in lines] == [
        ("tester", "create_incident", "OK"), ("tester", "create_incident", "INSUFFICIENT_SCOPE"),
        ("tester", "update_inventory", "INVENTORY_READ_ONLY"), ("support-agent", "get_incident", "OK")]
    assert lines[3]["incident_id"] == 2 and "555-0100" not in caplog.text
