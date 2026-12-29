"""Authentication: login (JSON or form) and the current user."""

from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordRequestForm

from auth.dependencies import get_current_user
from auth.security import (
    TokenError,
    burn_time,
    create_access_token,
    create_reset_token,
    decode_reset_token,
    hash_token_id,
    verify_password,
)
from config import get_settings
from emailer import send_password_reset
from users import service
from users.models import (
    ChangePasswordRequest,
    ForgotPasswordRequest,
    LoginRequest,
    Me,
    Message,
    PasswordChanged,
    ResetPasswordRequest,
    Token,
    User,
)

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


# ----------------------------------------------------------------- password reset and change

FORGOT_MESSAGE = "If that address is registered, you'll receive a link shortly."
MAX_RESETS_PER_HOUR = 5


def _reset_link_base(request: Request) -> str:
    """Send the link back to the frontend that asked, if it's one of ours; else FRONTEND_URL.
    Never trust an unknown Origin: that would let anyone send phishing links in our emails."""
    settings = get_settings()
    origin = (request.headers.get("origin") or "").rstrip("/")
    return origin if origin in settings.allowed_origins else settings.frontend_url


@router.post("/forgot-password", response_model=Message, summary="Email a password reset link")
def forgot_password(body: ForgotPasswordRequest, request: Request, tasks: BackgroundTasks) -> Message:
    """Always answers 200 with the same message, whether or not the email is registered."""
    doc = service.get_user_doc_by_email(body.email)
    if doc is None or not doc.get("is_active", True):
        return Message(message=FORGOT_MESSAGE)
    if service.recent_reset_requests(doc.doc_id) >= MAX_RESETS_PER_HOUR:
        return Message(message=FORGOT_MESSAGE)  # rate limited, silently
    token, jti, expires_at = create_reset_token(doc.doc_id)
    service.record_reset_token(doc.doc_id, hash_token_id(jti), expires_at)
    link = f"{_reset_link_base(request)}/reset-password?token={token}"
    name = service.get_profile(doc.doc_id).name
    # Sent after the response, so the reply time doesn't reveal whether the email exists.
    tasks.add_task(send_password_reset, doc["email"], link, name)
    return Message(message=FORGOT_MESSAGE)


@router.post("/reset-password", response_model=Message, summary="Set a new password with a reset link")
def reset_password(body: ResetPasswordRequest) -> Message:
    """400 for an invalid, expired or already-used token. Each token works once."""
    try:
        user_id, jti, issued_at = decode_reset_token(body.token)
    except TokenError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    doc = service.get_user_doc(user_id)
    if doc is None or not doc.get("is_active", True):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="This reset link is not valid. Request a new one.")
    if issued_at < service.password_changed_at(user_id) or not service.consume_reset_token(user_id, hash_token_id(jti)):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="This reset link has already been used. Request a new one.")
    service.set_password(user_id, body.new_password)
    return Message(message="Your password has been reset. You can log in now.")


@router.post("/change-password", response_model=PasswordChanged, summary="Change my password (logged in)")
def change_password(body: ChangePasswordRequest, current: User = Depends(get_current_user)) -> PasswordChanged:
    """400 if the current password is wrong. Other sessions end; this one gets a fresh token."""
    doc = service.get_user_doc(current.id)
    if not verify_password(body.current_password, doc["hashed_password"]):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Your current password is not correct.")
    if body.new_password == body.current_password:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Choose a password different from the current one.")
    service.set_password(current.id, body.new_password)
    token, expires_in = create_access_token(current.id, current.role.value)
    return PasswordChanged(access_token=token, expires_in=expires_in, message="Your password has been changed.")
