"""POST /auth/login: who gets a session token, and who doesn't."""

import pytest
from jose import jwt

from conftest import PASSWORD, SECRET, make_admin, me_id, register_and_login
from users import service


def _login(client, email="ana@nexova.dev", password=PASSWORD):
    return client.post("/auth/login", json={"email": email, "password": password})


class TestHappyPath:
    def test_valid_credentials_give_a_token_for_that_user(self, client):
        register_and_login(client, "ana@nexova.dev")
        body = _login(client).json()
        claims = jwt.decode(body["access_token"], SECRET, algorithms=["HS256"])
        assert claims["sub"] == str(service.get_user_by_email("ana@nexova.dev").id)
        assert claims["role"] == "user" and claims["type"] == "access"

    def test_token_expiry_matches_the_setting(self, client):
        register_and_login(client, "ana@nexova.dev")
        body = _login(client).json()
        claims = jwt.decode(body["access_token"], SECRET, algorithms=["HS256"])
        assert body["expires_in"] == 30 * 60 == claims["exp"] - claims["iat"]

    def test_the_token_opens_protected_routes(self, client):
        register_and_login(client, "ana@nexova.dev")
        token = _login(client).json()["access_token"]
        assert client.get("/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code == 200


class TestEdgeCases:
    def test_email_case_and_spaces_do_not_matter(self, client):
        register_and_login(client, "ana@nexova.dev")
        assert _login(client, email="  ANA@Nexova.dev ").status_code == 200

    def test_password_case_does_matter(self, client):
        register_and_login(client, "ana@nexova.dev")
        assert _login(client, password=PASSWORD.upper()).status_code == 401

    def test_admin_token_carries_the_admin_role(self, client):
        headers = make_admin(client)
        token = headers["Authorization"].split()[1]
        assert jwt.get_unverified_claims(token)["role"] == "admin"

    def test_very_long_password_is_refused_not_a_crash(self, client):
        register_and_login(client, "ana@nexova.dev")
        assert _login(client, password="ñ" * 100).status_code == 401


class TestFailureModes:
    def test_wrong_password_and_unknown_email_get_the_same_answer(self, client):
        register_and_login(client, "ana@nexova.dev")
        wrong = _login(client, password="nope-nope")
        unknown = _login(client, email="who@nexova.dev")
        assert wrong.status_code == unknown.status_code == 401
        assert wrong.json() == unknown.json() == {"detail": "Incorrect email or password."}

    def test_disabled_account_cannot_log_in(self, client):
        admin = make_admin(client)
        user = register_and_login(client, "ana@nexova.dev")
        client.put(f"/users/{me_id(client, user)}", json={"is_active": False}, headers=admin)
        res = _login(client)
        assert res.status_code == 403 and "disabled" in res.json()["detail"]

    @pytest.mark.parametrize("body", [{}, {"email": "ana@nexova.dev"}, {"password": PASSWORD}, {"email": "x", "password": "y"}])
    def test_incomplete_or_malformed_request_is_rejected(self, client, body):
        assert client.post("/auth/login", json=body).status_code == 422

    def test_empty_password_never_logs_in(self, client):
        register_and_login(client, "ana@nexova.dev")
        assert _login(client, password="").status_code == 401
