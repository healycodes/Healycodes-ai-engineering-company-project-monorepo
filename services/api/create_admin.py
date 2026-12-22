"""Create the first admin account (or promote an existing user).

    uv run create-admin

Asks for the email and password in the terminal. Registration through
POST /users always creates a plain `user`, so this is how the first admin
is made.
"""

from __future__ import annotations

import getpass
import sys

from pydantic import ValidationError

from users import service
from users.models import Role, UserCreate, UserUpdate


def main() -> None:
    email = input("Admin email: ").strip()
    existing = service.get_user_by_email(email) if email else None
    if existing:
        service.update_user(existing.id, UserUpdate(role=Role.ADMIN, is_active=True))
        print(f"{existing.email} is now an admin.")
        return
    password = getpass.getpass("Password (8+ characters): ")
    try:
        user = service.create_user(UserCreate(email=email, password=password), role=Role.ADMIN)
    except ValidationError as exc:
        sys.exit("Not created: " + "; ".join(e["msg"] for e in exc.errors()))
    print(f"Admin created: {user.email} (id {user.id})")


if __name__ == "__main__":
    main()
