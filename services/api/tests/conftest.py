import itertools
import os
import tempfile

import pytest

# Every test session gets its own TinyDB files and settings, never the real data/ folder or .env.
_tmp = tempfile.mkdtemp()
os.environ["SUPPLIERS_DB_PATH"] = os.path.join(_tmp, "suppliers.json")
os.environ["AUTH_DB_PATH"] = os.path.join(_tmp, "auth.json")
os.environ["INCIDENTS_DB_PATH"] = os.path.join(_tmp, "incidents.json")
os.environ["JWT_SECRET_KEY"] = "test-secret-key-not-for-production-0123456789"
os.environ["ACCESS_TOKEN_EXPIRE_MINUTES"] = "30"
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
