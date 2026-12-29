"""Authentication, users, profiles and route protection."""

from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from jose import jwt

import database
from conftest import register_and_login
from main import app
from users import service
from users.models import Role, UserCreate


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("AUTH_DB_PATH", str(tmp_path / "auth.json"))
    monkeypatch.setenv("SUPPLIERS_DB_PATH", str(tmp_path / "suppliers.json"))
    database.close_db()
    with TestClient(app) as c:
        yield c
    database.close_db()


def make_admin(client, email="admin@nexova.dev", password="admin-pass-123") -> dict:
    service.create_user(UserCreate(email=email, password=password), role=Role.ADMIN)
    token = client.post("/auth/login", json={"email": email, "password": password}).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def me_id(client, headers) -> int:
    return client.get("/auth/me", headers=headers).json()["id"]


# ----------------------------------------------------------------- registration and storage

def test_register_creates_user_and_profile_with_default_role(client):
    res = client.post("/users", json={"email": "Ana@Nexova.dev", "password": "s3cret-pass",
                                      "name": "Ana López", "phone": "+34 600 000 000", "address": "Valencia"})
    assert res.status_code == 201
    body = res.json()
    assert body["email"] == "ana@nexova.dev" and body["role"] == "user" and body["is_active"] is True
    assert "password" not in str(body) and "hashed_password" not in body
    # name/contact data live on Profile, not on User
    raw_user = database.users_table().get(doc_id=body["id"])
    assert set(raw_user) == {"email", "hashed_password", "is_active", "role", "created_at"}
    profile = database.profiles_table().all()[0]
    assert profile["user_id"] == body["id"] and profile["name"] == "Ana López"


def test_password_is_hashed_never_plain(client):
    client.post("/users", json={"email": "b@nexova.dev", "password": "plain-text-pw"})
    stored = database.users_table().all()[0]["hashed_password"]
    assert stored.startswith("$2b$") and "plain-text-pw" not in stored
    raw_file = open(database._open["auth"][0], encoding="utf-8").read()
    assert "plain-text-pw" not in raw_file


def test_register_cannot_choose_role_or_duplicate_email(client):
    assert client.post("/users", json={"email": "c@nexova.dev", "password": "pw-123456", "role": "admin"}).status_code == 422
    client.post("/users", json={"email": "c@nexova.dev", "password": "pw-123456"})
    assert client.post("/users", json={"email": "C@nexova.dev", "password": "pw-123456"}).status_code == 409


@pytest.mark.parametrize("body", [
    {"email": "not-an-email", "password": "pw-123456"},
    {"email": "d@nexova.dev", "password": "short"},
    {"email": "d@nexova.dev"},
])
def test_register_validation(client, body):
    assert client.post("/users", json=body).status_code == 422


# ----------------------------------------------------------------- login and token

def test_login_returns_signed_jwt_with_user_id(client):
    client.post("/users", json={"email": "e@nexova.dev", "password": "pw-123456"})
    res = client.post("/auth/login", json={"email": "e@nexova.dev", "password": "pw-123456"})
    assert res.status_code == 200
    body = res.json()
    assert body["token_type"] == "bearer" and body["expires_in"] == 30 * 60
    claims = jwt.decode(body["access_token"], "test-secret-key-not-for-production-0123456789", algorithms=["HS256"])
    user_id = service.get_user_by_email("e@nexova.dev").id
    assert claims["sub"] == str(user_id) and claims["role"] == "user" and "exp" in claims


def test_form_login_for_docs_authorize_button(client):
    client.post("/users", json={"email": "f@nexova.dev", "password": "pw-123456"})
    res = client.post("/auth/token", data={"username": "f@nexova.dev", "password": "pw-123456"})
    assert res.status_code == 200 and res.json()["access_token"]


