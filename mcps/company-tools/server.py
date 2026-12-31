"""Nexova's company tools as an MCP server, over Streamable HTTP.

    uv run python server.py

It ends with 2 if a setting is missing, and with 3 if the login provider doesn't answer.
"""

from __future__ import annotations

import logging
import os
import sys
import time

import uvicorn
from fastmcp import FastMCP
from mcpauth import MCPAuth
from mcpauth.exceptions import MCPAuthException
from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.middleware.cors import CORSMiddleware
from starlette.responses import JSONResponse
from starlette.routing import Mount, Route

import auth
import settings
import tools
from company_api import CompanyApi
from guard import Guard

log = logging.getLogger("nexova.mcp")
MISSING_SETTINGS, NO_LOGIN_PROVIDER = 2, 3  # exit codes


def build_app(mcp_auth: MCPAuth, door: type, api: CompanyApi, cors_origins: tuple[str, ...] = ()) -> Starlette:
    mcp = FastMCP("Nexova company tools", version="0.1.0", instructions=tools.INSTRUCTIONS,
                  middleware=[Guard(lambda: mcp_auth.auth_info)])
    tools.register(mcp, api)
    # Stateless: every request brings its token, and any copy of the server can answer it.
    # The Host check protects servers without a login from web pages. Here the token does that.
    inside = mcp.http_app(path="/mcp", stateless_http=True, json_response=True, host_origin_protection=False)

    async def health(_):
        return JSONResponse({"status": "ok"})

    return Starlette(
        routes=[
            Route("/health", health),  # no data: only for Docker
            *mcp_auth.resource_metadata_router().routes,  # /.well-known/oauth-protected-resource/mcp
            Mount("/", app=inside, middleware=[Middleware(door)]),
        ],
        middleware=[Middleware(CORSMiddleware, allow_origins=list(cors_origins), allow_methods=["GET", "POST", "DELETE"],
                               allow_headers=["*"], expose_headers=["WWW-Authenticate", "Mcp-Session-Id"])],
        lifespan=inside.lifespan,
    )


def connect_to_login_provider(resource: str, issuer_url: str, attempts: int = 30) -> tuple[MCPAuth, type]:
    """The provider can need a minute to start, for example with docker compose."""
    for attempt in range(1, attempts + 1):
        try:
            return auth.create(resource, issuer_url)
        except (MCPAuthException, OSError) as error:
            if attempt == attempts:
                raise
            log.warning("The login provider doesn't answer yet (%s). Attempt %s of %s.", type(error).__name__, attempt, attempts)
            time.sleep(3)
    raise AssertionError


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    for library in ("httpx", "mcp"):
        logging.getLogger(library).setLevel(logging.WARNING)
    # It writes the whole error of every tool that fails. guard.py already writes one line, without data.
    logging.getLogger("fastmcp").setLevel(logging.CRITICAL)
    try:
        config = settings.load()
    except settings.MissingSettings as problem:
        print(problem, file=sys.stderr)
        sys.exit(MISSING_SETTINGS)
    try:
        mcp_auth, door = connect_to_login_provider(config.resource, config.issuer_url)
    except (MCPAuthException, OSError):
        print("The login provider doesn't answer. Check OAUTH_ISSUER_URL.", file=sys.stderr)
        sys.exit(NO_LOGIN_PROVIDER)
    api = CompanyApi(config.api_url, config.api_email, config.api_password)
    uvicorn.run(build_app(mcp_auth, door, api, config.cors_origins), host=os.getenv("MCP_HOST", "127.0.0.1"),
                port=int(os.getenv("MCP_PORT") or 8765), log_level="warning")


if __name__ == "__main__":
    main()
