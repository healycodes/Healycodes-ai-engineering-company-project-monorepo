# `services/api` — Nexova backend API

FastAPI service for the Nexova backoffice. It has three features:

- **Authentication** (JWT): users and profiles in TinyDB, login, and route protection. Every supplier and incident route needs a valid token.
- **Supplier directory** (FastAPI + TinyDB + Pydantic): the official list of Nexova's external services, replacing Patricia Solís's spreadsheet. Rules: [`supplier-directory/nexova-BRIEFING.md`](../../supplier-directory/nexova-BRIEFING.md).
- **Incident file analyzer**: the support team uploads the helpdesk CSV export and gets back a summary. The same summary can be downloaded as CSV.

The validation and metrics come from the shared package [`packages/shared/python`](../../packages/shared/python), the same code `scripts/analyze.py` uses. The rules follow [`incidents-analysis/nexova-BRIEFING.md`](../../incidents-analysis/nexova-BRIEFING.md).

## Run it

```bash
cd services/api
uv sync
cp .env.example .env     # then set JWT_SECRET_KEY (see below)
uv run uvicorn main:app --reload --port 8000 --timeout-graceful-shutdown 5
```

Interactive docs: http://localhost:8000/docs

The API refuses to start without `JWT_SECRET_KEY`. Generate one with:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Environment variables are listed in [`.env.example`](./.env.example).

## Layout

```text
services/api/
  main.py            FastAPI app, CORS, routers, seeds an empty directory on startup
  config.py          Settings from environment variables / .env (JWT secret, expiry)
  models.py          Inventory tables for Supabase (SQLModel): Asset, AssetEntry, AssetExit
  schemas.py         Request and response schemas (Pydantic): suppliers and inventory
  task_queue.py      Puts tasks in the queue and asks for their status. The worker is outside the API
  database.py        Both databases: TinyDB files, and the Supabase engine with get_db (one session per request)
  errors.py          400 field errors for the incident manager, generic 500 for any crash
  seed.py            Loads the BRIEFING suppliers: `uv run seed`
  create_admin.py    Creates or promotes an admin: `uv run create-admin`
  auth/
    security.py      bcrypt hashing (libpass) and JWT signing (python-jose)
    dependencies.py  get_current_user dependency and the owner-or-admin check
  users/
    models.py        User (credentials), Profile (name, phone, address), Role enum
    service.py       Service layer: create / get by id / get by email / update / delete user, profiles
  routes/
    auth.py          /auth/login, /auth/token, /auth/me
    users.py         /users CRUD
    profiles.py      /profiles/me and /profiles/{user_id}
    suppliers.py     Supplier directory endpoints (protected)
    incidents.py     Incident analysis endpoints (protected)
    incident_manager.py  Incident manager endpoints (protected)
  routers/
    inventory.py     Inventory endpoints
    telemetry.py     POST /telemetry/events and GET /telemetry/report
    knowledge.py     POST /knowledge/query. The logic is in data/pipelines/rag.py
    rfp.py           RFP tickets and their live notifications. The logic is in rfp/
    agent.py         Questions to the support agent and its traces. The graph is in agent/
  inventory/
    service.py       Stock rules and queries
    seed.py          Loads the BRIEFING assets and orders: `uv run seed-inventory`
    seed_materials.py  Adds sample training material: `uv run seed-materials`
    upgrade.py       Adds the newer columns to tables created before them
  telemetry/
    models.py        Event envelope and batch
    contract.py      What each event may contain, and its level and value
    service.py       Checks each event and saves the valid ones in one INSERT
    events.py        The two events only the API can see
    analysis.py      The metrics of the technical report (Pandas)
    report.py        Puts them together and keeps the result for 60 seconds
  reporting/
    router.py        Business reports: KPIs, last run and manual trigger. The logic is in data/pipelines/
  incidents/
    models.py        Incident, IncidentCreate, StatusChange, Summary
    service.py       Service layer: create, list with filters, get, change status, summary
    seed.py          Loads the historical CSV, skipping invalid rows and rows already imported
  tests/             pytest suite
```

## Authentication

Stateless JWT authentication. No sessions and no cookies.

