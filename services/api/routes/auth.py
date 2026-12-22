"""Authentication: login (JSON or form) and the current user."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm

from auth.dependencies import get_current_user
from auth.security import burn_time, create_access_token, verify_password
from users import service
from users.models import LoginRequest, Me, Token, User

router = APIRouter(prefix="/auth", tags=["auth"])

BAD_LOGIN = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="Incorrect email or password.",
    headers={"WWW-Authenticate": "Bearer"},
)


def _login(email: str, password: str) -> Token:
    doc = service.get_user_doc_by_email(email)
    if doc is None:
        burn_time()  # same response time whether or not the email exists
        raise BAD_LOGIN
    if not verify_password(password, doc["hashed_password"]):
        raise BAD_LOGIN
    if not doc.get("is_active", True):
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="This account is disabled.")
    token, expires_in = create_access_token(doc.doc_id, doc["role"])
    return Token(access_token=token, expires_in=expires_in)


@router.post("/login", response_model=Token, summary="Log in with email and password (JSON)")
def login(body: LoginRequest) -> Token:
    return _login(body.email, body.password)


@router.post("/token", response_model=Token, summary="Log in with a form (used by the /docs Authorize button)")
def login_form(form: OAuth2PasswordRequestForm = Depends()) -> Token:
    """Same as /auth/login, as OAuth2 form fields. Put your email in `username`."""
    return _login(form.username, form.password)


@router.get("/me", response_model=Me, summary="Who am I: email, role and profile")
def me(current: User = Depends(get_current_user)) -> Me:
    return Me(**current.model_dump(), profile=service.get_profile(current.id))