def test_wrong_password_and_unknown_email_get_same_401(client):
    client.post("/users", json={"email": "g@nexova.dev", "password": "pw-123456"})
    wrong = client.post("/auth/login", json={"email": "g@nexova.dev", "password": "nope-nope"})
    unknown = client.post("/auth/login", json={"email": "who@nexova.dev", "password": "pw-123456"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json() == {"detail": "Incorrect email or password."}


def test_auth_me_returns_email_role_and_profile(client):
    headers = register_and_login(client, "h@nexova.dev", name="Hugo", phone="123", address="Miami")
    body = client.get("/auth/me", headers=headers).json()
    assert body["email"] == "h@nexova.dev" and body["role"] == "user"
    assert body["profile"]["name"] == "Hugo" and body["profile"]["address"] == "Miami"


# ----------------------------------------------------------------- 401: missing / bad / expired token

PROTECTED = [
    ("GET", "/auth/me"),
    ("GET", "/users"),
    ("GET", "/users/1"),
    ("PUT", "/users/1"),
    ("DELETE", "/users/1"),
    ("GET", "/profiles/me"),
    ("PUT", "/profiles/me"),
    ("GET", "/suppliers"),
    ("POST", "/suppliers"),
    ("GET", "/suppliers/1"),
    ("PATCH", "/suppliers/1/rate"),
    ("PATCH", "/suppliers/1/status"),
    ("DELETE", "/suppliers/1"),
    ("POST", "/api/incidents/analyze"),
    ("GET", "/api/incidents/results/export"),
]


@pytest.mark.parametrize("method,path", PROTECTED)
def test_protected_routes_need_a_token(client, method, path):
    res = client.request(method, path, json={})
    assert res.status_code == 401, (method, path, res.status_code)
    assert res.headers.get("www-authenticate") == "Bearer"


@pytest.mark.parametrize("token", ["not-a-jwt", "a.b.c", ""])
def test_malformed_token_is_401(client, token):
    res = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 401


def test_expired_token_is_401(client):
    register_and_login(client, "x@nexova.dev")
    user_id = service.get_user_by_email("x@nexova.dev").id
    past = datetime.now(timezone.utc) - timedelta(minutes=5)
    token = jwt.encode({"sub": str(user_id), "role": "user", "type": "access", "iat": past - timedelta(minutes=30), "exp": past},
                       "test-secret-key-not-for-production-0123456789", algorithm="HS256")
    res = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 401 and "expired" in res.json()["detail"]


def test_token_signed_with_another_secret_is_401(client):
    register_and_login(client, "y@nexova.dev")
    user_id = service.get_user_by_email("y@nexova.dev").id
    forged = jwt.encode({"sub": str(user_id), "role": "admin", "type": "access",
                         "exp": datetime.now(timezone.utc) + timedelta(minutes=5)}, "attacker-secret", algorithm="HS256")
    assert client.get("/auth/me", headers={"Authorization": f"Bearer {forged}"}).status_code == 401


def test_token_of_deleted_user_is_401(client):
    headers = register_and_login(client)
    uid = me_id(client, headers)
    assert client.delete(f"/users/{uid}", headers=headers).status_code == 204
    assert client.get("/auth/me", headers=headers).status_code == 401


def test_disabled_account_cannot_use_token_or_log_in(client):
    admin = make_admin(client)
    headers = register_and_login(client, "z@nexova.dev")
    uid = me_id(client, headers)
    assert client.put(f"/users/{uid}", json={"is_active": False}, headers=admin).status_code == 200
    assert client.get("/auth/me", headers=headers).status_code == 401
    assert client.post("/auth/login", json={"email": "z@nexova.dev", "password": "correct-horse-1"}).status_code == 403


# ----------------------------------------------------------------- 403: other people's data

def test_user_cannot_read_update_or_delete_another_user(client):
    alice = register_and_login(client, "alice@nexova.dev")
    bob = register_and_login(client, "bob@nexova.dev")
    bob_id = me_id(client, bob)
    assert client.get(f"/users/{bob_id}", headers=alice).status_code == 403
    assert client.put(f"/users/{bob_id}", json={"email": "evil@nexova.dev"}, headers=alice).status_code == 403
    assert client.delete(f"/users/{bob_id}", headers=alice).status_code == 403
    assert client.get(f"/profiles/{bob_id}", headers=alice).status_code == 403
    assert client.put(f"/profiles/{bob_id}", json={"name": "Hacked"}, headers=alice).status_code == 403
    assert client.get("/profiles/me", headers=bob).json()["name"] is None  # untouched


def test_user_can_manage_own_credentials_and_profile(client):
    headers = register_and_login(client, "own@nexova.dev")
    uid = me_id(client, headers)
    assert client.get(f"/users/{uid}", headers=headers).status_code == 200
    assert client.put(f"/users/{uid}", json={"email": "own2@nexova.dev"}, headers=headers).json()["email"] == "own2@nexova.dev"
    assert client.put(f"/users/{uid}", json={"password": "new-password-9"}, headers=headers).status_code == 200
    login = client.post("/auth/login", json={"email": "own2@nexova.dev", "password": "new-password-9"})
    assert login.status_code == 200
    # A password change ends earlier sessions, so continue with the new token.
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    updated = client.put("/profiles/me", json={"name": "Owen", "phone": "555", "address": "Miami"}, headers=headers).json()
    assert (updated["name"], updated["phone"], updated["address"]) == ("Owen", "555", "Miami")
    assert client.get("/profiles/me", headers=headers).json()["name"] == "Owen"


def test_user_cannot_promote_themselves(client):
    headers = register_and_login(client)
    uid = me_id(client, headers)
    assert client.put(f"/users/{uid}", json={"role": "admin"}, headers=headers).status_code == 403
    assert client.get("/auth/me", headers=headers).json()["role"] == "user"


def test_admin_can_manage_others_and_role_is_validated(client):
    admin = make_admin(client)
    user = register_and_login(client, "u@nexova.dev")
    uid = me_id(client, user)
    assert client.get(f"/users/{uid}", headers=admin).status_code == 200
    assert client.put(f"/users/{uid}", json={"role": "manager"}, headers=admin).json()["role"] == "manager"
    assert client.put(f"/users/{uid}", json={"role": "superuser"}, headers=admin).status_code == 422
    assert client.put(f"/profiles/{uid}", json={"name": "Set by admin"}, headers=admin).json()["name"] == "Set by admin"
    assert client.delete(f"/users/{uid}", headers=admin).status_code == 204
    assert database.profiles_table().search(lambda d: d["user_id"] == uid) == []  # profile removed too


def test_last_admin_cannot_be_removed_or_demoted(client):
    admin = make_admin(client)
    aid = me_id(client, admin)
    assert client.put(f"/users/{aid}", json={"role": "user"}, headers=admin).status_code == 409
    assert client.delete(f"/users/{aid}", headers=admin).status_code == 409


def test_list_users_never_exposes_hashes(client):
    headers = register_and_login(client)
    body = client.get("/users", headers=headers).json()
    assert body and all("hashed_password" not in u for u in body)


# ----------------------------------------------------------------- protected routes still work with a token

def test_existing_routes_work_with_a_token(client):
    headers = register_and_login(client)
    assert client.get("/suppliers", headers=headers).status_code == 200
    assert client.get("/suppliers/1", headers=headers).status_code == 200
    assert client.get("/api/incidents/results/export", headers=headers).status_code in (200, 404)
    assert client.get("/api/v1/system/health").status_code == 200  # health stays public


def test_missing_secret_fails_with_clear_message(monkeypatch):
    import config

    monkeypatch.delenv("JWT_SECRET_KEY", raising=False)
    config.get_settings.cache_clear()
    with pytest.raises(RuntimeError, match="JWT_SECRET_KEY is not set"):
        config.Settings()
    config.get_settings.cache_clear()


@pytest.mark.parametrize("method", ["GET", "POST", "PUT", "PATCH", "DELETE"])
def test_cors_allows_every_method_the_frontend_uses(client, method):
    res = client.options("/profiles/me", headers={
        "Origin": "http://localhost:3001",
        "Access-Control-Request-Method": method,
        "Access-Control-Request-Headers": "authorization,content-type",
    })
    assert res.status_code == 200, method
    assert res.headers["access-control-allow-origin"] == "http://localhost:3001"


def test_old_token_does_not_open_a_new_account_with_the_same_id(client):
    """TinyDB can reuse a deleted user's id. A token from before the new account was created must not work."""
    from config import get_settings

    first = register_and_login(client, "first@nexova.dev")
    user_id = me_id(client, first)
    issued = datetime.now(timezone.utc) - timedelta(minutes=5)  # the first user logged in 5 minutes ago
    old_token = jwt.encode({"sub": str(user_id), "role": "user", "type": "access", "iat": issued,
                            "exp": issued + timedelta(minutes=30)}, get_settings().jwt_secret_key, algorithm="HS256")
    assert client.delete(f"/users/{user_id}", headers=first).status_code == 204
    database.close_db()  # server restart: TinyDB counts ids from the highest one left

    second = register_and_login(client, "second@nexova.dev")
    assert me_id(client, second) == user_id  # same id, different person
    assert client.get("/auth/me", headers={"Authorization": f"Bearer {old_token}"}).status_code == 401
