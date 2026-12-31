"""Without a good token there is nothing: no call, and no list of tools either."""

import time

import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from conftest import RESOURCE

LIST = {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}
CALL = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "query_inventory", "arguments": {}}}


@pytest.mark.parametrize("message", [LIST, CALL])
@pytest.mark.parametrize("header, code", [
    (None, "missing_auth_header"), ("Basic abc", "invalid_auth_header_format"), ("Bearer nonsense", "invalid_token")])
def test_without_a_token(client, company, message, header, code):
    response = client.post("/mcp", json=message, headers={"Authorization": header} if header else {})
    assert (response.status_code, response.json()["error"]) == (401, code)
    assert "tools" not in response.text and company.calls == []


@pytest.mark.parametrize("claims, status, code", [
    ({"exp": int(time.time()) - 60}, 401, "invalid_token"),
    ({"exp": None}, 401, "invalid_token"),
    ({"key": rsa.generate_private_key(public_exponent=65537, key_size=2048)}, 401, "invalid_token"),
    ({"iss": "https://somebody-else.example"}, 401, "invalid_issuer"),
    ({"aud": "http://another-server/mcp"}, 401, "invalid_audience"),
    ({"aud": None}, 401, "invalid_audience"),
    ({"scope": "incidents:read inventory:read"}, 403, "missing_required_scopes")])
def test_a_token_that_is_not_good(rpc, claims, status, code):
    response = rpc("tools/list", **claims)
    assert (response.status_code, response.json()["error"]) == (status, code)


def test_a_client_without_a_token_is_told_where_to_get_one(client):
    header = client.post("/mcp", json=LIST).headers["www-authenticate"]
    address = "http://testserver/.well-known/oauth-protected-resource/mcp"
    assert address in header
    metadata = client.get(address).json()
    assert metadata["resource"] == RESOURCE and metadata["authorization_servers"]
    assert "inventory:read" in metadata["scopes_supported"] and "inventory:write" not in metadata["scopes_supported"]


@pytest.mark.parametrize("origin, allowed", [("https://playground.example", True), ("https://evil.example", False)])
def test_only_the_web_pages_of_the_list_can_read_the_answers(client, origin, allowed):
    response = client.options("/mcp", headers={"Origin": origin, "Access-Control-Request-Method": "POST"})
    assert (response.headers.get("access-control-allow-origin") == origin) is allowed


def test_health_says_nothing_else(client):
    assert client.get("/health").json() == {"status": "ok"}
