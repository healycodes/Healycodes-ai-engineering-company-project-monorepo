"""A token to try the server by hand, for example in MCP Playground. It lasts 5 minutes.

    python3 mcps/company-tools/get_token.py                                  all the permissions
    python3 mcps/company-tools/get_token.py incidents:read inventory:read    only these
"""

import base64
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ALL = ["incidents:read", "incidents:write", "inventory:read"]


def setting(name: str, default: str = "") -> str:
    if value := os.getenv(name):
        return value
    for file in (Path(__file__).resolve().parents[2] / ".env", Path(__file__).resolve().parent / ".env"):
        if file.exists() and (found := re.search(rf"^{name}=(.+)$", file.read_text(encoding="utf-8"), re.MULTILINE)):
            return found[1].strip()
    return default


def main() -> int:
    scopes = sys.argv[1:] or ALL
    secret = setting("MCP_TESTER_CLIENT_SECRET")
    if not secret:
        print("MCP_TESTER_CLIENT_SECRET is empty. First run: python3 mcps/company-tools/prepare.py", file=sys.stderr)
        return 2
    address = f"http://localhost:{setting('KEYCLOAK_PORT', '8080')}/realms/nexova/protocol/openid-connect/token"
    request = urllib.request.Request(
        address, data=urllib.parse.urlencode({"grant_type": "client_credentials", "scope": " ".join(scopes)}).encode(),
        headers={"Authorization": "Basic " + base64.b64encode(f"nexova-mcp-tester:{secret}".encode()).decode()})
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            print(json.load(response)["access_token"])
    except urllib.error.HTTPError as error:
        print("The login provider said no:", json.load(error).get("error_description", error.code), file=sys.stderr)
        return 1
    except OSError:
        print("The login provider doesn't answer. Is `docker compose up` running?", file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