- **User** (TinyDB `users` table): `id`, `email`, `hashed_password`, `is_active`, `role`, `created_at`. Credentials only.
- **Profile** (TinyDB `profiles` table): `id`, `user_id`, `name`, `phone`, `address`. One per user, created together with the user and deleted with it.
- **Role:** `admin`, `manager` or `user` (enum, anything else is rejected with `422`). `POST /users` always creates a `user`; the request may not set a role.
- **Passwords:** hashed with bcrypt via `libpass` (`from passlib.hash import bcrypt`) before storing. Plain text never reaches the database or the logs.
- **Token:** signed with `JWT_SECRET_KEY` (HS256). The `sub` claim is the TinyDB user id, which other modules store as `user_uuid`. It expires after `ACCESS_TOKEN_EXPIRE_MINUTES` (default 30).
- Users and profiles stay in TinyDB even after a relational database is added. No user tables in PostgreSQL.

| Variable                      | Default          | Purpose                          |
| ----------------------------- | ---------------- | -------------------------------- |
| `JWT_SECRET_KEY`              | none (required)  | Signs the tokens. Keep it in `.env` |
| `JWT_ALGORITHM`               | `HS256`          | Signing algorithm                |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `30`             | Token lifetime                   |
| `RESEND_API_KEY` and others   | see below        | Password reset emails            |
| `AUTH_DB_PATH`                | `data/auth.json` | TinyDB file for users and profiles |

### Endpoints

| Method   | Path                  | Auth | Who | Notes |
| -------- | --------------------- | ---- | --- | ----- |
| `POST`   | `/auth/login`         | —    | anyone | JSON `{"email", "password"}` → `{"access_token", "token_type": "bearer", "expires_in"}` |
| `POST`   | `/auth/token`         | —    | anyone | Same as login, as an OAuth2 form (`username` = email). Used by the **Authorize** button in `/docs` |
| `GET`    | `/auth/me`            | ✓    | self | Email, role and the linked profile |
| `POST`   | `/users`              | —    | anyone | Register. Optional `name`, `phone`, `address` create the profile in the same call |
| `GET`    | `/users`              | ✓    | any user | List users (never includes the password hash) |
| `GET`    | `/users/{id}`         | ✓    | self or admin | `403` for someone else |
| `PUT`    | `/users/{id}`         | ✓    | self or admin | `email`, `password`. `role` and `is_active` are admin-only (`403` otherwise) |
| `DELETE` | `/users/{id}`         | ✓    | self or admin | Also deletes the profile. `204` |
| `GET`    | `/profiles/me`        | ✓    | self | |
| `PUT`    | `/profiles/me`        | ✓    | self | `name`, `phone`, `address` |
| `GET`    | `/profiles/{user_id}` | ✓    | owner or admin | `403` for someone else |
| `PUT`    | `/profiles/{user_id}` | ✓    | owner or admin | `403` for someone else |

The last admin can't be deleted, demoted or disabled (`409`), so the system is never left without one.

### Password reset and change

| Method | Path | Auth | Body | Result |
| ------ | ---- | ---- | ---- | ------ |
| `POST` | `/auth/forgot-password` | — | `{"email"}` | Always `200` with *"If that address is registered, you'll receive a link shortly."*, registered or not. For a registered, active account it emails a reset link |
| `POST` | `/auth/reset-password` | — | `{"token", "new_password"}` | `200` and the password changes. `400` for an invalid, expired or already-used token |
| `POST` | `/auth/change-password` | ✓ | `{"current_password", "new_password"}` | `200` with a fresh token. `400` if the current password is wrong (or the new one is the same) |

How the reset token is kept safe:

- It is a signed JWT (`type: password_reset`) that expires after `RESET_TOKEN_EXPIRE_MINUTES` (default 30, kept between 15 and 60).
- Each token also has a server-side record in the TinyDB `password_resets` table (its id stored **hashed**, with expiry and `used_at`). A reset needs that record unused, so **a link works once**. A forged token signed with the right key still fails, because it has no record.
- A reset or change stores `password_changed_at` on the user. Every reset link and every login session issued before that moment stops working. Using one link cancels the others.
- `forgot-password` answers before the email is sent (background task), so the response time doesn't reveal whether the address exists. Email errors are logged, never returned. At most 5 links per account per hour; extra requests get the same `200` and no email.
- The link points back to the frontend that asked (its `Origin`), but only if that origin is in `CORS_ORIGINS`; otherwise it uses `FRONTEND_URL`. An unknown site can't get our emails to link to it.

