"""Reusable FastAPI dependencies for authentication and ownership checks."""

from __future__ import annotations

from datetime import datetime

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer

from auth.security import TokenError, decode_access_token
from users import service
from users.models import Role, User

# tokenUrl powers the "Authorize" button in /docs (form login with username = email).
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/token", auto_error=False)


def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_current_user(token: str | None = Depends(oauth2_scheme)) -> User:
    """Extract the Bearer token, validate it, load the user. 401 if anything fails."""
    if not token:
        raise _unauthorized("Not authenticated. Log in and send 'Authorization: Bearer <token>'.")
    try:
        user_id, issued_at = decode_access_token(token)
    except TokenError as exc:
        raise _unauthorized(str(exc)) from exc
    doc = service.get_user_doc(user_id)
    if doc is None:
        raise _unauthorized("This account no longer exists.")
    # TinyDB can give a deleted user's id to a new user. A token older than the account belongs to the old one.
    if issued_at < int(datetime.fromisoformat(doc["created_at"]).timestamp()):
        raise _unauthorized("This account no longer exists.")
    # A password change or reset ends every session that started before it.
    if issued_at < int(doc.get("password_changed_at", 0)):
        raise _unauthorized("Your password was changed. Log in again.")
    if not doc.get("is_active", True):
        raise _unauthorized("This account is disabled.")
    return service.get_user_by_id(user_id)


def ensure_self_or_admin(current: User, user_id: int) -> None:
    """403 when a non-admin touches another user's credentials or profile."""
    if current.id != user_id and current.role != Role.ADMIN:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="You can only access your own account.")
