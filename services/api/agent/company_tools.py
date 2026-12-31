"""The agent as a client of the MCP server mcps/company-tools. It is its only way to the tickets and the stock.

The agent has its own account in the login provider (OAuth, client credentials), and it asks only for
permission to read. If a mistake or a trick made it try to change a ticket, the server would refuse.
"""

from __future__ import annotations

import asyncio
import os
import time
from collections.abc import Generator
from functools import lru_cache

import httpx
from langchain_core.tools import BaseTool
from langchain_mcp_adapters.client import MultiServerMCPClient

SERVER = "company-tools"
SCOPES = "mcp:tools incidents:read inventory:read"  # and not incidents:write


class NotConfigured(Exception):
    pass


class ToolRefused(Exception):
    """The server answered with one of its error codes (mcps/company-tools/README.md)."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


class ClientCredentials(httpx.Auth):
    """Asks the login provider for a token, keeps it until it is about to expire, and adds it to every request."""

    requires_response_body = True

    def __init__(self, token_url: str, client_id: str, client_secret: str) -> None:
        self._ask = {"url": token_url, "auth": (client_id, client_secret)}
        self._token, self._ends = "", 0.0

    def auth_flow(self, request: httpx.Request) -> Generator[httpx.Request, httpx.Response, None]:
        if time.monotonic() >= self._ends:
            yield from self._renew()
        request.headers["Authorization"] = f"Bearer {self._token}"
        if (yield request).status_code == 401:  # for example, the provider changed its keys
            yield from self._renew()
            request.headers["Authorization"] = f"Bearer {self._token}"
            yield request

    def _renew(self) -> Generator[httpx.Request, httpx.Response, None]:
        ask = httpx.Request("POST", self._ask["url"], data={"grant_type": "client_credentials", "scope": SCOPES})
        response = yield next(httpx.BasicAuth(*self._ask["auth"]).auth_flow(ask))
        response.raise_for_status()
        answer = response.json()
        self._token, self._ends = answer["access_token"], time.monotonic() + answer["expires_in"] - 30


@lru_cache
def _client() -> MultiServerMCPClient:
    values = {name: os.getenv(name, "").strip() for name in ("MCP_URL", "OAUTH_TOKEN_URL", "MCP_CLIENT_ID", "MCP_CLIENT_SECRET")}
    if missing := [name for name, value in values.items() if not value]:
        raise NotConfigured(", ".join(missing))
    return MultiServerMCPClient({SERVER: {
        "transport": "streamable_http", "url": values["MCP_URL"],
        "auth": ClientCredentials(values["OAUTH_TOKEN_URL"], values["MCP_CLIENT_ID"], values["MCP_CLIENT_SECRET"])}})


_tools: dict[str, BaseTool] = {}  # what the server offers, asked once


def forget() -> None:
    """Start again: with other settings, or because the server may have changed."""
    _client.cache_clear()
    _tools.clear()


async def _call(name: str, arguments: dict) -> dict:
    if name not in _tools:
        _tools.update({tool.name: tool for tool in await _client().get_tools(server_name=SERVER)})
    message = await _tools[name].ainvoke({"type": "tool_call", "id": "1", "name": name, "args": arguments})
    if message.status == "error":
        text = message.content if isinstance(message.content, str) else message.content[0]["text"]
        raise ToolRefused(text.split(":")[0])
    return message.artifact["structured_content"]


def call(name: str, arguments: dict, seconds: float) -> dict:
    """Use a tool of the server, with a time limit. The steps of the graph are not async, so this waits."""
    try:
        return asyncio.run(asyncio.wait_for(_call(name, arguments), seconds))
    except ToolRefused:
        raise
    except Exception:
        _tools.clear()  # next time, ask again for the tools
        raise
