"""Settings read from environment variables (and services/api/.env if present).

Nothing secret is hardcoded: JWT_SECRET_KEY must come from the environment.
"""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent / ".env")


class Settings:
    def __init__(self) -> None:
        secret = os.getenv("JWT_SECRET_KEY", "").strip()
        if not secret:
            raise RuntimeError(
                "JWT_SECRET_KEY is not set. Copy services/api/.env.example to services/api/.env and set a long random "
                'value, e.g. python -c "import secrets; print(secrets.token_urlsafe(48))"'
            )
        self.jwt_secret_key = secret
        self.jwt_algorithm = os.getenv("JWT_ALGORITHM", "HS256")
        self.access_token_expire_minutes = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30"))


@lru_cache
def get_settings() -> Settings:
    return Settings()
