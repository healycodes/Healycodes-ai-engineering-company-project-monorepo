"""Service layer for users and profiles (TinyDB).

Routes call these functions; they never touch TinyDB directly.
"""

from __future__ import annotations

import time
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, status
from tinydb import Query

from auth.security import hash_password
from database import lock, password_resets_table, profiles_table, users_table
from users.models import Profile, ProfileFields, Role, User, UserCreate, UserUpdate

Q = Query()


def _norm(email: str) -> str:
    return email.strip().lower()


def _uuid_of(doc) -> str:
    """The user's permanent id. Accounts created before it existed get one the first time."""
    if not doc.get("uuid"):
        with lock:
            doc = users_table().get(doc_id=doc.doc_id) or doc
            if not doc.get("uuid"):
                doc["uuid"] = str(uuid.uuid4())
                users_table().update({"uuid": doc["uuid"]}, doc_ids=[doc.doc_id])
    return doc["uuid"]


def _user_out(doc) -> User:
    return User(id=doc.doc_id, uuid=_uuid_of(doc), email=doc["email"], role=doc["role"], is_active=doc["is_active"],
                created_at=doc["created_at"])


def _profile_out(doc) -> Profile:
    return Profile(id=doc.doc_id, user_id=doc["user_id"], name=doc.get("name"), phone=doc.get("phone"),
                   address=doc.get("address"))


# ----------------------------------------------------------------- users

def create_user(data: UserCreate, role: Role = Role.USER, user_uuid: str | None = None) -> User:
    """Register a user (password hashed) and create the linked profile in the same operation."""
    email = _norm(data.email)
    with lock:
        if users_table().contains(Q.email == email):
            raise HTTPException(status.HTTP_409_CONFLICT, detail="An account with this email already exists.")
        user_id = users_table().insert({
            "uuid": user_uuid or str(uuid.uuid4()),
            "email": email,
            "hashed_password": hash_password(data.password),
            "is_active": True,
            "role": role.value,
            "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        })
        profiles_table().insert({"user_id": user_id, "name": data.name, "phone": data.phone, "address": data.address})
        return _user_out(users_table().get(doc_id=user_id))


def get_user_doc(user_id: int):
    """Raw TinyDB record, including the hash (used by login and the auth dependency)."""
    with lock:  # two requests reading the JSON file at once would break each other
        return users_table().get(doc_id=user_id)


def get_user_by_id(user_id: int) -> User:
    with lock:
        doc = users_table().get(doc_id=user_id)
    if doc is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=f"User {user_id} not found.")
    return _user_out(doc)


def get_user_doc_by_email(email: str):
    with lock:
        return users_table().get(Q.email == _norm(email))


def get_user_by_email(email: str) -> User | None:
    doc = get_user_doc_by_email(email)
    return _user_out(doc) if doc else None


def list_users() -> list[User]:
    with lock:
        return [_user_out(d) for d in sorted(users_table().all(), key=lambda d: d.doc_id)]


def update_user(user_id: int, data: UserUpdate) -> User:
    changes = data.model_dump(exclude_unset=True, exclude_none=True)
    with lock:
        if users_table().get(doc_id=user_id) is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail=f"User {user_id} not found.")
        update: dict = {}
        if "email" in changes:
            email = _norm(changes["email"])
            other = users_table().get(Q.email == email)
            if other is not None and other.doc_id != user_id:
                raise HTTPException(status.HTTP_409_CONFLICT, detail="An account with this email already exists.")
            update["email"] = email
        if "password" in changes:
            update["hashed_password"] = hash_password(changes["password"])
            update["password_changed_at"] = int(time.time())
        if "role" in changes:
            update["role"] = Role(changes["role"]).value
        if "is_active" in changes:
            update["is_active"] = bool(changes["is_active"])
        if update:
            users_table().update(update, doc_ids=[user_id])
        return _user_out(users_table().get(doc_id=user_id))


def delete_user(user_id: int) -> None:
    """Delete the user and the linked profile."""
    with lock:
        if users_table().get(doc_id=user_id) is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail=f"User {user_id} not found.")
        users_table().remove(doc_ids=[user_id])
        profiles_table().remove(Q.user_id == user_id)


def count_admins() -> int:
    with lock:
        return users_table().count((Q.role == Role.ADMIN.value) & (Q.is_active == True))  # noqa: E712


# ----------------------------------------------------------------- profiles

def get_profile(user_id: int) -> Profile:
    with lock:
        doc = profiles_table().get(Q.user_id == user_id)
        if doc is None:  # self-heal: every user has a profile
            profiles_table().insert({"user_id": user_id, "name": None, "phone": None, "address": None})
            doc = profiles_table().get(Q.user_id == user_id)
    return _profile_out(doc)


def update_profile(user_id: int, data: ProfileFields) -> Profile:
    get_profile(user_id)  # make sure it exists
    with lock:
        profiles_table().update(data.model_dump(exclude_unset=True), Q.user_id == user_id)
    return get_profile(user_id)


# ----------------------------------------------------------------- passwords and reset tokens

def set_password(user_id: int, new_password: str) -> None:
    """Hash and store a new password. Sessions and reset links issued before now stop working."""
    with lock:
        users_table().update(
            {"hashed_password": hash_password(new_password), "password_changed_at": int(time.time())},
            doc_ids=[user_id],
        )
        # Any other reset link still waiting for this user is now useless.
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        password_resets_table().update({"used_at": now}, (Q.user_id == user_id) & (Q.used_at == None))  # noqa: E711


def record_reset_token(user_id: int, jti_hash: str, expires_at: datetime) -> None:
    with lock:
        password_resets_table().insert({
            "user_id": user_id,
            "jti_hash": jti_hash,
            "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "expires_at": expires_at.isoformat(timespec="seconds"),
            "used_at": None,
        })


def recent_reset_requests(user_id: int, window: timedelta = timedelta(hours=1)) -> int:
    since = (datetime.now(timezone.utc) - window).isoformat(timespec="seconds")
    with lock:
        return password_resets_table().count((Q.user_id == user_id) & (Q.created_at >= since))


def consume_reset_token(user_id: int, jti_hash: str) -> bool:
    """Mark a reset token as used. False if it is unknown, for another user, or already used."""
    with lock:
        row = password_resets_table().get(Q.jti_hash == jti_hash)
        if row is None or row["user_id"] != user_id or row.get("used_at"):
            return False
        password_resets_table().update(
            {"used_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}, doc_ids=[row.doc_id]
        )
        return True


def password_changed_at(user_id: int) -> int:
    doc = get_user_doc(user_id)
    return int(doc.get("password_changed_at", 0)) if doc else 0
