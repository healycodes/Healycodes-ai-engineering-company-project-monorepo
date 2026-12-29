"""POST /auth/change-password: a logged-in user changes their password."""

import time

import pytest

from conftest import PASSWORD, bearer, can_login, register_and_login


def _change(client, headers, current=PASSWORD, new="brand-new-pass-1"):
    return client.post("/auth/change-password", headers=headers,
                       json={"current_password": current, "new_password": new})


class TestHappyPath:
    def test_password_changes_and_a_fresh_token_keeps_me_logged_in(self, client):
        headers = register_and_login(client, "ana@nexova.dev")
        time.sleep(1.1)  # tokens carry whole seconds
        res = _change(client, headers)
        assert res.status_code == 200
        assert can_login(client, "ana@nexova.dev", "brand-new-pass-1")
        assert not can_login(client, "ana@nexova.dev", PASSWORD)
        assert client.get("/auth/me", headers=bearer(res.json()["access_token"])).status_code == 200


class TestEdgeCases:
    def test_other_sessions_end_after_the_change(self, client):
        headers = register_and_login(client, "ana@nexova.dev")
        time.sleep(1.1)
        _change(client, headers)
        assert client.get("/auth/me", headers=headers).status_code == 401

    def test_new_password_that_only_differs_in_case_is_allowed(self, client):
        headers = register_and_login(client, "ana@nexova.dev")
        assert _change(client, headers, new=PASSWORD.upper()).status_code == 200

    def test_open_reset_links_stop_working_after_a_change(self, client, outbox):
        headers = register_and_login(client, "ana@nexova.dev")
        client.post("/auth/forgot-password", json={"email": "ana@nexova.dev"})
        _change(client, headers)
        from conftest import reset_token

        res = client.post("/auth/reset-password", json={"token": reset_token(outbox[0]), "new_password": "hijack-pass-1"})
        assert res.status_code == 400


class TestFailureModes:
    def test_without_a_session_it_is_refused(self, client):
        assert _change(client, {}).status_code == 401

    def test_wrong_current_password_changes_nothing(self, client):
        headers = register_and_login(client, "ana@nexova.dev")
        res = _change(client, headers, current="wrong-one")
        assert res.status_code == 400 and "current password" in res.json()["detail"]
        assert can_login(client, "ana@nexova.dev", PASSWORD)

    def test_new_password_equal_to_the_current_one_is_refused(self, client):
        headers = register_and_login(client, "ana@nexova.dev")
        assert _change(client, headers, new=PASSWORD).status_code == 400

    @pytest.mark.parametrize("current,new", [("", "brand-new-pass-1"), (PASSWORD, "short"), (PASSWORD, "ñ" * 40)])
    def test_empty_or_invalid_fields_are_rejected(self, client, current, new):
        headers = register_and_login(client, "ana@nexova.dev")
        assert _change(client, headers, current=current, new=new).status_code == 422
        assert can_login(client, "ana@nexova.dev", PASSWORD)
