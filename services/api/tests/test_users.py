"""GET/PUT/DELETE /users: who can see and change which accounts."""

import pytest

import database
from conftest import can_login, make_admin, me_id, register_and_login


class TestHappyPath:
    def test_user_can_read_and_update_their_own_account(self, client):
        headers = register_and_login(client, "own@nexova.dev")
        uid = me_id(client, headers)
        assert client.get(f"/users/{uid}", headers=headers).status_code == 200
        res = client.put(f"/users/{uid}", json={"email": "own2@nexova.dev"}, headers=headers)
        assert res.json()["email"] == "own2@nexova.dev"
        assert can_login(client, "own2@nexova.dev", "correct-horse-1")

    def test_changing_my_password_here_works_and_ends_old_sessions(self, client):
        headers = register_and_login(client, "own@nexova.dev")
        uid = me_id(client, headers)
        import time
        time.sleep(1.1)  # tokens carry whole seconds
        assert client.put(f"/users/{uid}", json={"password": "new-password-9"}, headers=headers).status_code == 200
        assert can_login(client, "own@nexova.dev", "new-password-9")
        assert client.get("/auth/me", headers=headers).status_code == 401

    def test_admin_can_change_role_and_delete_another_user_with_their_profile(self, client):
        admin = make_admin(client)
        uid = me_id(client, register_and_login(client, "u@nexova.dev"))
        assert client.put(f"/users/{uid}", json={"role": "manager"}, headers=admin).json()["role"] == "manager"
        assert client.delete(f"/users/{uid}", headers=admin).status_code == 204
        assert database.profiles_table().search(lambda d: d["user_id"] == uid) == []

    def test_list_never_exposes_password_hashes(self, client):
        headers = register_and_login(client)
        body = client.get("/users", headers=headers).json()
        assert body and all("hashed_password" not in u for u in body)


class TestEdgeCases:
    def test_changing_email_to_one_already_taken_is_a_conflict(self, client):
        register_and_login(client, "taken@nexova.dev")
        headers = register_and_login(client, "me@nexova.dev")
        res = client.put(f"/users/{me_id(client, headers)}", json={"email": "TAKEN@nexova.dev"}, headers=headers)
        assert res.status_code == 409

    def test_setting_my_own_email_again_is_not_a_conflict(self, client):
        headers = register_and_login(client, "me@nexova.dev")
        res = client.put(f"/users/{me_id(client, headers)}", json={"email": "me@nexova.dev"}, headers=headers)
        assert res.status_code == 200

    def test_an_empty_update_changes_nothing(self, client):
        headers = register_and_login(client, "me@nexova.dev")
        res = client.put(f"/users/{me_id(client, headers)}", json={}, headers=headers)
        assert res.status_code == 200 and res.json()["email"] == "me@nexova.dev"

    def test_last_admin_cannot_be_demoted_or_deleted(self, client):
        admin = make_admin(client)
        aid = me_id(client, admin)
        assert client.put(f"/users/{aid}", json={"role": "user"}, headers=admin).status_code == 409
        assert client.delete(f"/users/{aid}", headers=admin).status_code == 409

    def test_an_admin_can_step_down_when_another_admin_exists(self, client):
        first = make_admin(client)
        make_admin(client, email="second-admin@nexova.dev")
        res = client.put(f"/users/{me_id(client, first)}", json={"role": "user"}, headers=first)
        assert res.status_code == 200 and res.json()["role"] == "user"


class TestFailureModes:
    def test_a_user_cannot_touch_another_users_account(self, client):
        alice = register_and_login(client, "alice@nexova.dev")
        bob_id = me_id(client, register_and_login(client, "bob@nexova.dev"))
        assert client.get(f"/users/{bob_id}", headers=alice).status_code == 403
        assert client.put(f"/users/{bob_id}", json={"email": "evil@nexova.dev"}, headers=alice).status_code == 403
        assert client.delete(f"/users/{bob_id}", headers=alice).status_code == 403

    @pytest.mark.parametrize("change", [{"role": "admin"}, {"is_active": False}])
    def test_a_user_cannot_change_their_own_role_or_status(self, client, change):
        headers = register_and_login(client)
        assert client.put(f"/users/{me_id(client, headers)}", json=change, headers=headers).status_code == 403
        assert client.get("/auth/me", headers=headers).json()["role"] == "user"

    def test_unknown_role_is_rejected(self, client):
        admin = make_admin(client)
        uid = me_id(client, register_and_login(client, "u@nexova.dev"))
        assert client.put(f"/users/{uid}", json={"role": "superuser"}, headers=admin).status_code == 422

    def test_unknown_user_is_404_for_an_admin(self, client):
        admin = make_admin(client)
        assert client.get("/users/999", headers=admin).status_code == 404
        assert client.put("/users/999", json={"email": "x@nexova.dev"}, headers=admin).status_code == 404
        assert client.delete("/users/999", headers=admin).status_code == 404

    def test_too_short_new_password_is_rejected(self, client):
        headers = register_and_login(client)
        assert client.put(f"/users/{me_id(client, headers)}", json={"password": "short"}, headers=headers).status_code == 422