### Email (Resend)

Reset emails go through [Resend](https://resend.com) with a plain HTTPS call (`emailer.py`). The HTML email is built for phones and includes a plain-text version.

| Variable | Default | Purpose |
| -------- | ------- | ------- |
| `RESEND_API_KEY` | empty | Your Resend API key (resend.com → API Keys). **Required to send real emails** |
| `EMAIL_FROM` | `Nexova <onboarding@resend.dev>` | Sender. The onboarding sender works without a domain |
| `RESET_TOKEN_EXPIRE_MINUTES` | `30` | Reset link lifetime (15–60) |
| `FRONTEND_URL` | `http://localhost:3001` | Link base when the request doesn't come from a known frontend |

- With the onboarding sender and no verified domain, Resend only delivers to **the email address of your Resend account**. Register a Nexova user with that address to test.
- Without `RESEND_API_KEY` nothing is sent: the server prints the email (with the link) in its terminal, which is handy for local testing.

Screenshot of the email on a phone: [`docs/screenshots/reset-email-mobile.png`](./docs/screenshots/reset-email-mobile.png).

### Protected routes

Every route below needs `Authorization: Bearer <token>`. Without a valid token they return `401` with `WWW-Authenticate: Bearer`:

- `/auth/me`, all of `/users` except `POST /users`, all of `/profiles`
- **Supplier directory (6):** `GET /suppliers`, `POST /suppliers`, `GET /suppliers/{id}`, `PATCH /suppliers/{id}/rate`, `PATCH /suppliers/{id}/status`, `DELETE /suppliers/{id}`
- **Inventory (4):** `POST /inventory/products`, `POST /inventory/orders/inbound`, `POST /inventory/orders/outbound`, `GET /inventory/orders`
- **Incident analysis (2):** `POST /api/incidents/analyze`, `GET /api/incidents/results/export`

Public: `POST /users`, `POST /auth/login`, `POST /auth/token`, `GET /inventory/products`, `GET /inventory/products/{id}`, `GET /api/v1/system/health`, `/docs`.

The backoffice and the tracker log in through `/auth/login` and send the token on every protected call (see their READMEs).

### Status codes

| Case | Status |
| ---- | ------ |
| No token, malformed token, wrong signature, expired token, deleted or disabled account, or a session from before a password change | `401` |
| Valid token, but someone else's user or profile, or a non-admin changing `role` / `is_active` | `403` |
| Wrong email or password at login (same message for both) | `401` |
| Email already registered | `409` |

### Try it in `/docs`

1. `POST /users` with an email and password (and optionally name, phone, address).
2. Click **Authorize**, enter the email as `username` and the password, then **Authorize**.
3. Call `GET /auth/me` or `GET /suppliers`: `200`. Click **Logout** and call them again: `401`.

To test admin-only actions, create an admin: `uv run create-admin` (asks for email and password).

```bash
curl -X POST localhost:8000/users -H "Content-Type: application/json" \
  -d '{"email":"patricia@nexova.dev","password":"supplier-2026","name":"Patricia Solís"}'
TOKEN=$(curl -s -X POST localhost:8000/auth/login -H "Content-Type: application/json" \
  -d '{"email":"patricia@nexova.dev","password":"supplier-2026"}' | python3 -c 'import sys,json;print(json.load(sys.stdin)["access_token"])')
curl localhost:8000/suppliers -H "Authorization: Bearer $TOKEN"   # 200
curl localhost:8000/suppliers                                     # 401
```

Screenshots: [`docs/screenshots/`](./docs/screenshots/).

## Inventory

Equipment and supplies of both offices, from ticket NXV-0201. Names and rules: [`inventory/nexova-BRIEFING.md`](./inventory/nexova-BRIEFING.md).

### Two databases

| Database | Stores | Opened with |
| -------- | ------ | ----------- |
| TinyDB | Users, profiles, suppliers, incidents | `users_table()`, `suppliers_table()`... |
| Supabase (PostgreSQL) | `asset`, `asset_entry`, `asset_exit`, `telemetry_events` | `Depends(get_db)`, one session per request |

There is no user table in Supabase. Each order stores the `uuid` of its TinyDB user in `user_uuid`. Accounts created before the `uuid` existed get one automatically.

### Set it up

1. In Supabase, open your project and click **Connect**. Choose **Transaction pooler** and **URI**, and copy the link.
2. Paste it in `services/api/.env` as `DATABASE_URL=...`, with your real database password in place of `[YOUR-PASSWORD]`.
3. Start the API. It creates the tables and, if there are no assets, loads the BRIEFING data.

When the API starts, it also adds columns that are missing in older tables (`product_category`, `programme_id`, `minimum_stock` and `unit_cost`). Existing rows are kept.

`uv run seed-materials` adds six sample training materials, with a certification kit in each office, and their orders. `uv run seed-inventory` loads the BRIEFING data by hand. Without `DATABASE_URL` the rest of the API works and `/inventory` answers `503`.

The tables are created with `create_all()`, which is fine for development. A shared production database needs migrations (Alembic).

### Endpoints

| Method | Path | Login | Result |
| ------ | ---- | ----- | ------ |
| `GET` | `/inventory/products` | no | Every asset with `current_stock`. Filter with `?office=Miami` |
| `POST` | `/inventory/products` | yes | `201`, starts with zero stock. `409` if the SKU exists |
| `GET` | `/inventory/products/{id}` | no | One asset. `404` if it doesn't exist |
| `POST` | `/inventory/orders/inbound` | yes | `201`, adds stock |
| `POST` | `/inventory/orders/outbound` | yes | `201`, removes stock. `400` if there isn't enough |
| `GET` | `/inventory/orders` | yes | Entries and exits with their asset, newest first. Filter with `?office=Valencia` |

`GET /inventory/orders` needs a login because `assigned_to` can hold an employee's name.

### Rules

- **Stock is calculated, never stored:** entries minus exits. There is no stock column and no route to edit it. Sending `current_stock` gives `422`.
- **An exit can't leave negative stock.** The asset row is locked while its stock is checked, so two people can't take the last unit at the same time.
- **Unit cost** is optional on an entry. The answer of `POST /inventory/orders/inbound` includes `previous_unit_cost`, the average of that supplier's earlier entries of the same asset.
- **`minimum_stock`** is per asset, 5 by default. Low stock means below it.
- **`PUT`, `PATCH` and `DELETE` on `/inventory/products/{id}`** answer `405`, and the attempt is recorded in telemetry.
- **`assigned_to`** is required for an `allocation` and must be null for a `consumption`. The API and the database both check it.
- **One query for the list of assets, two for the orders**, however many there are.
- **Row level security is on** for these tables, so Supabase's public API can't read them.

## Telemetry

The events and their rules are in [`docs/telemetry/telemetry-plan.md`](../../docs/telemetry/telemetry-plan.md).

| Method | Path | Login | Result |
| ------ | ---- | ----- | ------ |
| `POST` | `/telemetry/events` | no | `200` with `{"received": 3, "stored": 2, "rejected": 1}`. `422` only if there is no `events` list or it has more than 200. `503` if Supabase can't be reached |

- **No login**, because a failed login and an error on the login page happen without one.
- **Each event is checked on its own**, first with `TelemetryEvent` (the envelope) and then with its class in `telemetry/contract.py` (the properties). An invalid one is counted and the rest are saved. The log says why, never what the event contained.
- **One `INSERT` per batch**, however many events it has.
- **`id` is the `eventId`.** The browser sends a batch again when it gets no answer, so a repeated event is saved once. It counts as stored.
- **Events are only added.** No route or code changes or deletes one.
- **The table** is created when the API starts, with its indexes on `timestamp`, `event_type` and `tags` (GIN), and with row level security on.
- **The API creates two events itself:** `direct_stock_edit_rejected` and `permission_denied`. The backoffice can't see them.
- `TELEMETRY_ENDPOINT` in `.env` is the address of the collector. The backoffice reads its own copy, `NEXT_PUBLIC_TELEMETRY_ENDPOINT`.

### Technical report

`GET /telemetry/report` needs a login. It answers how healthy the system is, not how the business is doing.

| Parameter | Meaning | Default |
| --------- | ------- | ------- |
| `start_date` | ISO 8601, included | 7 days before the end |
| `end_date` | ISO 8601, not included | Now |

A date without a time zone is read as UTC. `422` if the start is not before the end.

| Metric | Question | One row per |
| ------ | -------- | ----------- |
| `events_per_day` | Which events occur, and how often? | Day and event type |
| `error_rate_by_type` | What share of each day's events are errors, and of which type? | Day and error type, also with 0 errors |
| `api_latency_per_day` | How long does each endpoint take to answer? | Day, endpoint and method |
| `auth_failure_rate` | What share of the logins fail? | Day |

- **Each metric is one function** in `telemetry/analysis.py`. The database filters the period and the event types, and Pandas does the rest.
- **Latency is weighted.** The backoffice records every call of 1 second or more, but only 1 in 10 of the rest. Each row counts as `1 / sample_rate` calls. A plain average would make the API look slower than it is.
- **Failed logins include all reasons**, also a mistyped password and a network error.
- **The result is kept for 60 seconds** per period, in the memory of each API process. The default period is kept too.

## Business reports

The Weekly Office & Programme Performance Report. The pipeline is in [`data/pipelines/pipeline.py`](../../data/pipelines/pipeline.py), and its design in [`PIPELINE_DESIGN.md`](../../data/pipelines/PIPELINE_DESIGN.md).

| Method | Path | Who | Result |
| ------ | ---- | --- | ------ |
| `GET` | `/reporting/weekly-office-program-performance` | Logged in | KPIs by office and programme. `?week_start=2026-12-21`, by default the most recent week calculated. `404` if it was never calculated |
| `GET` | `/reporting/pipeline-runs/latest` | Logged in | Status, times, counts and warnings of the last run. `404` if there is none |
| `POST` | `/reporting/pipeline-runs` | `admin`, `manager` | `202` with a `task_id`, and a worker does the work. Follow it with `GET /tasks/{task_id}` ([task queue](../../docs/async-tasks/README.md)). `{"week_start": "2026-12-14"}` calculates only that week. `409` if one is running |

**Run it by hand**, from the repository root:

```bash
uv run --project services/api python data/pipelines/pipeline.py                      # the last 4 closed weeks
uv run --project services/api python data/pipelines/pipeline.py --week 2026-12-21    # only one week
uv run --project services/api python data/pipelines/pipeline.py --serve              # stay on, every Monday 06:00 UTC
```

- **Unit tests of each KPI**, without a database: `uv run --project services/api python -m pytest tests/pipelines/test_pipeline.py`, from the repository root.
- **The dashboard** is `/reporting` in the backoffice.
- **The first run creates** the `reporting` schema and its two tables in Supabase. No other table is written.
- **This week is never in the report.** It enters on Monday, when it is closed.
- **A warning about coverage** means that there are orders without telemetry events, such as the ones from before telemetry existed.
- **The connection** is `DATABASE_URL`. On a Prefect server without it, a `Secret` block called `nexova-supabase`.
- **Optional Prefect variables:** `pipeline_window_weeks` (4) and `pipeline_min_coverage` (0.95).
- **Not set up yet:** the alert when a run fails (block `nexova-pipeline-alerts` in the design). For now, look at `/reporting/pipeline-runs/latest`.

## Supplier directory

### Seed the database

```bash
uv run seed
```

This loads the 15 suppliers from the BRIEFING into `data/suppliers.json`. Running it again inserts nothing, because a supplier with the same name and country is skipped. The console reports how many were inserted, how many were skipped and the total. The API also seeds an empty database on startup, so a demo never starts empty. Turn that off with `SEED_ON_STARTUP=false`.

| Variable            | Default                | Purpose                 |
| ------------------- | ---------------------- | ----------------------- |
| `SUPPLIERS_DB_PATH` | `data/suppliers.json`  | TinyDB file location    |
| `SEED_ON_STARTUP`   | `true`                 | Seed when the directory is empty |

### Model

| Field                   | Rule                                                                                   |
| ----------------------- | -------------------------------------------------------------------------------------- |
| `name`                  | required                                                                               |
| `country`               | `Spain` or `USA`                                                                       |
| `categories`            | at least 1 of `job_boards`, `ats_software`, `assessment_tools`, `training_platforms`, `payroll_and_hr_software`, `video_interview`, `background_check`, `office_and_facilities`, `it_and_software_licenses` |
| `monthly_rate`          | number > 0                                                                             |
| `currency`              | `EUR` for Spain, `USD` for USA (other combinations are rejected)                       |
| `status`                | `active` or `suspended`                                                                |
| `updated_at`            | set by the system on create and on every rate change, never accepted from the client  |
| `contract_renewal_date` | optional, `YYYY-MM-DD`                                                                 |
| `contact_email`         | optional, valid email                                                                  |
| `notes`                 | optional                                                                               |

`SupplierCreate` (input) and `Supplier` (response) are separate models, so `id` and `updated_at` can only come from the system. Unknown fields are rejected.

### Endpoints

| Method   | Path                       | Success | Errors |
| -------- | -------------------------- | ------- | ------ |
| `POST`   | `/suppliers`               | `201` supplier with its TinyDB id | `422` invalid input, `409` same name already in that country |
| `GET`    | `/suppliers`               | `200` all suppliers; filter with `?country=Spain`, `?category=ats_software`, `?status=active` (combinable) | `422` unknown country/category/status |
| `GET`    | `/suppliers/{id}`          | `200`   | `404` |
| `PATCH`  | `/suppliers/{id}/rate`     | `200`, with `updated_at` refreshed. Body `{"monthly_rate": 1290}` | `422` rate ≤ 0, `404` |
| `PATCH`  | `/suppliers/{id}/status`   | `200`. Body `{"status": "suspended"}` | `422` other values, `404` |
| `DELETE` | `/suppliers/{id}`          | `204`   | `404` |

Suspending keeps the supplier in the directory, as the BRIEFING asks. `DELETE` is only for records registered by mistake.

```bash
curl "http://localhost:8000/suppliers?country=USA"
curl "http://localhost:8000/suppliers?category=ats_software"
curl -X PATCH http://localhost:8000/suppliers/1/rate -H "Content-Type: application/json" -d '{"monthly_rate": 1290}'
```

Screenshots: [`supplier-directory/screenshots/`](../../supplier-directory/screenshots/).

## Incident file analyzer

| Variable       | Default                                     | Purpose                         |
| -------------- | ------------------------------------------- | ------------------------------- |
| `CORS_ORIGINS` | `http://localhost:3000,http://localhost:3001,http://localhost:3002` | Frontends allowed to call the API (website, backoffice, tracker) |

### Endpoints

| Method | Path                             | What it does                                                |
| ------ | -------------------------------- | ----------------------------------------------------------- |
| `POST` | `/api/incidents/analyze`         | Upload a CSV (`multipart/form-data`, field `file`). Returns the summary as JSON. |
| `GET`  | `/api/incidents/results/export`  | Downloads the last analysis as `results.csv` (one metric per row). |
| `GET`  | `/api/v1/system/health`          | Health check (public).                                      |

```bash
curl -F "file=@../../scripts/incidents-nexova.csv" http://localhost:8000/api/incidents/analyze
curl -OJ http://localhost:8000/api/incidents/results/export
```

#### Error responses

| Case                                   | Status | `detail`                                    |
| -------------------------------------- | ------ | ------------------------------------------- |
| Empty file                             | 400    | `The file is empty.`                        |
| Not a `.csv` / wrong content type      | 415    | `Only .csv files are accepted.`             |
| File larger than 20 MB                 | 413    | `The file is larger than 20 MB.`            |
| Not UTF-8, missing columns, no records | 422    | Describes the problem (e.g. missing column names) |
| Export before any analysis             | 404    | `No analysis yet. Upload a file ...`        |

#### Privacy

The sample file `scripts/incidents-nexova.csv` is the synthetic test file provided with the 4Geeks BRIEFING. It contains no real customers.


`customer_email` is checked (it must contain `@`) but is never returned, logged or exported. Invalid records are reported by `ticket_id` and row number only.

## Centralized incident manager

One place for every incident, whether a client, a branch or an internal team reported it. Stored in TinyDB (`INCIDENTS_DB_PATH`, default data/incidents.json) until the Postgres milestone. The allowed values and the lifecycle rules live in `packages/shared/python/incident_analyzer/manager.py`, shared with the seed script.

### Model

| Field | Rule |
| --- | --- |
| `id` | Set by the system |
| `title` | Required, 120 characters max |
| `description` | Required |
| `category` | `technical_failure`, `process_error`, `client_complaint`, `candidate_issue`, `staff_issue`, `sla_breach`, `data_quality`, `other` |
| `status` | `open` (always at creation), `in_progress`, `resolved`, `discarded` |
| `origin` | `customer`, `branch`, `internal` |
| `branch` | `central`, `valencia_operations`, `miami_office`, `remote`. Required for every incident: the office it belongs to, or the office that reported it when `origin` is `branch` |
| `created_at`, `updated_at` | Set by the system (UTC) |

Lifecycle: `open` → `in_progress` or `discarded`; `in_progress` → `resolved` or `discarded`. `resolved` and `discarded` are final.

### Endpoints (login required)

| Method | Path | What it does |
| --- | --- | --- |
| `POST` | `/api/incidents` | Register an incident. `201` with the stored incident |
| `GET` | `/api/incidents` | List, newest first. Optional filters: `status`, `origin`, `branch`, `category` |
| `GET` | `/api/incidents/{id}` | One incident, `404` if it doesn't exist |
| `PATCH` | `/api/incidents/{id}/status` | `{"status": "in_progress"}`. `400` if the move isn't allowed |
| `GET` | `/api/incidents/summary` | Totals by status, category, origin and branch. Every value is listed, with `0` when empty |

### Errors

Bad input on these routes is `400`, naming each field:

```json
{"detail": {"message": "Please check the highlighted fields.",
            "errors": [{"field": "branch", "message": "Branch is required."}]}}
```

Any unexpected failure anywhere in the API is `500` with `Something went wrong on our side. Please try again in a moment.` The details go to the server log only.

### Load the history

```bash
uv run python ../../scripts/seed_incidents.py ../../scripts/incidents-nexova.csv
```

Each row is checked with the analyzer's rules. The 4 invalid rows are listed by line and ticket and skipped. Valid rows are mapped (`OPEN` → `open`, `CLOSED` → `resolved`, `DISCARDED` → `discarded`; `TECHNICAL`/`ACCESS` → `technical_failure`, `BILLING`/`HR_QUERY` → `process_error`, `COMPLAINT` → `client_complaint`), with origin `customer` and branch `central`. The ticket id is kept in a separate `seed_imports` table, so running the script again inserts nothing. Result: 96 incidents, open 27 / resolved 56 / discarded 13, technical failure 49 / process error 35 / client complaint 12. Customer emails are never stored.

## Tests

```bash
uv run pytest          # 414 tests
uv run pytest --cov    # with coverage (99% on the authentication module)
```

One module per endpoint, each split into `TestHappyPath`, `TestEdgeCases` and `TestFailureModes`. The test plan, coverage results and the bugs the tests found are in [`TESTING.md`](../../TESTING.md).

## Knowledge base

`POST /knowledge/query` needs a login. `{"question": "..."}` (3 to 500 characters) answers `{"answer": "..."}`, written by a model from the company's documents. `503` if the AI service or Qdrant is not available, or if the model can't write a reliable answer.

It needs `LLM_API_KEY` and Qdrant, with the documents loaded once. How to do it, and every decision: [`docs/rag/rag-design.md`](../../docs/rag/rag-design.md).

## Support agent

`POST /agent/query` asks the support agent, a LangGraph graph over the knowledge base. It answers `{"answer", "outcome", "run_id"}`, and `GET /agent/runs/{run_id}` shows each step of that run. An empty question gets a `422`. How it works: [`docs/support-agent`](../../docs/support-agent/README.md).

## Proposal requests (RFP)

`POST /rfp/tickets` registers a request, `GET /rfp/tickets` lists them, and `GET /rfp/tickets/stream` announces each new one live (SSE, event `rfp_ticket_created`). All need a login, Supabase and Redis. Everything about them: [`docs/rfp-notifications`](../../docs/rfp-notifications/README.md).

Without Docker, start the API with `--timeout-graceful-shutdown 5`. If not, an open dashboard keeps it from stopping or reloading.
