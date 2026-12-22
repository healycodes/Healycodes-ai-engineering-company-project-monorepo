"""Password hashing (libpass/bcrypt) and JWT signing (python-jose)."""

from __future__ import annotations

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
    """Return (user id, issued-at timestamp) from a valid token, or raise TokenError."""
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
        return int(claims["sub"]), int(claims["iat"])
    except (KeyError, TypeError, ValueError) as exc:
        raise TokenError("Invalid token.") from exc
