"""emailer.py: what the reset email says, and what happens when Resend is missing or refuses."""

import html

import httpx
import pytest

import emailer
from conftest import FORGOT_MESSAGE, register_and_login


class _Answer:
    def __init__(self, status_code: int, text: str = "{}"):
        self.status_code, self.text = status_code, text


@pytest.fixture
def resend_key(monkeypatch, fresh_settings):
    monkeypatch.setenv("RESEND_API_KEY", "re_test_key")


class TestHappyPath:
    def test_reset_email_greets_by_name_and_contains_the_link(self):
        subject, body, text = emailer.reset_email("http://localhost:3001/reset-password?token=abc", "Ana", 30)
        assert subject == "Reset your Nexova password"
        assert "Hi Ana," in text and "expires in 30 minutes" in text
        assert "http://localhost:3001/reset-password?token=abc" in text and 'name="viewport"' in body

    def test_with_a_key_the_email_goes_to_resend(self, client, monkeypatch, resend_key):
        calls = []
        monkeypatch.setattr(emailer.httpx, "post", lambda url, headers, json, timeout: calls.append((url, headers, json)) or _Answer(200))
        register_and_login(client, "ana@nexova.dev")
        client.post("/auth/forgot-password", json={"email": "ana@nexova.dev"})
        url, headers, payload = calls[0]
        assert url == "https://api.resend.com/emails" and headers["Authorization"] == "Bearer re_test_key"
        assert payload["to"] == ["ana@nexova.dev"] and payload["from"] == "Nexova <onboarding@resend.dev>"


class TestEdgeCases:
    def test_without_a_name_the_greeting_is_generic(self):
        _, _, text = emailer.reset_email("http://x/reset-password?token=t", None, 30)
        assert text.startswith("Hi,")

    def test_a_name_with_html_is_escaped_in_the_html_email(self):
        _, body, _ = emailer.reset_email("http://x/reset-password?token=t", "<script>x</script>", 30)
        assert "<script>x</script>" not in body and html.escape("<script>x</script>") in body

    def test_without_a_key_the_link_is_printed_not_sent(self, client, monkeypatch, capsys, fresh_settings):
        monkeypatch.delenv("RESEND_API_KEY", raising=False)
        called = []
        monkeypatch.setattr(emailer.httpx, "post", lambda *a, **k: called.append(1))
        register_and_login(client, "ana@nexova.dev")
        client.post("/auth/forgot-password", json={"email": "ana@nexova.dev"})
        assert called == [] and "/reset-password?token=" in capsys.readouterr().out


class TestFailureModes:
    def test_resend_refusing_never_changes_the_answer(self, client, monkeypatch, resend_key):
        monkeypatch.setattr(emailer.httpx, "post", lambda *a, **k: _Answer(403, '{"message":"unverified"}'))
        register_and_login(client, "ana@nexova.dev")
        res = client.post("/auth/forgot-password", json={"email": "ana@nexova.dev"})
        assert res.status_code == 200 and res.json() == {"message": FORGOT_MESSAGE}

    def test_resend_unreachable_never_changes_the_answer(self, client, monkeypatch, resend_key):
        def down(*a, **k):
            raise httpx.ConnectError("no network")

        monkeypatch.setattr(emailer.httpx, "post", down)
        register_and_login(client, "ana@nexova.dev")
        assert client.post("/auth/forgot-password", json={"email": "ana@nexova.dev"}).status_code == 200

    def test_send_email_raises_a_clear_error_that_never_contains_the_key(self, monkeypatch, resend_key):
        monkeypatch.setattr(emailer.httpx, "post", lambda *a, **k: _Answer(401, '{"message":"bad key"}'))
        with pytest.raises(emailer.EmailError) as err:
            emailer.send_email("ana@nexova.dev", "s", "<p>h</p>", "t")
        assert "401" in str(err.value) and "re_test_key" not in str(err.value)
