"""POST /auth/forgot-password: who gets a reset email, and what the answer never reveals."""

from jose import jwt

import database
from conftest import FORGOT_MESSAGE, make_admin, me_id, register_and_login, reset_link, reset_token


def _ask(client, email="ana@nexova.dev", origin=None):
    return client.post("/auth/forgot-password", json={"email": email}, headers={"Origin": origin} if origin else {})


class TestHappyPath:
    def test_registered_email_gets_a_reset_link(self, client, outbox):
        register_and_login(client, "ana@nexova.dev", name="Ana")
        assert _ask(client).json() == {"message": FORGOT_MESSAGE}
        assert [m["to"] for m in outbox] == ["ana@nexova.dev"]
        assert reset_link(outbox[0]).startswith("http://localhost:3001/reset-password?token=")
        assert "Hi Ana," in outbox[0]["text"]

    def test_the_link_carries_a_30_minute_reset_token(self, client, outbox):
        register_and_login(client, "ana@nexova.dev")
        _ask(client)
        claims = jwt.get_unverified_claims(reset_token(outbox[0]))
        assert claims["type"] == "password_reset" and claims["exp"] - claims["iat"] == 30 * 60


class TestEdgeCases:
    def test_unknown_email_gets_the_same_answer_and_no_email(self, client, outbox):
        register_and_login(client, "ana@nexova.dev")
        known, unknown = _ask(client), _ask(client, "nobody@nexova.dev")
        assert known.status_code == unknown.status_code == 200
        assert known.json() == unknown.json()
        assert len(outbox) == 1

    def test_email_case_does_not_matter(self, client, outbox):
        register_and_login(client, "ana@nexova.dev")
        _ask(client, "ANA@Nexova.dev")
        assert outbox[0]["to"] == "ana@nexova.dev"

    def test_link_goes_back_to_the_frontend_that_asked_if_it_is_ours(self, client, outbox):
        register_and_login(client, "ana@nexova.dev")
        _ask(client, origin="http://localhost:3002")
        assert reset_link(outbox[0]).startswith("http://localhost:3002/reset-password?token=")

    def test_the_sixth_request_in_an_hour_is_silently_not_sent(self, client, outbox):
        register_and_login(client, "ana@nexova.dev")
        answers = [_ask(client).json() for _ in range(7)]
        assert all(a == {"message": FORGOT_MESSAGE} for a in answers)
        assert len(outbox) == 5

    def test_disabled_account_gets_no_email(self, client, outbox):
        admin = make_admin(client)
        uid = me_id(client, register_and_login(client, "ana@nexova.dev"))
        client.put(f"/users/{uid}", json={"is_active": False}, headers=admin)
        assert _ask(client).json() == {"message": FORGOT_MESSAGE}
        assert outbox == []


class TestFailureModes:
    def test_unknown_origin_never_ends_up_in_the_link(self, client, outbox):
        register_and_login(client, "ana@nexova.dev")
        _ask(client, origin="https://evil.example")
        assert "evil.example" not in reset_link(outbox[0])

    def test_the_token_is_never_stored_in_clear(self, client, outbox):
        register_and_login(client, "ana@nexova.dev")
        _ask(client)
        token = reset_token(outbox[0])
        raw = open(database._open["auth"][0], encoding="utf-8").read()
        assert token not in raw and jwt.get_unverified_claims(token)["jti"] not in raw

    def test_malformed_email_is_rejected(self, client, outbox):
        assert client.post("/auth/forgot-password", json={"email": "not-an-email"}).status_code == 422
        assert client.post("/auth/forgot-password", json={}).status_code == 422
        assert outbox == []
