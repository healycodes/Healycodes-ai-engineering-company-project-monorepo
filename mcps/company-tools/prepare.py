"""Get .env at the repository root ready for `docker compose up`. From the root: python3 mcps/company-tools/prepare.py

It makes the secrets that are still empty, and in a Codespace it finds the public address of the server.
It never changes a value that is already there, and it doesn't show any.
"""

import os
import re
import secrets
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SECRETS = ("JWT_SECRET_KEY", "KEYCLOAK_ADMIN_PASSWORD", "SUPPORT_AGENT_CLIENT_SECRET", "MCP_TESTER_CLIENT_SECRET", "MCP_API_PASSWORD")
SHARED = ("DATABASE_URL", "LLM_API_KEY")  # from services/api/.env


def public_address(environment: dict) -> str:
    """The address that GitHub gives to port 8765 of a Codespace, or this machine."""
    if name := environment.get("CODESPACE_NAME"):
        domain = environment.get("GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN") or "app.github.dev"
        return f"https://{name}-8765.{domain}/mcp"
    return "http://localhost:8765/mcp"


def prepare(text: str, example: str, address: str, api_settings: str = "") -> tuple[str, list[str]]:
    """The new text of .env, and the names that were filled in."""
    values = dict(re.findall(r"^([A-Z_]+)=(.*)$", text, re.MULTILINE))
    # What you already wrote to run the API without Docker, so you don't have to write it again.
    known = {name: value for name, value in re.findall(r"^([A-Z_]+)=(.*)$", api_settings, re.MULTILINE) if name in SHARED}
    wanted = known | {name: secrets.token_urlsafe(32) for name in SECRETS} | {"MCP_RESOURCE": address}
    # The rest of the new settings, with the value of the example.
    wanted = dict(re.findall(r"^((?:MCP|KEYCLOAK|SUPPORT_AGENT)[A-Z_]*)=(.*)$", example, re.MULTILINE)) | wanted
    filled = []
    for name, value in wanted.items():
        if values.get(name, "").strip() or not value:
            continue
        line = f"{name}={value}"
        text = re.sub(rf"^{name}=.*$", line, text, flags=re.MULTILINE) if name in values else f"{text.rstrip()}\n{line}\n"
        filled.append(name)
    return text, filled


def main() -> None:
    env, example = ROOT / ".env", (ROOT / ".env.example").read_text(encoding="utf-8")
    api_env = ROOT / "services" / "api" / ".env"
    text, filled = prepare(env.read_text(encoding="utf-8") if env.exists() else example, example, public_address(dict(os.environ)),
                           api_env.read_text(encoding="utf-8") if api_env.exists() else "")
    env.write_text(text, encoding="utf-8")
    env.chmod(0o600)
    print(f"Filled in .env: {', '.join(filled)}" if filled else ".env already has everything.")
    print("Address of the MCP server:", re.search(r"^MCP_RESOURCE=(.*)$", text, re.MULTILINE)[1])


if __name__ == "__main__":
    main()
