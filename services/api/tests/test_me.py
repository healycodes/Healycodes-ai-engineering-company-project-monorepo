"""GET /auth/me: the logged-in user's account and profile."""

from conftest import bearer, register_and_login
from users import service


class TestHappyPath:
    def test_returns_my_email_role_and_profile(self, client):
        headers = register_and_login(client, "hugo@nexova.dev", name="Hugo", phone="123", address="Miami")
        body = client.get("/auth/me", headers=headers).json()
        assert (body["email"], body["role"]) == ("hugo@nexova.dev", "user")
        assert (body["profile"]["name"], body["profile"]["address"]) == ("Hugo", "Miami")

    def test_never_exposes_the_password_hash(self, client):
        headers = register_and_login(client)
        assert "hashed_password" not in client.get("/auth/me", headers=headers).text


class TestEdgeCases:
    def test_two_users_each_see_only_themselves(self, client):
        ana = register_and_login(client, "ana@nexova.dev")
        bob = register_and_login(client, "bob@nexova.dev")
        assert client.get("/auth/me", headers=ana).json()["email"] == "ana@nexova.dev"
        assert client.get("/auth/me", headers=bob).json()["email"] == "bob@nexova.dev"

    def test_a_missing_profile_is_recreated_empty(self, client):
        import database

        headers = register_and_login(client, "ana@nexova.dev")
        database.profiles_table().truncate()
        profile = client.get("/auth/me", headers=headers).json()["profile"]
        assert profile["name"] is None and profile["user_id"] == service.get_user_by_email("ana@nexova.dev").id

    def test_reflects_a_role_change_without_logging_in_again(self, client):
        from users.models import Role, UserUpdate

        headers = register_and_login(client, "ana@nexova.dev")
        uid = service.get_user_by_email("ana@nexova.dev").id
        service.update_user(uid, UserUpdate(role=Role.MANAGER))
        assert client.get("/auth/me", headers=headers).json()["role"] == "manager"


class TestFailureModes:
    def test_without_a_token_it_is_refused(self, client):
        assert client.get("/auth/me").status_code == 401

    def test_with_a_garbage_token_it_is_refused(self, client):
        assert client.get("/auth/me", headers=bearer("garbage")).status_code == 401
