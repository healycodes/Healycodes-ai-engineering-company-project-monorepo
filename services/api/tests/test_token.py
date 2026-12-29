"""POST /auth/token (form login for the /docs Authorize button) and the token check every protected route uses.

The token check is `get_current_user` in auth/dependencies.py. It decides whether a
request belongs to a live, active user, so every way a token can be wrong is tested here.
"""

from datetime import datetime, timedelta, timezone

import pytest
from jose import jwt

import database
from conftest import PASSWORD, SECRET, bearer, make_admin, me_id, register_and_login
from users import service

PROTECTED = [
    ("GET", "/auth/me"),
    ("POST", "/auth/change-password"),
    ("GET", "/users"),
    ("GET", "/users/1"),
    ("PUT", "/users/1"),
    ("DELETE", "/users/1"),
    ("GET", "/profiles/me"),
    ("PUT", "/profiles/me"),
    ("GET", "/profiles/1"),
    ("PUT", "/profiles/1"),
    ("GET", "/suppliers"),
    ("POST", "/suppliers"),
    ("GET", "/suppliers/1"),
    ("PATCH", "/suppliers/1/rate"),
    ("PATCH", "/suppliers/1/status"),
    ("DELETE", "/suppliers/1"),
    ("POST", "/api/incidents/analyze"),
    ("GET", "/api/incidents/results/export"),
    ("GET", "/api/incidents"),
    ("POST", "/api/incidents"),
    ("GET", "/api/incidents/summary"),
]


def _token(user_id: int, minutes_ago: int = 0, lifetime: int = 30, secret: str = SECRET, **extra) -> str:
    issued = datetime.now(timezone.utc) - timedelta(minutes=minutes_ago)
    claims = {"sub": str(user_id), "role": "user", "type": "access", "iat": issued,
              "exp": issued + timedelta(minutes=lifetime), **extra}
    return jwt.encode(claims, secret, algorithm="HS256")


class TestHappyPath:
    def test_form_login_gives_a_working_token(self, client):
        register_and_login(client, "ana@nexova.dev")
        res = client.post("/auth/token", data={"username": "ana@nexova.dev", "password": PASSWORD})
        assert res.status_code == 200
        assert client.get("/auth/me", headers=bearer(res.json()["access_token"])).status_code == 200

    def test_a_valid_token_identifies_its_user(self, client):
        headers = register_and_login(client, "ana@nexova.dev")
        assert client.get("/auth/me", headers=headers).json()["email"] == "ana@nexova.dev"

    def test_public_routes_need_no_token(self, client):
        assert client.get("/api/v1/system/health").status_code == 200
        assert client.post("/users", json={"email": "new@nexova.dev", "password": PASSWORD}).status_code == 201


class TestEdgeCases:
    def test_token_a_few_seconds_from_expiry_still_works(self, client):
        register_and_login(client, "ana@nexova.dev")
        uid = service.get_user_by_email("ana@nexova.dev").id
        now = datetime.now(timezone.utc)
        token = jwt.encode({"sub": str(uid), "role": "user", "type": "access", "iat": now,
                            "exp": now + timedelta(seconds=10)}, SECRET, algorithm="HS256")
        assert client.get("/auth/me", headers=bearer(token)).status_code == 200

    def test_the_role_inside_the_token_is_not_trusted(self, client):
        """The role is read from the database, so editing the token can't make someone admin."""
        register_and_login(client, "ana@nexova.dev")
        uid = service.get_user_by_email("ana@nexova.dev").id
        token = _token(uid, role="admin")
        assert client.get("/auth/me", headers=bearer(token)).json()["role"] == "user"
        assert client.put(f"/users/{uid}", json={"role": "admin"}, headers=bearer(token)).status_code == 403

    def test_old_token_does_not_open_a_new_account_with_the_same_id(self, client):
        """TinyDB can reuse a deleted user's id. A token from before the new account was created must not work."""
        first = register_and_login(client, "first@nexova.dev")
        user_id = me_id(client, first)
        old_token = _token(user_id, minutes_ago=5)
        assert client.delete(f"/users/{user_id}", headers=first).status_code == 204
        database.close_db()  # server restart: TinyDB counts ids from the highest one left
        second = register_and_login(client, "second@nexova.dev")
        assert me_id(client, second) == user_id  # same id, different person
        assert client.get("/auth/me", headers=bearer(old_token)).status_code == 401

    def test_form_login_with_email_in_another_case(self, client):
        register_and_login(client, "ana@nexova.dev")
        res = client.post("/auth/token", data={"username": "ANA@nexova.dev", "password": PASSWORD})
        assert res.status_code == 200


class TestFailureModes:
    @pytest.mark.parametrize("method,path", PROTECTED)
    def test_protected_routes_refuse_requests_without_a_token(self, client, method, path):
        res = client.request(method, path, json={})
        assert res.status_code == 401, (method, path)
        assert res.headers.get("www-authenticate") == "Bearer"

    @pytest.mark.parametrize("token", ["not-a-jwt", "a.b.c", ""])
    def test_malformed_token_is_refused(self, client, token):
        assert client.get("/auth/me", headers=bearer(token)).status_code == 401

    def test_expired_token_is_refused_with_a_clear_reason(self, client):
        register_and_login(client, "ana@nexova.dev")
        uid = service.get_user_by_email("ana@nexova.dev").id
        res = client.get("/auth/me", headers=bearer(_token(uid, minutes_ago=35)))
        assert res.status_code == 401 and "expired" in res.json()["detail"]

    def test_token_signed_with_another_secret_is_refused(self, client):
        register_and_login(client, "ana@nexova.dev")
        uid = service.get_user_by_email("ana@nexova.dev").id
        assert client.get("/auth/me", headers=bearer(_token(uid, secret="attacker-secret"))).status_code == 401

    def test_token_of_a_deleted_user_is_refused(self, client):
        headers = register_and_login(client)
        client.delete(f"/users/{me_id(client, headers)}", headers=headers)
        assert client.get("/auth/me", headers=headers).status_code == 401

    def test_token_of_a_disabled_user_is_refused(self, client):
        admin = make_admin(client)
        user = register_and_login(client, "ana@nexova.dev")
        client.put(f"/users/{me_id(client, user)}", json={"is_active": False}, headers=admin)
        res = client.get("/auth/me", headers=user)
        assert res.status_code == 401 and "disabled" in res.json()["detail"]

    def test_form_login_with_wrong_password_is_refused(self, client):
        register_and_login(client, "ana@nexova.dev")
        assert client.post("/auth/token", data={"username": "ana@nexova.dev", "password": "wrong"}).status_code == 401

    def test_form_login_without_fields_is_rejected(self, client):
        assert client.post("/auth/token", data={}).status_code == 422
