"""User management (credentials only). Everything except registration requires a token."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Response, status

from auth.dependencies import ensure_self_or_admin, get_current_user
from users import service
from users.models import Role, User, UserCreate, UserUpdate

router = APIRouter(prefix="/users", tags=["users"])


@router.post("", response_model=User, status_code=status.HTTP_201_CREATED, summary="Register (public)")
def register(body: UserCreate) -> User:
    """Creates the user with role `user` and the linked profile (name, phone, address)."""
    return service.create_user(body)


@router.get("", response_model=list[User], summary="List users")
def list_users(_: User = Depends(get_current_user)) -> list[User]:
    return service.list_users()


@router.get("/{user_id}", response_model=User, summary="Get one user (yourself, or anyone if admin)")
def get_user(user_id: int, current: User = Depends(get_current_user)) -> User:
    ensure_self_or_admin(current, user_id)
    return service.get_user_by_id(user_id)


@router.put("/{user_id}", response_model=User, summary="Update credentials (yourself, or anyone if admin)")
def update_user(user_id: int, body: UserUpdate, current: User = Depends(get_current_user)) -> User:
    ensure_self_or_admin(current, user_id)
    if current.role != Role.ADMIN and (body.role is not None or body.is_active is not None):
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Only an admin can change roles or disable accounts.")
    target = service.get_user_by_id(user_id)
    demoting_last_admin = (
        target.role == Role.ADMIN
        and ((body.role is not None and body.role != Role.ADMIN) or body.is_active is False)
        and service.count_admins() <= 1
    )
    if demoting_last_admin:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="This is the last admin. Make someone else admin first.")
    return service.update_user(user_id, body)


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete a user and their profile")
def delete_user(user_id: int, current: User = Depends(get_current_user)) -> Response:
    ensure_self_or_admin(current, user_id)
    target = service.get_user_by_id(user_id)
    if target.role == Role.ADMIN and service.count_admins() <= 1:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="This is the last admin. Make someone else admin first.")
    service.delete_user(user_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
