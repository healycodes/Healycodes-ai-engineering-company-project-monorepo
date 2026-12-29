"""Forgot / reset / change password (AUTH-03)."""

import time
from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qs, urlparse

import pytest
from fastapi.testclient import TestClient
from jose import jwt

import database
import emailer
from conftest import register_and_login
from main import app

SECRET = "test-secret-key-not-for-production-0123456789"
MSG = "If that address is registered, you'll receive a link shortly."


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("AUTH_DB_PATH", str(tmp_path / "auth.json"))
    monkeypatch.setenv("SUPPLIERS_DB_PATH", str(tmp_path / "suppliers.json"))
    database.close_db()
    with TestClient(app) as c:
        yield c
    database.close_db()


@pytest.fixture
def outbox(monkeypatch):
    """Capture emails instead of calling Resend."""
    sent: list[dict] = []
    monkeypatch.setattr(emailer, "send_email", lambda to, subject, html, text: sent.append(
        {"to": to, "subject": subject, "html": html, "text": text}))
    return sent


def link_from(mail: dict) -> str:
    return next(line for line in mail["text"].splitlines() if "/reset-password?token=" in line).strip()


def token_from(mail: dict) -> str:
    return parse_qs(urlparse(link_from(mail)).query)["token"][0]


def ask_reset(client, email="ana@nexova.dev", origin=None):
    headers = {"Origin": origin} if origin else {}
    return client.post("/auth/forgot-password", json={"email": email}, headers=headers)


def can_login(client, email, password) -> bool:
    return client.post("/auth/login", json={"email": email, "password": password}).status_code == 200


# ----------------------------------------------------------------- forgot-password

def test_forgot_sends_email_with_reset_link(client, outbox):
    register_and_login(client, "ana@nexova.dev", name="Ana")
    res = ask_reset(client)
    assert res.status_code == 200 and res.json() == {"message": MSG}
    assert len(outbox) == 1
    mail = outbox[0]
    assert mail["to"] == "ana@nexova.dev" and mail["subject"] == "Reset your Nexova password"
    assert link_from(mail).startswith("http://localhost:3001/reset-password?token=")
    assert "Hi Ana," in mail["text"] and 'name="viewport"' in mail["html"]  # readable on mobile


def test_forgot_unknown_email_is_identical_and_sends_nothing(client, outbox):
    register_and_login(client, "ana@nexova.dev")
    known = ask_reset(client, "ana@nexova.dev")
    unknown = ask_reset(client, "nobody@nexova.dev")
    assert known.status_code == unknown.status_code == 200
    assert known.json() == unknown.json() == {"message": MSG}
    assert [m["to"] for m in outbox] == ["ana@nexova.dev"]


def test_forgot_invalid_email_format_is_422(client):
    assert client.post("/auth/forgot-password", json={"email": "not-an-email"}).status_code == 422


def test_link_goes_back_to_the_frontend_that_asked_but_never_to_unknown_sites(client, outbox):
    register_and_login(client, "ana@nexova.dev")
    ask_reset(client, origin="http://localhost:3002")
    ask_reset(client, origin="https://evil.example")
    assert link_from(outbox[0]).startswith("http://localhost:3002/reset-password?token=")
    assert link_from(outbox[1]).startswith("http://localhost:3001/reset-password?token=")


def test_forgot_is_rate_limited_silently(client, outbox):
    register_and_login(client, "ana@nexova.dev")
    for _ in range(7):
        assert ask_reset(client).json() == {"message": MSG}
    assert len(outbox) == 5


def test_reset_token_is_stored_hashed_not_in_clear(client, outbox):
    register_and_login(client, "ana@nexova.dev")
    ask_reset(client)
    jti = jwt.get_unverified_claims(token_from(outbox[0]))["jti"]
    raw = open(database._open["auth"][0], encoding="utf-8").read()
    assert jti not in raw and token_from(outbox[0]) not in raw


# ----------------------------------------------------------------- reset-password

def test_reset_changes_password_and_token_works_only_once(client, outbox):
    register_and_login(client, "ana@nexova.dev")
    ask_reset(client)
    token = token_from(outbox[0])
    res = client.post("/auth/reset-password", json={"token": token, "new_password": "brand-new-pass-1"})
    assert res.status_code == 200
    assert can_login(client, "ana@nexova.dev", "brand-new-pass-1")
    assert not can_login(client, "ana@nexova.dev", "correct-horse-1")
    again = client.post("/auth/reset-password", json={"token": token, "new_password": "another-pass-22"})
    assert again.status_code == 400 and "already been used" in again.json()["detail"]
    assert can_login(client, "ana@nexova.dev", "brand-new-pass-1")


def test_expired_reset_token_is_400(client, outbox):
    register_and_login(client, "ana@nexova.dev")
    ask_reset(client)
    claims = jwt.get_unverified_claims(token_from(outbox[0]))
    past = datetime.now(timezone.utc) - timedelta(minutes=1)
    expired = jwt.encode({**claims, "exp": past, "iat": past - timedelta(minutes=30)}, SECRET, algorithm="HS256")
    res = client.post("/auth/reset-password", json={"token": expired, "new_password": "brand-new-pass-1"})
    assert res.status_code == 400 and "expired" in res.json()["detail"]


def test_reset_token_expiry_window_is_configured(client, outbox):
    register_and_login(client, "ana@nexova.dev")
    ask_reset(client)
    claims = jwt.get_unverified_claims(token_from(outbox[0]))
    assert claims["exp"] - claims["iat"] == 30 * 60 and claims["type"] == "password_reset"


@pytest.mark.parametrize("bad", ["not-a-token-at-all", "a.b.c.d.e.f", "x" * 40])
def test_invalid_reset_token_is_400(client, bad):
    res = client.post("/auth/reset-password", json={"token": bad, "new_password": "brand-new-pass-1"})
    assert res.status_code == 400


