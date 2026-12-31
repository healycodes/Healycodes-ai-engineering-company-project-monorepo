import itertools
import os
import tempfile

import pytest

# Every test session gets its own TinyDB files and settings, never the real data/ folder or .env.
_tmp = tempfile.mkdtemp()
os.environ["SUPPLIERS_DB_PATH"] = os.path.join(_tmp, "suppliers.json")
os.environ["AUTH_DB_PATH"] = os.path.join(_tmp, "auth.json")
os.environ["INCIDENTS_DB_PATH"] = os.path.join(_tmp, "incidents.json")
os.environ["AGENT_DB_PATH"] = os.path.join(_tmp, "agent.sqlite")
os.environ["JWT_SECRET_KEY"] = "test-secret-key-not-for-production-0123456789"
os.environ["ACCESS_TOKEN_EXPIRE_MINUTES"] = "30"
os.environ["DATABASE_URL"] = ""  # tests never touch the real Supabase, even if a developer .env has it
os.environ["MCP_URL"] = ""  # nor a real MCP server
os.environ["RESEND_API_KEY"] = ""  # tests never send real email, even if a developer .env has a key
os.environ["RESET_TOKEN_EXPIRE_MINUTES"] = "30"

_emails = itertools.count(1)


def register_and_login(client, email: str | None = None, password: str = "correct-horse-1", **profile) -> dict:
    """Create a user through the API and return Authorization headers for it."""
    email = email or f"user{next(_emails)}@nexova.dev"
    res = client.post("/users", json={"email": email, "password": password, **profile})
    assert res.status_code == 201, res.text
    token = client.post("/auth/login", json={"email": email, "password": password}).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def auth_headers():
    from fastapi.testclient import TestClient

    from main import app

    with TestClient(app) as c:
        return register_and_login(c)


# ----------------------------------------------------------------- shared by the auth test modules

SECRET = os.environ["JWT_SECRET_KEY"]
PASSWORD = "correct-horse-1"
FORGOT_MESSAGE = "If that address is registered, you'll receive a link shortly."


@pytest.fixture
def client(tmp_path, monkeypatch):
    """A fresh, empty auth and supplier database for each test."""
    import database
    from fastapi.testclient import TestClient

    from main import app

    monkeypatch.setenv("AUTH_DB_PATH", str(tmp_path / "auth.json"))
    monkeypatch.setenv("SUPPLIERS_DB_PATH", str(tmp_path / "suppliers.json"))
    database.close_db()
    with TestClient(app) as c:
        yield c
    database.close_db()


@pytest.fixture
def outbox(monkeypatch):
    """Capture emails instead of calling Resend."""
    import emailer

    sent: list[dict] = []
    monkeypatch.setattr(emailer, "send_email", lambda to, subject, html, text: sent.append(
        {"to": to, "subject": subject, "html": html, "text": text}))
    return sent


@pytest.fixture
def fresh_settings():
    """Re-read settings from the environment for this test, and again afterwards."""
    import config

    config.get_settings.cache_clear()
    yield
    config.get_settings.cache_clear()


def bearer(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def me_id(client, headers) -> int:
    return client.get("/auth/me", headers=headers).json()["id"]


def make_admin(client, email="admin@nexova.dev", password="admin-pass-123") -> dict:
    from users import service
    from users.models import Role, UserCreate

    service.create_user(UserCreate(email=email, password=password), role=Role.ADMIN)
    return bearer(client.post("/auth/login", json={"email": email, "password": password}).json()["access_token"])


def can_login(client, email, password) -> bool:
    return client.post("/auth/login", json={"email": email, "password": password}).status_code == 200


def reset_link(mail: dict) -> str:
    return next(line for line in mail["text"].splitlines() if "/reset-password?token=" in line).strip()


def reset_token(mail: dict) -> str:
    from urllib.parse import parse_qs, urlparse

    return parse_qs(urlparse(reset_link(mail)).query)["token"][0]
