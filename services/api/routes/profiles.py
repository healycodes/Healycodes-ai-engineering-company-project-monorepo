"""Profiles: display name and contact data, one per user."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from auth.dependencies import ensure_self_or_admin, get_current_user
from users import service
from users.models import Profile, ProfileFields, User

router = APIRouter(prefix="/profiles", tags=["profiles"])


@router.get("/me", response_model=Profile, summary="My profile")
def my_profile(current: User = Depends(get_current_user)) -> Profile:
    return service.get_profile(current.id)


@router.put("/me", response_model=Profile, summary="Update my name, phone and address")
def update_my_profile(body: ProfileFields, current: User = Depends(get_current_user)) -> Profile:
    return service.update_profile(current.id, body)


@router.get("/{user_id}", response_model=Profile, summary="Someone's profile (yourself, or anyone if admin)")
def get_profile(user_id: int, current: User = Depends(get_current_user)) -> Profile:
    ensure_self_or_admin(current, user_id)
    service.get_user_by_id(user_id)  # 404 if the user doesn't exist
    return service.get_profile(user_id)


@router.put("/{user_id}", response_model=Profile, summary="Update someone's profile (owner or admin only)")
def update_profile(user_id: int, body: ProfileFields, current: User = Depends(get_current_user)) -> Profile:
    ensure_self_or_admin(current, user_id)
    service.get_user_by_id(user_id)
    return service.update_profile(user_id, body)
