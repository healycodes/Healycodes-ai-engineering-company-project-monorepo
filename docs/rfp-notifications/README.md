# Live notifications of new proposal requests

When a client's proposal request (RFP) is registered, it appears on the backoffice dashboard by itself. Nobody has to reload the page.

![A new request on the dashboard](./new-request.png)

## How it works

```mermaid
flowchart LR
  R["POST /rfp/tickets<br/>or a worker"] --> S["register_ticket()"]
  S -->|1. save| D[(Supabase)]
  S -->|2. announce| C[(Redis channel)]
  C --> L["One listener per API process"]
  L --> A["Dashboard 1"]
  L --> B["Dashboard 2"]
  D -.->|what was missed| L
```

| Endpoint (all need a login) | What it does |
| --- | --- |
| `POST /rfp/tickets` | Registers a request with status `analyzing` and announces it |
| `GET /rfp/tickets` | The latest tickets, newest first |
| `GET /rfp/tickets/stream` | Live events (SSE) |

One event, with exactly the fields of the BRIEFING:

```text
id: tkt_0341
event: rfp_ticket_created
data: {"ticket_id":"tkt_0341","rfp_id":"rfp_0127","client_name":"NubeSoft","client_hq":"Miami","services_requested":["soporte"],"status":"analyzing","created_at":"2026-07-24T14:32:00Z"}
```

`register_ticket()` in `services/api/rfp/service.py` is the only way to create a ticket. The agents that will read the PDFs have to use it, and their tickets will be announced too.

## Try it

You need `DATABASE_URL` and Redis. `docker compose up` starts Redis.

1. Open the dashboard, http://localhost:3001, and log in.
2. In another tab, open http://localhost:8000/docs and log in with **Authorize**.
3. In `POST /rfp/tickets`, press **Try it out**, paste this and press **Execute**:

   ```json
   {"client_name": "NubeSoft", "client_hq": "Miami", "services_requested": ["soporte"]}
   ```

4. The request is already on the dashboard.

To see the events themselves: `curl -N -H "Authorization: Bearer <token>" http://localhost:8000/rfp/tickets/stream`

## Design questions

**Should each connection be independent, or share something?** They share. Each API process has one connection to Redis and gives every ticket to all its dashboards. With 50 people there are 50 open connections to the browser, which are cheap, but still only one to Redis and none to the database. Without Redis in the middle, a ticket registered by a worker or by a second copy of the API would not reach everyone.

**What happens to the tickets registered while someone is disconnected?** The browser remembers the last ticket it got and sends it in `Last-Event-ID`. The server starts with the ones that came after, read from the database, and then goes on live. The first connection does the same with the last ticket of the list, so nothing is lost between loading the page and connecting.

**How are duplicates avoided?** Twice. The server doesn't repeat a ticket in the same connection, and the page ignores a `ticket_id` that it already has.

**Why SSE and not WebSockets?** Here only the server talks. SSE is a normal HTTP answer that doesn't end, so the login, the errors and the proxies work as always, and the event `id` makes recovery simple. That changes when the person has to answer through the same channel, many times and fast, such as interrupting an agent while it writes. For one action on a ticket, a normal `POST` is enough.

## Details

- **Reconnecting:** waits 1, 2, 4, 8, 16 and then 30 seconds, up to 25% less by chance, so not everyone comes back at once. If the network returns, it tries immediately.
- **Silence:** the server writes a comment every 15 seconds. If the page hears nothing for 40, it connects again.
- **Session:** the stream ends when the token expires. The page then has to show a valid one, or it goes to the login.
- **`fetch` and not `EventSource`:** `EventSource` can't send the `Authorization` header.
- **Order:** on PostgreSQL, tickets are saved one at a time. If not, number 341 could be saved after 342, and someone reconnecting after 342 would miss it.
- **Redis is down:** tickets are still saved. The page says "Connection lost" and gets them when it reconnects.
- **Stopping the API:** these connections never end, so `uvicorn` needs `--timeout-graceful-shutdown 5`. The Docker files have it.

## Checked by hand

In a real browser, through the backoffice, with PostgreSQL, Redis and two API processes:

| Test | Result |
| --- | --- |
| Ticket registered in the other API process | On the page in 0.1 seconds |
| 45 seconds with nothing new | Still connected |
| API stopped, 2 tickets registered, API started | Both appeared, once each, without reloading |
| Redis connection cut | Next ticket arrived |

## Limits

- For now a request is registered with its data already filled in. Uploading and reading the PDF belongs to the RFP agents.
- Every person with a login sees every request. "Mark as seen" is only for that page, and it is forgotten on reload.
