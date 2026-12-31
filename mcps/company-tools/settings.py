"""Settings from the environment (and from .env in this folder, if there is one)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


class MissingSettings(Exception):
    pass


@dataclass(frozen=True)
class Settings:
    resource: str  # the public address of this server. A token must be made for it (its audience)
    issuer_url: str  # where this server finds the login provider
    api_url: str
    api_email: str
    api_password: str
    cors_origins: tuple[str, ...]


def load() -> Settings:
    load_dotenv(Path(__file__).resolve().parent / ".env")
    values = {name: os.getenv(name, "").strip() for name in ("OAUTH_ISSUER_URL", "MCP_API_EMAIL", "MCP_API_PASSWORD")}
    if missing := [name for name, value in values.items() if not value]:
        raise MissingSettings(f"Set {', '.join(missing)}. See .env.example.")
    return Settings(
        resource=(os.getenv("MCP_RESOURCE") or "http://localhost:8765/mcp").rstrip("/"),
        issuer_url=values["OAUTH_ISSUER_URL"].rstrip("/"),
        api_url=(os.getenv("NEXOVA_API_URL") or "http://localhost:8000").rstrip("/"),
        api_email=values["MCP_API_EMAIL"],
        api_password=values["MCP_API_PASSWORD"],
        cors_origins=tuple(o.strip() for o in os.getenv("MCP_CORS_ORIGINS", "").split(",") if o.strip()),
    )
