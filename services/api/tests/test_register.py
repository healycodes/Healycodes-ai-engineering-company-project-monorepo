"""POST /users: registration. What the API decides about who can sign up and what gets stored."""

import pytest

import database
from conftest import can_login
from users import service


def _register(client, **body):
    return client.post("/users", json={"email": "ana@nexova.dev", "password": "s3cret-pass", **body})


class TestHappyPath:
    def test_creates_a_user_with_role_user_and_a_linked_profile(self, client):
        res = _register(client, name="Ana López", phone="+34 600 000 000", address="Valencia")
        assert res.status_code == 201
        user = service.get_user_by_email("ana@nexova.dev")
        assert user.role.value == "user" and user.is_active
        profile = service.get_profile(user.id)
        assert (profile.name, profile.phone, profile.address) == ("Ana López", "+34 600 000 000", "Valencia")

    def test_name_and_contact_data_live_on_the_profile_not_the_user(self, client):
        _register(client, name="Ana")
        raw_user = database.users_table().all()[0]
        assert set(raw_user) == {"uuid", "email", "hashed_password", "is_active", "role", "created_at"}

    def test_only_a_bcrypt_hash_is_stored(self, client):
        _register(client, password="plain-text-pw")
        stored = database.users_table().all()[0]["hashed_password"]
        assert stored.startswith("$2b$") and "plain-text-pw" not in stored
        assert "plain-text-pw" not in open(database._open["auth"][0], encoding="utf-8").read()

    def test_new_user_can_log_in_right_away(self, client):
        _register(client)
        assert can_login(client, "ana@nexova.dev", "s3cret-pass")


class TestEdgeCases:
    def test_email_is_stored_lowercase(self, client):
        _register(client, email="  Ana@Nexova.DEV ")
        assert service.get_user_by_email("ana@nexova.dev") is not None

    def test_same_email_with_different_case_is_a_duplicate(self, client):
        _register(client)
        assert _register(client, email="ANA@nexova.dev").status_code == 409
        assert len(database.users_table()) == 1

    def test_password_of_exactly_8_and_72_characters_is_accepted(self, client):
        assert _register(client, email="a8@nexova.dev", password="x" * 8).status_code == 201
        assert _register(client, email="a72@nexova.dev", password="x" * 72).status_code == 201

    def test_spaces_at_the_ends_of_a_password_are_kept(self, client):
        """Bug found while writing this suite: the spaces were stripped, so this login failed."""
        assert _register(client, password="  secret-pass  ").status_code == 201
        assert can_login(client, "ana@nexova.dev", "  secret-pass  ")
        assert not can_login(client, "ana@nexova.dev", "secret-pass")

    def test_profile_fields_are_optional(self, client):
        assert _register(client).status_code == 201
        assert service.get_profile(service.get_user_by_email("ana@nexova.dev").id).name is None


class TestFailureModes:
    def test_cannot_choose_your_own_role(self, client):
        assert _register(client, role="admin").status_code == 422
        assert len(database.users_table()) == 0

    @pytest.mark.parametrize("body", [
        {"email": "not-an-email"},
        {"password": "short"},
        {"password": "x" * 73},
        {"password": ""},
        {"email": ""},
    ])
    def test_invalid_input_creates_nothing(self, client, body):
        assert _register(client, **body).status_code == 422
        assert len(database.users_table()) == 0

    def test_missing_password_is_rejected(self, client):
        assert client.post("/users", json={"email": "ana@nexova.dev"}).status_code == 422

    def test_password_longer_than_72_bytes_is_rejected_not_a_crash(self, client):
        """Bug found while writing this suite: 40 'ñ' are 80 bytes and bcrypt raised, giving a 500."""
        res = _register(client, password="ñ" * 40)
        assert res.status_code == 422
        assert "too long" in res.json()["detail"][0]["msg"]
        assert len(database.users_table()) == 0
