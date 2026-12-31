"""Create the account of this server in Nexova's API, a normal user. Running it again changes nothing."""

import sys

import httpx

import settings


def main() -> int:
    try:
        config = settings.load()
    except settings.MissingSettings as problem:
        print(problem, file=sys.stderr)
        return 2
    account = {"email": config.api_email, "password": config.api_password}
    with httpx.Client(base_url=config.api_url, timeout=10) as api:
        created = api.post("/users", json={**account, "name": "MCP server"})
        if created.status_code not in (201, 409):
            print(f"The API didn't accept the account ({created.status_code}). Check MCP_API_EMAIL and MCP_API_PASSWORD.", file=sys.stderr)
            return 1
        if not api.post("/auth/login", json=account).is_success:
            print(f"{config.api_email} already exists with another password. Fix MCP_API_PASSWORD or use another email.", file=sys.stderr)
            return 1
    print("The account of the MCP server is ready.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
