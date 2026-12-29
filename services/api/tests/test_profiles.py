"""/profiles: name, phone and address. Owner or admin only."""

from conftest import make_admin, me_id, register_and_login


class TestHappyPath:
    def test_i_can_read_and_update_my_profile(self, client):
        headers = register_and_login(client, "own@nexova.dev")
        updated = client.put("/profiles/me", json={"name": "Owen", "phone": "555", "address": "Miami"}, headers=headers).json()
        assert (updated["name"], updated["phone"], updated["address"]) == ("Owen", "555", "Miami")
        assert client.get("/profiles/me", headers=headers).json()["name"] == "Owen"

    def test_admin_can_update_someone_elses_profile(self, client):
        admin = make_admin(client)
        uid = me_id(client, register_and_login(client, "u@nexova.dev"))
        assert client.put(f"/profiles/{uid}", json={"name": "Set by admin"}, headers=admin).json()["name"] == "Set by admin"
        assert client.get(f"/profiles/{uid}", headers=admin).json()["name"] == "Set by admin"


class TestEdgeCases:
    def test_partial_update_keeps_the_other_fields(self, client):
        headers = register_and_login(client, "own@nexova.dev", name="Owen", phone="555")
        client.put("/profiles/me", json={"address": "Valencia"}, headers=headers)
        body = client.get("/profiles/me", headers=headers).json()
        assert (body["name"], body["phone"], body["address"]) == ("Owen", "555", "Valencia")

    def test_a_field_can_be_cleared_with_null(self, client):
        headers = register_and_login(client, "own@nexova.dev", phone="555")
        client.put("/profiles/me", json={"phone": None}, headers=headers)
        assert client.get("/profiles/me", headers=headers).json()["phone"] is None

    def test_spaces_around_the_name_are_removed(self, client):
        headers = register_and_login(client)
        assert client.put("/profiles/me", json={"name": "  Ana  "}, headers=headers).json()["name"] == "Ana"

    def test_i_can_reach_my_own_profile_by_id(self, client):
        headers = register_and_login(client)
        assert client.get(f"/profiles/{me_id(client, headers)}", headers=headers).status_code == 200


class TestFailureModes:
    def test_a_user_cannot_read_or_change_another_users_profile(self, client):
        alice = register_and_login(client, "alice@nexova.dev")
        bob = register_and_login(client, "bob@nexova.dev")
        bob_id = me_id(client, bob)
        assert client.get(f"/profiles/{bob_id}", headers=alice).status_code == 403
        assert client.put(f"/profiles/{bob_id}", json={"name": "Hacked"}, headers=alice).status_code == 403
        assert client.get("/profiles/me", headers=bob).json()["name"] is None

    def test_profile_of_an_unknown_user_is_404(self, client):
        admin = make_admin(client)
        assert client.get("/profiles/999", headers=admin).status_code == 404

    def test_unknown_fields_and_too_long_values_are_rejected(self, client):
        headers = register_and_login(client)
        assert client.put("/profiles/me", json={"email": "x@nexova.dev"}, headers=headers).status_code == 422
        assert client.put("/profiles/me", json={"name": "x" * 121}, headers=headers).status_code == 422
