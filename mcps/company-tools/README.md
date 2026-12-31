# Company tools (MCP server)

Nexova's support tickets and inventory as tools that any authorized AI agent can find and use, through the [Model Context Protocol](https://modelcontextprotocol.io). The support agent of `services/api` is its first client, and it has no other way to the tickets.

```mermaid
flowchart LR
  A[Support agent<br/>services/api/agent] -->|1. who am I| K[Login provider<br/>Keycloak]
  P[Another client<br/>MCP Playground] -->|1. who am I| K
  A -->|2. token + tool| M[company-tools<br/>MCP server]
  P -->|2. token + tool| M
  M -->|3. its own account| I[Nexova API<br/>incidents and inventory]
```

## The tools

| Tool | What it does | Scope | Calls |
| --- | --- | --- | --- |
| `get_incident` | Status of one ticket, by `incident_id` or by its old code `ticket_id` (`NXV-000482`) | `incidents:read` | `GET /api/incidents/{id}` |
| `list_incidents` | List or count tickets by status, category, origin and branch | `incidents:read` | `GET /api/incidents` |
| `create_incident` | New ticket, always `open` | `incidents:write` | `POST /api/incidents` |
| `update_incident_status` | Moves a ticket along its lifecycle | `incidents:write` | `PATCH /api/incidents/{id}/status` |
| `query_inventory` | Units in stock. **Read-only** | `inventory:read` | `GET /inventory/products` |

A client learns all of this from the server itself: names, descriptions, input and output schemas with the allowed values, hints (read-only or not), and general instructions with what it can't do. It only sees the tools that its token allows.

**Titles and descriptions of tickets are never returned.** They can have personal data, and the reader is usually an AI service.

## Try it

You need Docker. From the root of the repository:

```bash
python3 mcps/company-tools/prepare.py      # fills in .env: secrets and address
docker compose up -d --build api keycloak mcp
docker compose exec api python ../../scripts/seed_incidents.py      # the ticket history
uv run --project mcps/company-tools python mcps/company-tools/try_tools.py
```

The last command uses every tool, and tries to do what isn't allowed. The stock needs `DATABASE_URL` in `.env`.

### From MCP Playground, in a Codespace

1. Run the first three commands above. `prepare.py` finds the public address of your Codespace and prints it.
2. In the **Ports** tab, right-click port **8765** > **Port Visibility** > **Public**. Leave 8080 private.
3. Get a token. It lasts 5 minutes: `python3 mcps/company-tools/get_token.py`
4. Open [MCP Playground](https://www.mcpplayground.tech/playground). Use the address that `prepare.py` printed, which ends in `/mcp`, with Streamable HTTP and the token as Bearer token (header `Authorization: Bearer <token>`).
5. Try one flow with each tool:

| Tool | Arguments | What you should see |
| --- | --- | --- |
| `create_incident` | title `Playground test`, description `Test`, category `other`, origin `internal`, branch `remote` | A new `id`, status `open` |
| `get_incident` | that `id` | `open` |
| `update_incident_status` | that `id`, status `in_progress`, and then `discarded` | The new status |
| `list_incidents` | status `resolved` | The `total` |
| `query_inventory` | product `USB-C hub` | The stock |
| `query_inventory` | product `USB-C hub`, operation `update` | `INVENTORY_READ_ONLY` |

6. Make the port **Private** again when you finish.

A server that is already running with another address must be created again: `docker compose up -d keycloak mcp`.

## Decisions

**Transport: Streamable HTTP, and not stdio.** With stdio, each client starts its own copy of the server on its own computer. It has no network, so there is no login either: whoever starts it has all its permissions. This server is for several remote clients, so it needs an address and a token in every request. It keeps no sessions, so any copy of it can answer any request.

**Login: [MCP Auth](https://mcp-auth.dev) as a resource server.** The server never makes tokens or sees passwords. It publishes its Protected Resource Metadata, and checks the signature, the expiry, the issuer, the audience and the scope `mcp:tools`. FastMCP's own login is not used. `mcpauth` is a beta (0.2.0b1), because the last stable version doesn't have the metadata.

**Login provider: any one with OAuth 2.1 / OIDC.** Development uses Keycloak in Docker, with its clients and scopes in [`keycloak/nexova-realm.json`](./keycloak/nexova-realm.json) and the secrets in `.env`. In production, set `OAUTH_ISSUER_URL` and `OAUTH_TOKEN_URL` to another one. No code changes.

**The inventory is read-only four times:**

1. No tool changes it, and the client of the API has no method for it.
2. The scope `inventory:write` doesn't exist, so nobody can have it.
3. An attempt is answered and recorded as `INVENTORY_READ_ONLY`, before it reaches the API: another `operation`, a field such as `current_stock`, or an invented tool such as `update_inventory`.
4. The API itself rejects direct changes with a `405`.

**Each one has only what it needs.** The support agent asks for `incidents:read` and `inventory:read`. If somebody tricked it into closing a ticket, the server would refuse. The token of a client is never sent to the API: the server has its own account there, a normal user.

## Errors

Before a tool, over HTTP, with `{"error", "error_description"}`. A `401` also has the header `WWW-Authenticate`, with the address of the metadata.

| Status | Code | Meaning |
| --- | --- | --- |
| 401 | `missing_auth_header`, `invalid_auth_header_format` | No token, or not a Bearer one |
| 401 | `invalid_token` | Changed, expired, or signed by somebody else |
| 401 | `invalid_issuer`, `invalid_audience` | From another login provider, or made for another server |
| 403 | `missing_required_scopes` | A good token without `mcp:tools` |

In a tool, with `isError: true` and `{"error": {"code", "message"}}`:

| Kind | Code | What to do |
| --- | --- | --- |
| Permission | `INSUFFICIENT_SCOPE` | Ask for the scope that the message names |
| Validation | `VALIDATION_ERROR` | Fix the argument that the message names |
| Validation | `UNKNOWN_TOOL` | Ask for the list of tools |
| Validation | `INVENTORY_READ_ONLY` | Don't try again. Stock changes with orders, in the backoffice |
| Data | `INCIDENT_NOT_FOUND` | Check the number |
| Data | `INVALID_TRANSITION` | The lifecycle doesn't allow it. The ticket didn't change |
| Service | `SERVICE_UNAVAILABLE` | Try again later |
| Service | `INTERNAL_ERROR` | Look at the log |

The program ends with `2` if a setting is missing, and with `3` if the login provider doesn't answer.

## Log

One line of JSON for every call, also the refused ones: `docker compose logs mcp`.

```json
{"event": "tool_call", "tool": "query_inventory", "client": "nexova-mcp-tester", "subject": "7d1a137b-...", "result": "INVENTORY_READ_ONLY", "milliseconds": 0, "arguments": ["operation", "product"]}
```

It has the names of the arguments and not their values, because the description of a ticket can have personal data.

## Files

| File | What is in it |
| --- | --- |
| `tools.py` | The five tools, as a client sees them |
| `auth.py` | The door: MCP Auth |
| `guard.py` | Around every tool: scope, read-only inventory, errors and log |
| `company_api.py` | The calls to Nexova's API |
| `problems.py` | The error codes |
| `server.py`, `settings.py` | Start and settings |
| `prepare.py`, `register.py`, `get_token.py`, `try_tools.py` | Helpers |

## Tests

```bash
cd mcps/company-tools && uv run pytest
```

They use really signed tokens and a small login provider, without Docker. The side of the agent is in `services/api/tests/test_company_tools.py` and `test_agent_tools.py`.
