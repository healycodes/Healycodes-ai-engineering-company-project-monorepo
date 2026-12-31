"""Use every tool of the running server, as an external client would, and print what it answers.

    uv run --project mcps/company-tools python mcps/company-tools/try_tools.py

It creates one test ticket and discards it at the end.
"""

import asyncio
import json
import subprocess
import sys
from pathlib import Path

import httpx
from fastmcp import Client

HERE = Path(__file__).resolve().parent
URL = "http://localhost:8765/mcp"


def token(*scopes: str) -> str:
    done = subprocess.run([sys.executable, HERE / "get_token.py", *scopes], capture_output=True, text=True)
    if done.returncode:
        sys.exit(done.stderr.strip())
    return done.stdout.strip()


async def show(client: Client, heading: str, tool: str, **arguments) -> dict:
    result = await client.call_tool(tool, arguments, raise_on_error=False)
    print(f"\n{heading}\n  {tool} {json.dumps(arguments)}\n  -> {json.dumps(result.structured_content, ensure_ascii=False)[:400]}")
    return result.structured_content


async def main() -> None:
    message = {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}
    print("Without a token:", httpx.post(URL, json=message).status_code, httpx.post(URL, json=message).json()["error"])

    async with Client(URL, auth=token()) as client:
        print("\nTools that it finds:", ", ".join(tool.name for tool in await client.list_tools()))
        created = await show(client, "Create a ticket", "create_incident", title="MCP test ticket", description="Created by try_tools.py",
                             category="other", origin="internal", branch="remote")
        number = created["id"]
        await show(client, "Check it", "get_incident", incident_id=number)
        await show(client, "Move it along", "update_incident_status", incident_id=number, status="in_progress")
        await show(client, "How many are in progress", "list_incidents", status="in_progress", limit=1)
        await show(client, "Discard it", "update_incident_status", incident_id=number, status="discarded")
        await show(client, "Open it again: not allowed", "update_incident_status", incident_id=number, status="open")
        await show(client, "The stock", "query_inventory", product="USB-C hub")
        await show(client, "Change the stock: rejected", "query_inventory", product="USB-C hub", operation="update")
        await show(client, "Change the stock with an extra field: rejected", "query_inventory", product="USB-C hub", current_stock=500)
        await show(client, "Change the stock with an invented tool: rejected", "update_inventory", product="USB-C hub", quantity=500)
        await show(client, "The stock is the same", "query_inventory", product="USB-C hub")
        await show(client, "A ticket that doesn't exist", "get_incident", incident_id=999999)
        await show(client, "A value that isn't allowed", "list_incidents", status="closed")

    async with Client(URL, auth=token("incidents:read")) as client:
        print("\nWith permission only to read tickets, it finds:", ", ".join(tool.name for tool in await client.list_tools()))
        await show(client, "Change a ticket: no permission", "update_incident_status", incident_id=1, status="resolved")
        await show(client, "The stock: no permission", "query_inventory")


if __name__ == "__main__":
    asyncio.run(main())
