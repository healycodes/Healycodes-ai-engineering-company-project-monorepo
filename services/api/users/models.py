"""User (credentials only) and Profile (name and contact data) models.

User and Profile are stored in TinyDB only. Other modules refer to a user by
`uuid` (stored as `user_uuid` in relational tables). The TinyDB id is not used
there because TinyDB can give a deleted user's id to someone new.
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum

from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field, StringConstraints


class Role(str, Enum):
    ADMIN = "admin"
    MANAGER = "manager"
    USER = "user"


BCRYPT_MAX_BYTES = 72


def _fits_bcrypt(value: str) -> str:
    # bcrypt only reads 72 bytes and the library raises past that. Accented letters and emoji
    # take 2 to 4 bytes each, so 72 characters can be more than 72 bytes.
    if len(value.encode("utf-8")) > BCRYPT_MAX_BYTES:
        raise ValueError("Password is too long. Use fewer characters, or fewer accented letters and emoji.")
    return value


# Passwords are kept exactly as typed: never strip spaces (models below strip other strings).
Password = Annotated[
    str,
    StringConstraints(strip_whitespace=False, min_length=8, max_length=72),
    AfterValidator(_fits_bcrypt),
    Field(description="8 to 72 characters, kept exactly as typed"),
]


class ProfileFields(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str | None = Field(None, max_length=120, examples=["Ana López"])
    phone: str | None = Field(None, max_length=40, examples=["+34 600 000 000"])
    address: str | None = Field(None, max_length=200, examples=["Calle Colón 1, Valencia"])


class UserCreate(BaseModel):
    """POST /users. Role cannot be chosen here: every new account is a `user`."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    email: EmailStr
    password: Password
    name: str | None = Field(None, max_length=120)
    phone: str | None = Field(None, max_length=40)
    address: str | None = Field(None, max_length=200)


class UserUpdate(BaseModel):
    """PUT /users/{id}. Credentials only. `role` and `is_active` are admin-only."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    email: EmailStr | None = None
    password: Password | None = None
    role: Role | None = None
    is_active: bool | None = None


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class User(BaseModel):
    """Public view of a user. The password hash is never returned."""

    id: int
    uuid: str
    email: EmailStr
    role: Role
    is_active: bool
    created_at: datetime


class Profile(BaseModel):
    id: int
    user_id: int
    name: str | None = None
    phone: str | None = None
    address: str | None = None


class Me(User):
    profile: Profile | None


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int = Field(..., description="Seconds until the token expires")


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token: str = Field(..., min_length=10)
    new_password: Password


class ChangePasswordRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    current_password: str = Field(..., min_length=1)
    new_password: Password


class Message(BaseModel):
    message: str


class PasswordChanged(Token):
    """The old sessions end with the change, so a fresh token is returned for this one."""

    message: str