def test_forged_or_wrong_type_tokens_are_400(client, outbox):
    headers = register_and_login(client, "ana@nexova.dev")
    access = headers["Authorization"].split()[1]
    assert client.post("/auth/reset-password", json={"token": access, "new_password": "brand-new-pass-1"}).status_code == 400
    forged = jwt.encode({"sub": "1", "type": "password_reset", "jti": "made-up",
                         "exp": datetime.now(timezone.utc) + timedelta(minutes=5)}, SECRET, algorithm="HS256")
    # Signed correctly but never issued by forgot-password: no server-side record → 400
    assert client.post("/auth/reset-password", json={"token": forged, "new_password": "brand-new-pass-1"}).status_code == 400


def test_new_password_rules_apply_on_reset(client, outbox):
    register_and_login(client, "ana@nexova.dev")
    ask_reset(client)
    res = client.post("/auth/reset-password", json={"token": token_from(outbox[0]), "new_password": "short"})
    assert res.status_code == 422


def test_using_one_link_cancels_the_other_open_links(client, outbox):
    register_and_login(client, "ana@nexova.dev")
    ask_reset(client)
    ask_reset(client)
    first, second = token_from(outbox[0]), token_from(outbox[1])
    assert client.post("/auth/reset-password", json={"token": second, "new_password": "brand-new-pass-1"}).status_code == 200
    assert client.post("/auth/reset-password", json={"token": first, "new_password": "other-pass-333"}).status_code == 400


def test_reset_ends_existing_sessions(client, outbox):
    headers = register_and_login(client, "ana@nexova.dev")
    time.sleep(1.1)  # tokens carry whole seconds
    ask_reset(client)
    client.post("/auth/reset-password", json={"token": token_from(outbox[0]), "new_password": "brand-new-pass-1"})
    res = client.get("/auth/me", headers=headers)
    assert res.status_code == 401 and "password was changed" in res.json()["detail"]


# ----------------------------------------------------------------- change-password

def test_change_password_needs_a_session(client):
    assert client.post("/auth/change-password", json={"current_password": "x", "new_password": "brand-new-pass-1"}).status_code == 401


def test_change_password_wrong_current_is_400(client):
    headers = register_and_login(client, "ana@nexova.dev")
    res = client.post("/auth/change-password", headers=headers,
                      json={"current_password": "wrong-one", "new_password": "brand-new-pass-1"})
    assert res.status_code == 400 and "current password" in res.json()["detail"]
    assert can_login(client, "ana@nexova.dev", "correct-horse-1")


def test_change_password_same_as_current_is_400(client):
    headers = register_and_login(client, "ana@nexova.dev")
    res = client.post("/auth/change-password", headers=headers,
                      json={"current_password": "correct-horse-1", "new_password": "correct-horse-1"})
    assert res.status_code == 400


def test_change_password_works_and_returns_a_fresh_token(client):
    headers = register_and_login(client, "ana@nexova.dev")
    time.sleep(1.1)
    res = client.post("/auth/change-password", headers=headers,
                      json={"current_password": "correct-horse-1", "new_password": "brand-new-pass-1"})
    assert res.status_code == 200
    body = res.json()
    assert body["message"] == "Your password has been changed." and body["access_token"]
    assert can_login(client, "ana@nexova.dev", "brand-new-pass-1")
    assert not can_login(client, "ana@nexova.dev", "correct-horse-1")
    assert client.get("/auth/me", headers=headers).status_code == 401  # old session ended
    fresh = {"Authorization": f"Bearer {body['access_token']}"}
    assert client.get("/auth/me", headers=fresh).status_code == 200  # this one continues


# ----------------------------------------------------------------- email provider

def test_without_api_key_the_link_goes_to_the_log_not_resend(client, monkeypatch, capsys):
    import config

    monkeypatch.delenv("RESEND_API_KEY", raising=False)
    config.get_settings.cache_clear()
    called = []
    monkeypatch.setattr(emailer.httpx, "post", lambda *a, **k: called.append(1))
    register_and_login(client, "ana@nexova.dev")
    ask_reset(client)
    assert called == [] and "/reset-password?token=" in capsys.readouterr().out
    config.get_settings.cache_clear()


def test_with_api_key_calls_resend(client, monkeypatch):
    import config

    monkeypatch.setenv("RESEND_API_KEY", "re_test_key")
    config.get_settings.cache_clear()
    calls = []

    class Ok:
        status_code = 200
        text = "{}"

    def fake_post(url, headers, json, timeout):
        calls.append((url, headers, json))
        return Ok()

    monkeypatch.setattr(emailer.httpx, "post", fake_post)
    register_and_login(client, "ana@nexova.dev")
    ask_reset(client)
    url, headers, payload = calls[0]
    assert url == "https://api.resend.com/emails" and headers["Authorization"] == "Bearer re_test_key"
    assert payload["to"] == ["ana@nexova.dev"] and "/reset-password?token=" in payload["text"]
    assert payload["from"] == "Nexova <onboarding@resend.dev>"
    config.get_settings.cache_clear()


def test_provider_error_never_changes_the_answer(client, monkeypatch):
    import config

    monkeypatch.setenv("RESEND_API_KEY", "re_test_key")
    config.get_settings.cache_clear()

    class Refused:
        status_code = 403
        text = '{"message":"You can only send testing emails to your own email address"}'

    monkeypatch.setattr(emailer.httpx, "post", lambda *a, **k: Refused())
    register_and_login(client, "ana@nexova.dev")
    res = ask_reset(client)
    assert res.status_code == 200 and res.json() == {"message": MSG}
    config.get_settings.cache_clear()
