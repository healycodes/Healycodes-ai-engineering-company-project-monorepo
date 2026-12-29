"""POST /auth/reset-password: a reset link works once, for its own user, before it expires."""

import time
from datetime import datetime, timedelta, timezone

import pytest
from jose import jwt

from conftest import PASSWORD, SECRET, can_login, make_admin, me_id, register_and_login, reset_token


def _ask(client, email="ana@nexova.dev"):
    client.post("/auth/forgot-password", json={"email": email})


def _reset(client, token, new_password="brand-new-pass-1"):
    return client.post("/auth/reset-password", json={"token": token, "new_password": new_password})


class TestHappyPath:
    def test_a_fresh_link_sets_the_new_password(self, client, outbox):
        register_and_login(client, "ana@nexova.dev")
        _ask(client)
        assert _reset(client, reset_token(outbox[0])).status_code == 200
        assert can_login(client, "ana@nexova.dev", "brand-new-pass-1")
        assert not can_login(client, "ana@nexova.dev", PASSWORD)

    def test_a_reset_ends_sessions_started_before_it(self, client, outbox):
        headers = register_and_login(client, "ana@nexova.dev")
        time.sleep(1.1)  # tokens carry whole seconds
        _ask(client)
        _reset(client, reset_token(outbox[0]))
        res = client.get("/auth/me", headers=headers)
        assert res.status_code == 401 and "password was changed" in res.json()["detail"]


class TestEdgeCases:
    def test_the_same_link_works_only_once(self, client, outbox):
        register_and_login(client, "ana@nexova.dev")
        _ask(client)
        token = reset_token(outbox[0])
        _reset(client, token)
        again = _reset(client, token, "another-pass-22")
        assert again.status_code == 400 and "already been used" in again.json()["detail"]
        assert can_login(client, "ana@nexova.dev", "brand-new-pass-1")

    def test_using_one_link_cancels_the_other_open_links(self, client, outbox):
        register_and_login(client, "ana@nexova.dev")
        _ask(client)
        _ask(client)
        assert _reset(client, reset_token(outbox[1])).status_code == 200
        assert _reset(client, reset_token(outbox[0]), "other-pass-333").status_code == 400

    def test_link_issued_before_a_password_change_stops_working(self, client, outbox):
        headers = register_and_login(client, "ana@nexova.dev")
        _ask(client)
        time.sleep(1.1)
        client.post("/auth/change-password", headers=headers,
                    json={"current_password": PASSWORD, "new_password": "changed-pass-44"})
        assert _reset(client, reset_token(outbox[0])).status_code == 400
        assert can_login(client, "ana@nexova.dev", "changed-pass-44")

    def test_new_password_keeps_its_spaces(self, client, outbox):
        register_and_login(client, "ana@nexova.dev")
        _ask(client)
        assert _reset(client, reset_token(outbox[0]), "  spaced pass  ").status_code == 200
        assert can_login(client, "ana@nexova.dev", "  spaced pass  ")


class TestFailureModes:
    def test_expired_link_is_refused(self, client, outbox):
        register_and_login(client, "ana@nexova.dev")
        _ask(client)
        claims = jwt.get_unverified_claims(reset_token(outbox[0]))
        past = datetime.now(timezone.utc) - timedelta(minutes=1)
        expired = jwt.encode({**claims, "exp": past, "iat": past - timedelta(minutes=30)}, SECRET, algorithm="HS256")
        res = _reset(client, expired)
        assert res.status_code == 400 and "expired" in res.json()["detail"]
        assert can_login(client, "ana@nexova.dev", PASSWORD)

    @pytest.mark.parametrize("bad", ["not-a-token-at-all", "a.b.c.d.e.f", "x" * 40])
    def test_malformed_link_is_refused(self, client, bad):
        assert _reset(client, bad).status_code == 400

    def test_a_session_token_cannot_reset_a_password(self, client):
        headers = register_and_login(client, "ana@nexova.dev")
        assert _reset(client, headers["Authorization"].split()[1]).status_code == 400

    def test_correctly_signed_but_never_issued_token_is_refused(self, client):
        register_and_login(client, "ana@nexova.dev")
        forged = jwt.encode({"sub": "1", "type": "password_reset", "jti": "made-up",
                             "exp": datetime.now(timezone.utc) + timedelta(minutes=5)}, SECRET, algorithm="HS256")
        assert _reset(client, forged).status_code == 400
        assert can_login(client, "ana@nexova.dev", PASSWORD)

    def test_link_of_a_disabled_account_is_refused(self, client, outbox):
        admin = make_admin(client)
        uid = me_id(client, register_and_login(client, "ana@nexova.dev"))
        _ask(client)
        client.put(f"/users/{uid}", json={"is_active": False}, headers=admin)
        assert _reset(client, reset_token(outbox[0])).status_code == 400

    @pytest.mark.parametrize("password", ["short", "", "ñ" * 40])
    def test_new_password_rules_apply(self, client, outbox, password):
        register_and_login(client, "ana@nexova.dev")
        _ask(client)
        assert _reset(client, reset_token(outbox[0]), password).status_code == 422
        assert can_login(client, "ana@nexova.dev", PASSWORD)
