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
        # Password reset links: 15 to 60 minutes.
        self.reset_token_expire_minutes = min(60, max(15, int(os.getenv("RESET_TOKEN_EXPIRE_MINUTES", "30"))))
        # Email (Resend). Without RESEND_API_KEY the reset link is written to the server log instead.
        self.resend_api_key = os.getenv("RESEND_API_KEY", "").strip()
        self.email_from = os.getenv("EMAIL_FROM", "Nexova <onboarding@resend.dev>").strip()
        # Where reset links point when the request doesn't come from a known frontend.
        self.frontend_url = os.getenv("FRONTEND_URL", "http://localhost:3001").rstrip("/")
        # Where telemetry events are sent. Declared for services that will need it; nothing is redirected yet.
        self.telemetry_endpoint = os.getenv("TELEMETRY_ENDPOINT", "").strip()
        self.allowed_origins = [
            o.strip().rstrip("/")
            for o in os.getenv("CORS_ORIGINS", "http://localhost:3000,http://localhost:3001,http://localhost:3002").split(",")
            if o.strip()
        ]


@lru_cache
def get_settings() -> Settings:
    return Settings()
