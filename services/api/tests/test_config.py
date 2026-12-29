"""config.py and CORS: settings the authentication logic depends on."""

import pytest

import config


class TestHappyPath:
    def test_defaults_are_30_minute_tokens_and_the_three_local_frontends(self, monkeypatch, fresh_settings):
        for name in ("ACCESS_TOKEN_EXPIRE_MINUTES", "RESET_TOKEN_EXPIRE_MINUTES", "CORS_ORIGINS"):
            monkeypatch.delenv(name, raising=False)
        s = config.Settings()
        assert s.access_token_expire_minutes == 30 and s.reset_token_expire_minutes == 30
        assert s.allowed_origins == ["http://localhost:3000", "http://localhost:3001", "http://localhost:3002"]

    @pytest.mark.parametrize("method", ["GET", "POST", "PUT", "PATCH", "DELETE"])
    def test_cors_allows_every_method_the_frontends_use(self, client, method):
        res = client.options("/profiles/me", headers={
            "Origin": "http://localhost:3001",
            "Access-Control-Request-Method": method,
            "Access-Control-Request-Headers": "authorization,content-type",
        })
        assert res.status_code == 200 and res.headers["access-control-allow-origin"] == "http://localhost:3001"


class TestEdgeCases:
    @pytest.mark.parametrize("value,expected", [("5", 15), ("90", 60), ("45", 45)])
    def test_reset_link_lifetime_is_kept_between_15_and_60_minutes(self, monkeypatch, value, expected):
        monkeypatch.setenv("RESET_TOKEN_EXPIRE_MINUTES", value)
        assert config.Settings().reset_token_expire_minutes == expected

    def test_origins_are_trimmed_and_lose_their_trailing_slash(self, monkeypatch):
        monkeypatch.setenv("CORS_ORIGINS", " https://a.example/ , ,https://b.example")
        assert config.Settings().allowed_origins == ["https://a.example", "https://b.example"]


class TestFailureModes:
    @pytest.mark.parametrize("value", [None, "", "   "])
    def test_missing_secret_stops_the_app_with_a_clear_message(self, monkeypatch, value):
        if value is None:
            monkeypatch.delenv("JWT_SECRET_KEY", raising=False)
        else:
            monkeypatch.setenv("JWT_SECRET_KEY", value)
        with pytest.raises(RuntimeError, match="JWT_SECRET_KEY is not set"):
            config.Settings()

    def test_unknown_origin_is_not_allowed_by_cors(self, client):
        res = client.options("/profiles/me", headers={
            "Origin": "https://evil.example", "Access-Control-Request-Method": "GET"})
        assert res.headers.get("access-control-allow-origin") != "https://evil.example"
