"""A real door: MCP Auth reads this small login provider over HTTP, and the tokens are really signed.
Only Nexova's API is fake, and it answers as the real one."""

import json
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from starlette.testclient import TestClient

import auth
from company_api import CompanyApi
from server import build_app

RESOURCE = "http://testserver/mcp"
KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
ALL = "mcp:tools incidents:read incidents:write inventory:read"


@pytest.fixture(scope="session")
def issuer():
    class Provider(BaseHTTPRequestHandler):
        def do_GET(self):
            base = f"http://127.0.0.1:{self.server.server_port}"
            body = {"keys": [{**json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(KEY.public_key())), "kid": "k1", "use": "sig", "alg": "RS256"}]} \
                if self.path == "/jwks" else {
                    "issuer": base, "authorization_endpoint": f"{base}/auth", "token_endpoint": f"{base}/token", "jwks_uri": f"{base}/jwks",
                    "response_types_supported": ["code"], "grant_types_supported": ["authorization_code"],
                    "code_challenge_methods_supported": ["S256"]}
            self.send_response(200)
            self.end_headers()
            self.wfile.write(json.dumps(body).encode())

        def log_message(self, *_):
            pass

    server = HTTPServer(("127.0.0.1", 0), Provider)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


@pytest.fixture
def token(issuer):
    def make(scope=ALL, key=KEY, **claims):
        now = int(time.time())
        payload = {"iss": issuer, "sub": "service-1", "azp": "tester", "aud": RESOURCE, "scope": scope, "iat": now, "exp": now + 300, **claims}
        return jwt.encode({k: v for k, v in payload.items() if v is not None}, key, algorithm="RS256", headers={"kid": "k1"})
    return make


class Company:
    """What the fake API was asked, and its data."""

    def __init__(self):
        self.calls, self.down, self.sessions = [], False, 0
        self.incidents = {n: {"id": n, "title": "Mr. Secret can't log in", "description": "Call 555-0100", "category": "technical_failure",
                              "status": status, "origin": "customer", "branch": "miami_office", "created_at": "2026-12-01T10:00:00Z",
                              "updated_at": "2026-12-02T10:00:00Z"} for n, status in ((3, "open"), (2, "resolved"), (1, "in_progress"))}
        self.products = [{"id": n, "name": name, "sku": sku, "category": "peripherals", "office": office, "minimum_stock": 5, "current_stock": stock}
                         for n, name, sku, office, stock in ((1, "USB-C Hub", "NXV-PER-002", "Miami", 17), (2, "Ergonomic mouse", "NXV-PER-001", "Valencia", 40))]

    def __call__(self, request: httpx.Request) -> httpx.Response:
        path, body = request.url.path, json.loads(request.content or b"null")
        if self.down:
            raise httpx.ConnectError("refused by 10.0.0.7")
        if path == "/auth/login":
            self.sessions += 1
            return httpx.Response(200, json={"access_token": f"session-{self.sessions}"})
        self.calls.append((request.method, path, body))
        if request.headers["authorization"] != f"Bearer session-{self.sessions}":
            return httpx.Response(401, json={"detail": "Your session has expired. Log in again."})
        if path == "/inventory/products":
            office = request.url.params.get("office")
            return httpx.Response(200, json=[p for p in self.products if office in (None, p["office"])])
        if path == "/api/incidents" and request.method == "POST":
            self.incidents[9] = {**self.incidents[3], **body, "id": 9, "status": "open"}
            return httpx.Response(201, json=self.incidents[9])
        if path == "/api/incidents":
            wanted = request.url.params
            return httpx.Response(200, json=[row for row in self.incidents.values() if all(row[k] == v for k, v in wanted.items())])
        number = path.removeprefix("/api/incidents/").removesuffix("/status")
        row = self.incidents.get(1 if number == "imported/NXV-000482" else int(number) if number.isdigit() else 0)
        if row is None:
            return httpx.Response(404, json={"detail": f"Incident {number} not found."})
        if request.method == "PATCH":
            if row["status"] == "resolved":
                message = "A resolved incident can't change."
                return httpx.Response(400, json={"detail": {"message": message, "errors": [{"field": "status", "message": message}]}})
            row["status"] = body["status"]
        return httpx.Response(200, json=row)


@pytest.fixture
def company():
    return Company()


@pytest.fixture
def client(issuer, company):
    mcp_auth, door = auth.create(RESOURCE, issuer)
    api = CompanyApi("http://api", "mcp@nexova.dev", "a-password", transport=httpx.MockTransport(company))
    with TestClient(build_app(mcp_auth, door, api, ("https://playground.example",))) as http:
        yield http


@pytest.fixture
def rpc(client, token):
    """One MCP message. By default with a token that can do everything."""
    def send(method, params=None, **claims):
        return client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}}, headers={
            "Authorization": f"Bearer {token(**claims)}", "Accept": "application/json, text/event-stream", "MCP-Protocol-Version": "2025-06-18"})
    return send


@pytest.fixture
def call(rpc):
    """A tool call: what it returned, or the code of its error."""
    def send(name, arguments=None, **claims):
        result = rpc("tools/call", {"name": name, "arguments": arguments or {}}, **claims).json()["result"]
        body = result["structuredContent"]
        if result.get("isError"):
            assert result["content"][0]["text"].startswith(body["error"]["code"])
            return body["error"]["code"]
        return body
    return send
