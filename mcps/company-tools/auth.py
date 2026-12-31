"""Who can come in. OAuth 2.1 with MCP Auth: this server only checks tokens, it never makes them.

- The door (the middleware of MCP Auth): a signed token, not expired, of our login provider, made for
  this server, and with the scope `mcp:tools`. Without it there is a 401 or a 403, and no list of tools.
- Each tool: its own scope, checked in guard.py.
"""

from __future__ import annotations

from jwt import PyJWKClient
from mcpauth import MCPAuth
from mcpauth.config import AuthServerType
from mcpauth.exceptions import BearerAuthExceptionCode, MCPAuthBearerAuthException
from mcpauth.types import AuthInfo, ResourceServerConfig, ResourceServerMetadata
from mcpauth.utils import create_verify_jwt, fetch_server_config

DOOR = "mcp:tools"
INCIDENTS_READ = "incidents:read"
INCIDENTS_WRITE = "incidents:write"
INVENTORY_READ = "inventory:read"  # there is no "inventory:write", for anybody
SCOPES = [DOOR, INCIDENTS_READ, INCIDENTS_WRITE, INVENTORY_READ]


def create(resource: str, issuer_url: str) -> tuple[MCPAuth, type]:
    """MCP Auth with the settings that the login provider publishes, and its middleware for the door."""
    provider = fetch_server_config(issuer_url, type=AuthServerType.OIDC)
    mcp_auth = MCPAuth(protected_resources=ResourceServerConfig(metadata=ResourceServerMetadata(
        resource=resource, authorization_servers=[provider], scopes_supported=SCOPES,
        bearer_methods_supported=["header"], resource_name="Nexova company tools")))

    # The "jwt" mode of this version downloads the provider's keys in every request. This keeps them for 5 minutes.
    check_signature = create_verify_jwt(PyJWKClient(provider.metadata.jwks_uri, lifespan=300, timeout=5), leeway=10)

    def verify(token: str) -> AuthInfo:
        info = check_signature(token)
        # With its own function, MCP Auth leaves the issuer to it.
        if info.issuer != provider.metadata.issuer:
            raise MCPAuthBearerAuthException(BearerAuthExceptionCode.INVALID_ISSUER)
        if "exp" not in info.claims:
            raise MCPAuthBearerAuthException(BearerAuthExceptionCode.INVALID_TOKEN)
        return info

    door = mcp_auth.bearer_auth_middleware(verify, resource=resource, audience=resource, required_scopes=[DOOR])
    return mcp_auth, door
