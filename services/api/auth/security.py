"""Password hashing (libpass/bcrypt) and JWT signing (python-jose)."""

from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from jose import ExpiredSignatureError, JWTError, jwt
from passlib.hash import bcrypt

from config import get_settings


def hash_password(password: str) -> str:
    return bcrypt.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    try:
        return bcrypt.verify(password, hashed)
    except (ValueError, TypeError):
        return False


# A real hash of a random password, used to keep login time the same whether or not the email exists.
_DUMMY_HASH = bcrypt.hash("not-a-real-password-0000")


def burn_time() -> None:
    bcrypt.verify("x", _DUMMY_HASH)


def create_access_token(user_id: int, role: str) -> tuple[str, int]:
    """Signed JWT carrying the TinyDB user id in `sub`. Returns (token, seconds until expiry)."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    expires = timedelta(minutes=settings.access_token_expire_minutes)
    claims = {"sub": str(user_id), "role": role, "iat": now, "exp": now + expires, "type": "access"}
    token = jwt.encode(claims, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)
    return token, int(expires.total_seconds())


class TokenError(Exception):
    """The token is missing, malformed, tampered with or expired."""


def decode_access_token(token: str) -> tuple[int, int]:
    """Return (user id, issued-at seconds) from a valid access token, or raise TokenError."""
    settings = get_settings()
    try:
        claims = jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
    except ExpiredSignatureError as exc:
        raise TokenError("Your session has expired. Log in again.") from exc
    except JWTError as exc:
        raise TokenError("Invalid token.") from exc
    if claims.get("type") != "access":
        raise TokenError("Invalid token.")
    try:
        return int(claims["sub"]), int(claims.get("iat", 0))
    except (KeyError, TypeError, ValueError) as exc:
        raise TokenError("Invalid token.") from exc


def access_token_expiry(token: str) -> int:
    """When a token that was already checked stops working, in seconds since 1970."""
    return int(jwt.get_unverified_claims(token)["exp"])


# ----------------------------------------------------------------- password reset tokens

def hash_token_id(jti: str) -> str:
    """Reset token ids are stored hashed, so a database leak can't be turned into reset links."""
    return hashlib.sha256(jti.encode()).hexdigest()


def create_reset_token(user_id: int) -> tuple[str, str, datetime]:
    """Short-lived signed JWT for one password reset. Returns (token, jti, expires_at)."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    expires = now + timedelta(minutes=settings.reset_token_expire_minutes)
    jti = secrets.token_urlsafe(24)
    claims = {"sub": str(user_id), "type": "password_reset", "jti": jti, "iat": now, "exp": expires}
    return jwt.encode(claims, settings.jwt_secret_key, algorithm=settings.jwt_algorithm), jti, expires


def decode_reset_token(token: str) -> tuple[int, str, int]:
    """Return (user id, jti, issued-at) from a valid reset token, or raise TokenError."""
    settings = get_settings()
    try:
        claims = jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
    except ExpiredSignatureError as exc:
        raise TokenError("This reset link has expired. Request a new one.") from exc
    except JWTError as exc:
        raise TokenError("This reset link is not valid. Request a new one.") from exc
    if claims.get("type") != "password_reset" or not claims.get("jti"):
        raise TokenError("This reset link is not valid. Request a new one.")
    try:
        return int(claims["sub"]), str(claims["jti"]), int(claims.get("iat", 0))
    except (KeyError, TypeError, ValueError) as exc:
        raise TokenError("This reset link is not valid. Request a new one.") from exc
