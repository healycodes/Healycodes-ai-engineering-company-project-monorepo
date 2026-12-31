"""The agent as an MCP client, over HTTP: a small MCP server and a small login provider, both real."""

import ast
import socket
import threading
import time
from pathlib import Path
from typing import get_args

import pytest
import uvicorn
from mcp.server.fastmcp import FastMCP
from mcp.types import CallToolResult, TextContent
from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Mount, Route

from agent import company_tools
from agent.company_tools import SCOPES, ToolRefused, call
from incidents import models
from schemas import Office

AGENT = Path(company_tools.__file__).parent
SERVER_CODE = Path(__file__).resolve().parents[3] / "mcps" / "company-tools" / "tools.py"


@pytest.fixture
def world(monkeypatch):
    """`logins` are the requests for a token, `good` is the token that the server accepts."""
    state = {"logins": [], "good": "token-1", "lists": 0}
    mcp = FastMCP("fake", stateless_http=True, json_response=True)

    @mcp.tool()
    def get_incident(incident_id: int) -> CallToolResult:
        if incident_id == 7:
            time.sleep(1)
        if incident_id != 2:
            return CallToolResult(isError=True, content=[TextContent(type="text", text="INCIDENT_NOT_FOUND: Incident 9 not found.")],
                                  structuredContent={"error": {"code": "INCIDENT_NOT_FOUND"}})
        return CallToolResult(content=[TextContent(type="text", text="{}")], structuredContent={"id": 2, "status": "open"})

    async def token(request):
        form = await request.form()
        state["logins"].append((request.headers["authorization"], form["grant_type"], form["scope"]))
        return JSONResponse({"access_token": state["good"], "expires_in": 300, "token_type": "Bearer"})

    inside = mcp.streamable_http_app()

    async def door(scope, receive, send):
        headers = dict(scope["headers"])
        if headers.get(b"authorization") != f"Bearer {state['good']}".encode():
            return await JSONResponse({"error": "invalid_token"}, 401)(scope, receive, send)
        await inside(scope, receive, send)

    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]
    app = Starlette(routes=[Route("/token", token, methods=["POST"]), Mount("/", door)],
                    lifespan=lambda _: mcp.session_manager.run())
    server = uvicorn.Server(uvicorn.Config(app, port=port, log_config=None))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    while not server.started:
        time.sleep(0.01)
    for name, value in {"MCP_URL": f"http://127.0.0.1:{port}/mcp", "OAUTH_TOKEN_URL": f"http://127.0.0.1:{port}/token",
                        "MCP_CLIENT_ID": "nexova-support-agent", "MCP_CLIENT_SECRET": "not-a-real-secret"}.items():
        monkeypatch.setenv(name, value)
    company_tools.forget()
    yield state
    company_tools.forget()
    server.should_exit = True
    thread.join(5)


def test_it_logs_in_once_and_uses_the_tool(world):
    assert call("get_incident", {"incident_id": 2}, 5) == {"id": 2, "status": "open"}
    assert call("get_incident", {"incident_id": 2}, 5) == {"id": 2, "status": "open"}
    [(credentials, grant, scope)] = world["logins"]
    assert credentials.startswith("Basic ") and (grant, scope) == ("client_credentials", SCOPES)


def test_it_never_asks_for_permission_to_write():
    assert "write" not in SCOPES


def test_a_token_that_is_not_good_anymore(world):
    call("get_incident", {"incident_id": 2}, 5)
    world["good"] = "token-2"
    assert call("get_incident", {"incident_id": 2}, 5)["id"] == 2
    assert len(world["logins"]) == 2


def test_the_code_of_the_error(world):
    with pytest.raises(ToolRefused) as refused:
        call("get_incident", {"incident_id": 9}, 5)
    assert refused.value.code == "INCIDENT_NOT_FOUND"


def test_a_server_that_hangs(world):
    call("get_incident", {"incident_id": 2}, 5)
    start = time.perf_counter()
    with pytest.raises(Exception):
        call("get_incident", {"incident_id": 7}, 0.3)
    assert time.perf_counter() - start < 0.9
    assert call("get_incident", {"incident_id": 2}, 5)["id"] == 2


def test_without_settings(monkeypatch):
    monkeypatch.setenv("MCP_URL", "")
    company_tools.forget()
    with pytest.raises(company_tools.NotConfigured, match="MCP_URL"):
        call("get_incident", {"incident_id": 2}, 5)


def test_the_agent_has_no_other_way_to_the_tickets_or_the_stock():
    """Only the server reads the services. From the API, the agent uses types."""
    for file in AGENT.glob("*.py"):
        for node in ast.walk(ast.parse(file.read_text(encoding="utf-8"))):
            if isinstance(node, ast.ImportFrom):
                names = {f"{node.module}.{alias.name}" for alias in node.names} | {node.module}
            elif isinstance(node, ast.Import):
                names = {alias.name for alias in node.names}
            else:
                continue
            assert not {name for name in names if name.startswith(("incidents.service", "inventory", "database"))}, file.name


def test_the_server_uses_the_same_values_as_the_api():
    """They are two programs, so the lists are written twice."""
    found = {node.targets[0].id: tuple(value.value for value in node.value.slice.elts)
             for node in ast.parse(SERVER_CODE.read_text(encoding="utf-8")).body
             if isinstance(node, ast.Assign) and isinstance(node.value, ast.Subscript) and getattr(node.value.value, "id", "") == "Literal"}
    assert found == {"Status": get_args(models.Status), "Origin": get_args(models.Origin), "Category": get_args(models.Category),
                     "Branch": get_args(models.Branch), "Office": tuple(office.value for office in Office)}
