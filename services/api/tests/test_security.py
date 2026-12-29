"""auth/security.py: password hashing and token logic, tested without HTTP.

These are the functions last week's regression broke (token expiry), so they
are tested directly: what they decide, not how an endpoint answers.
"""

from datetime import datetime, timedelta, timezone

import pytest
from jose import jwt

from auth.security import (
    TokenError,
    create_access_token,
    create_reset_token,
    decode_access_token,
    decode_reset_token,
    hash_password,
    hash_token_id,
    verify_password,
)
from conftest import SECRET


def _sign(claims: dict, secret: str = SECRET) -> str:
    return jwt.encode(claims, secret, algorithm="HS256")


def _now() -> datetime:
    return datetime.now(timezone.utc)


class TestHappyPath:
    def test_hash_then_verify_the_same_password(self):
        hashed = hash_password("correct-horse-1")
        assert hashed.startswith("$2b$") and "correct-horse-1" not in hashed
        assert verify_password("correct-horse-1", hashed)

    def test_same_password_gets_a_different_hash_each_time(self):
        assert hash_password("same-pass-123") != hash_password("same-pass-123")  # random salt

    def test_access_token_round_trip_keeps_user_id(self):
        token, expires_in = create_access_token(7, "user")
        user_id, issued_at = decode_access_token(token)
        assert user_id == 7
        assert abs(issued_at - _now().timestamp()) < 5

    def test_access_token_lives_for_the_configured_minutes(self):
        token, expires_in = create_access_token(1, "user")
        claims = jwt.get_unverified_claims(token)
        assert expires_in == 30 * 60
        assert claims["exp"] - claims["iat"] == 30 * 60
        assert claims["type"] == "access" and claims["role"] == "user"

    def test_reset_token_round_trip(self):
        token, jti, expires_at = create_reset_token(3)
        user_id, decoded_jti, _ = decode_reset_token(token)
        assert (user_id, decoded_jti) == (3, jti)
        assert timedelta(minutes=29) < expires_at - _now() <= timedelta(minutes=30)

    def test_token_id_hash_is_stable_and_hides_the_id(self):
        assert hash_token_id("abc") == hash_token_id("abc")
        assert "abc" not in hash_token_id("abc") and len(hash_token_id("abc")) == 64


class TestEdgeCases:
    def test_password_with_spaces_is_verified_exactly(self):
        hashed = hash_password("  spaced pass  ")
        assert verify_password("  spaced pass  ", hashed)
        assert not verify_password("spaced pass", hashed)

    def test_token_that_expires_in_the_future_is_still_valid(self):
        token = _sign({"sub": "5", "type": "access", "iat": _now(), "exp": _now() + timedelta(seconds=30)})
        assert decode_access_token(token)[0] == 5

    def test_two_reset_tokens_for_the_same_user_have_different_ids(self):
        assert create_reset_token(1)[1] != create_reset_token(1)[1]

    def test_verify_against_a_broken_hash_is_false_not_a_crash(self):
        assert verify_password("anything-123", "not-a-bcrypt-hash") is False

    def test_verify_a_password_too_long_for_bcrypt_is_false_not_a_crash(self):
        assert verify_password("ñ" * 60, hash_password("correct-horse-1")) is False


class TestFailureModes:
    def test_wrong_password_does_not_verify(self):
        assert not verify_password("wrong-pass-1", hash_password("correct-horse-1"))

    def test_expired_access_token_is_rejected_with_a_clear_reason(self):
        past = _now() - timedelta(minutes=1)
        token = _sign({"sub": "1", "type": "access", "iat": past - timedelta(minutes=30), "exp": past})
        with pytest.raises(TokenError, match="expired"):
            decode_access_token(token)

    @pytest.mark.parametrize("token", ["", "not-a-jwt", "a.b.c"])
    def test_malformed_access_token_is_rejected(self, token):
        with pytest.raises(TokenError, match="Invalid token"):
            decode_access_token(token)

    def test_token_signed_with_another_secret_is_rejected(self):
        forged = _sign({"sub": "1", "type": "access", "exp": _now() + timedelta(minutes=5)}, "attacker-secret")
        with pytest.raises(TokenError):
            decode_access_token(forged)

    def test_reset_token_cannot_be_used_as_a_session(self):
        token, _, _ = create_reset_token(1)
        with pytest.raises(TokenError):
            decode_access_token(token)

    def test_session_token_cannot_be_used_to_reset_a_password(self):
        token, _ = create_access_token(1, "user")
        with pytest.raises(TokenError, match="not valid"):
            decode_reset_token(token)

    @pytest.mark.parametrize("claims", [
        {"type": "access", "sub": "not-a-number"},
        {"type": "access"},  # no sub
    ])
    def test_access_token_without_a_usable_user_id_is_rejected(self, claims):
        with pytest.raises(TokenError):
            decode_access_token(_sign({**claims, "exp": _now() + timedelta(minutes=5)}))

    def test_reset_token_without_an_id_is_rejected(self):
        token = _sign({"sub": "1", "type": "password_reset", "exp": _now() + timedelta(minutes=5)})
        with pytest.raises(TokenError):
            decode_reset_token(token)

    def test_expired_reset_token_is_rejected(self):
        past = _now() - timedelta(minutes=1)
        token = _sign({"sub": "1", "type": "password_reset", "jti": "x", "exp": past})
        with pytest.raises(TokenError, match="expired"):
            decode_reset_token(token)
