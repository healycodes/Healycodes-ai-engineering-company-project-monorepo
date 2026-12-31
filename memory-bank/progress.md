# Progress

Last updated: 2026-12-31

The current state of development, what comes next, known issues and open questions. Update this file in every change that alters the state of the project (see step 4 of the delivery workflow in [`AGENTS.md`](../AGENTS.md)).

## Current focus

Branch `feature/mcp-oauth-tools`, on top of `feature/langgraph-external-tools`: tickets and stock behind an MCP server with OAuth, and the support agent as its client.

## Done

| What | Where |
| --- | --- |
| Company chosen (Nexova Solutions) and AI ideas documented | `company-choice.md` |
| Official company briefing adopted | `BRIEFING.md` |
| Backend architecture proposal (one FastAPI app, layered, by domain) | `ARCHITECTURE_PROPOSAL.md` |
| Public corporate website (home and contact form), rebuilt in Next.js with reusable React components | `uis/website/` |
| Internal backoffice with its own layout: dashboard, candidate explorer, vacancy matching with score reasons, data checks | `uis/backoffice/` |
| Milestone 2 domain models and business logic, moved from PR #1's root `src/` and tested | `packages/shared/` |
| Talent Pipeline Tracker for selection consultants (list, filters, detail, notes, create, edit) | `uis/talent-pipeline-tracker/` |
| Incident File Analyzer: CSV validation and metrics (100 rows → 96 valid, 4 invalid, average satisfaction 3.84), console script with CSV export, `POST /api/incidents/analyze` and `GET /api/incidents/results/export`, backoffice upload page. Customer emails never leave the analysis | `scripts/analyze.py`, `packages/shared/python/`, `services/api/`, `uis/backoffice/app/(app)/incidents/` |
| Password reset and change (AUTH-03): one-time, short-lived reset links (signed JWT plus a hashed server-side record), always-`200` forgot-password, `password_changed_at` ends older sessions and links, Resend email (log fallback without a key), pages in both internal apps | `services/api/emailer.py`, `services/api/routes/auth.py`, `uis/backoffice/app/(auth)/reset-password/` |
| Frontend authentication (AUTH-02): login, register and profile pages, client route guard (`RequireAuth`), token in `localStorage`, `Authorization: Bearer` on every call to `services/api`, `401` → `/login`, logout in both internal apps; the website untouched | `uis/backoffice/app/(auth)/`, `uis/backoffice/lib/auth.ts`, `uis/talent-pipeline-tracker/lib/session.ts` |
| Authentication (AUTH-01): `/auth/login`, `/auth/token`, `/auth/me`; `/users` CRUD (register public, rest protected); `/profiles/me` and `/profiles/{user_id}`; roles `admin` / `manager` / `user`; `get_current_user`; 8 supplier and incident routes protected; `uv run create-admin` | `services/api/auth/`, `services/api/users/`, `services/api/routes/` |
| Supplier Directory: Pydantic models (status and category enums, rate > 0, EUR for Spain / USD for USA, system-set `updated_at`), TinyDB storage, idempotent seeder, CRUD with country/category filters, rate and status updates, backoffice page with filters, form, inline rate edit, suspend/activate and 60-day renewal highlight | `services/api/`, `uis/backoffice/app/(app)/suppliers/` |
| Centralized incident manager: one model for client, branch and internal incidents, lifecycle rules, `POST`/`GET /api/incidents` with filters, `GET /api/incidents/{id}`, `PATCH /api/incidents/{id}/status`, `GET /api/incidents/summary`, `400` field errors and a generic `500`; idempotent seed of the history (96 incidents); backoffice list, filters, inline status and summary, and the register form | `services/api/incidents/`, `scripts/seed_incidents.py`, `packages/shared/python/incident_analyzer/manager.py`, `uis/backoffice/app/(app)/incident-manager/` |
| Test suite (AUTH-088): 235 pytest tests, one module per auth endpoint with happy/edge/failure groups, 99% coverage on the auth module; 37 Jest tests for backoffice helpers (90% of lines). Fixed: passwords were stripped of spaces at registration, and passwords over 72 bytes crashed bcrypt with a 500 | `TESTING.md`, `services/api/tests/`, `uis/backoffice/__tests__/` |
| Containerization (#infra-40): `ui` and `api` containers on the `nexova-net` network, settings from a root `.env`, hot reload in development, production override for the VPS | `docker-compose.yml`, `docker-compose.prod.yml`, `uis/Dockerfile`, `services/Dockerfile`, `docs/containerization.md` |
| Telemetry report: `GET /telemetry/report` with four technical metrics (Pandas) and a 60-second cache, and the System health page | `services/api/telemetry/analysis.py`, `services/api/telemetry/report.py`, `uis/backoffice/app/(app)/telemetry/`, `uis/backoffice/lib/telemetryReport.ts` |
| Telemetry storage: table `telemetry_events` in Supabase (3 indexes, row level security), each event checked against its allowlist, valid ones saved with one `INSERT` per batch, answer `{received, stored, rejected}`. The frontend did not change | `services/api/telemetry/contract.py`, `services/api/telemetry/service.py`, `services/api/models.py` |
| Telemetry capture: `track()` service with batches, retries and `sendBeacon`, 24 events from the backoffice and 2 from the API, `POST /telemetry/events`. Inventory got `product_category`, `programme_id`, `minimum_stock` and `unit_cost` | `uis/backoffice/lib/telemetry.ts`, `uis/backoffice/components/telemetry/`, `services/api/telemetry/`, `services/api/routers/telemetry.py` |
| Telemetry plan: 26 events (5 mandatory from the telemetry BRIEFING), envelope, allowlists, stream or batch, privacy and exclusions, with JSON Schema draft-07 | `docs/telemetry/telemetry-plan.md`, `docs/telemetry/event-schemas.json` |
| Inventory screens: assets with coloured stock levels (low means below the asset's `minimum_stock`), entry form, exit form with live stock and over-stock warning, read-only order history | `uis/backoffice/lib/inventory.ts`, `uis/backoffice/components/inventory/`, `uis/backoffice/app/(app)/inventory/` |
| Inventory API (NXV-0201): assets, entries and exits in Supabase, calculated stock, over-stock exits rejected, orders traced to the TinyDB user, BRIEFING seed, 31 tests also run on PostgreSQL. Fixed: reading users from TinyDB without the lock gave a `500` under simultaneous requests | `services/api/routers/inventory.py`, `services/api/inventory/`, `services/api/models.py`, `services/api/schemas.py` |
| MCP server of the company tools: tickets (read, create, status) and read-only stock, OAuth with MCP Auth and Keycloak, one scope per tool, own error codes and one log line per call. The support agent uses it as a client, and has no other way to the data | `mcps/company-tools/`, `services/api/agent/company_tools.py` |
| Support agent, part 2: a model chooses between the documents, the incident manager and the inventory. Both tools only read, with a time limit and an honest answer if they fail | `services/api/agent/plan.py`, `services/api/agent/tools.py`, `services/api/tests/test_agent_tools.py` |
| Support agent, part 1: LangGraph graph over the knowledge base, with checkpoints, traces in SQLite and evals over recorded traces. The Sales assistant page uses it | `services/api/agent/`, `services/api/routers/agent.py`, `tests/pipelines/test_agent_*.py`, `docs/support-agent/` |
| Live notifications (Milestone 10, part 1): RFP tickets in Supabase, SSE stream through Redis, recovery with `Last-Event-ID`, and a panel on the dashboard | `services/api/rfp/`, `services/api/routers/rfp.py`, `uis/backoffice/lib/rfp.ts`, `docs/rfp-notifications/` |
| Knowledge base (Milestone 7): four company documents in Qdrant, search with a minimum score, answers in the voice of sales, `POST /knowledge/query` and the Sales assistant page. Recall@3 of 100% on 16 questions | `data/process/rag.py`, `data/pipelines/rag.py`, `services/api/routers/knowledge.py`, `uis/backoffice/app/(app)/knowledge/`, `docs/rag/rag-design.md` |
| Task queue (DEV-55): Redis, Celery worker and Flower in Docker, the pipeline started by the API runs in the worker, retries, dead letter queue, `GET /tasks/{task_id}` | `services/celery_app.py`, `services/tasks.py`, `services/dead_letters.py`, `services/api/task_queue.py`, `docs/async-tasks/README.md` |
| Nightly job (DEV-53): backup of the day's telemetry to CSV, start of the pipeline, status and lock in `job_runs`, crontab installer | `scripts/nightly_export.py`, `services/job_runner/`, `tests/scripts/` |
| Pipeline part 3 of 3: four subflows, 35 unit tests of the KPIs, and the Weekly performance dashboard | `data/pipelines/pipeline.py`, `tests/pipelines/test_pipeline.py`, `uis/backoffice/app/(app)/reporting/` |
| Weekly business performance pipeline (part 2 of 3): Prefect flow with retries, cache and an optional step, idempotent load, execution log, command line and three `/reporting` endpoints | `data/pipelines/pipeline.py`, `data/pipelines/runs.py`, `data/process/weekly_performance.py`, `services/api/reporting/` |
| Design of the weekly business performance pipeline (part 1 of 3, no code): stages, tables in a new `reporting` schema, idempotency, execution log, Prefect mapping and endpoints | `data/pipelines/PIPELINE_DESIGN.md`, `data/pipelines/nexova-BRIEFING.md` |
| Coding-agent setup: memory bank, agent rules, workflow skill | `memory-bank/`, `AGENTS.md`, `.agents/` |
| Error handling: tracker API client maps statuses to readable messages and never forwards 5xx bodies; error and 404 pages on the tracker and the website; contact form error alert and focus; `pandas_clean.py` exits 1 on bad input | `uis/talent-pipeline-tracker/`, `uis/website/app/`, `skills/data-analysis/scripts/` |

## In progress elsewhere

- Nothing open. PR #1 was closed: its domain code lives in `packages/shared/` since PR #2.

## Next steps

1. Install the nightly job on the server (`scripts/install_nightly_cron.sh`). It also runs the pipeline, so `pipeline.py --serve` isn't needed. Set up an alert for failed runs.
2. Incidents live in TinyDB for now: move them to Postgres with suppliers in the ORM milestone.
2. TinyDB is temporary for suppliers: migrate them to Postgres once the ORM project lands. Users and profiles stay in TinyDB.
2. Grow `services/api/` with the authentication projects (`auth`), then `selection`.
3. Decide how `uis/backoffice/` relates to `uis/talent-pipeline-tracker/` (fold the tracker into the backoffice, or keep it as a standalone tool). Add authentication to the backoffice before it is deployed.
4. Build the first AI feature for Talent Selection: CV scoring and ranking with explanations, with an evaluation set in `data/eval/`.
4. Section 11 of `data/pipelines/PIPELINE_DESIGN.md` has open points for Elena, Laura and Sergio.
5. Replace the placeholder testimonials on the website with approved content.

## Known issues

- The MCP server uses a beta of `mcpauth` (0.2.0b1). Move to 0.2 when it is stable. Production needs a real login provider: the Keycloak in Docker is only for development.
- RFP tickets are registered with their data filled in. The agents that read the PDF (Milestone 9) don't exist yet, and must use `register_ticket()`.
- The knowledge base answers and the recorded traces of the agent come from a small local model. They still have to be checked with the gateway's model and a real key.
- The website testimonials (`uis/website/content/site.ts`) are placeholders with invented client names and companies that are not in `BRIEFING.md`.
- The website contact form validates input but does not send it anywhere.
- Milestone 2 scoring gives full skill points (40/40) to a candidate missing a required skill when they match at least half the required skills and both preferred skills, because preferred points can fill the cap. The backoffice breakdown makes this visible. Whether to change the rule is a team decision; the current tests expect it.
- No role-based screens yet: every logged-in user sees every internal view.
- The backoffice and the tracker keep separate sessions (different origins, separate `localStorage`), so staff log in to each app.
- All `contract_renewal_date` values in the supplier BRIEFING are in 2025 or January 2026, so no seeded supplier is inside the 60-day renewal highlight today.
- The root `package-lock.json` is empty and has no matching `package.json`.
- `ARCHITECTURE_PROPOSAL.md` uses `backend/` and `frontend/` in its example tree. These map to `uis/` and the planned `services/api/` (see `systemPatterns.md`).

## Open questions for the team

- **API paths:** `backend-api.md` asks for routes under `/api/v1/<domain>`, but the course briefs grade exact paths (`/api/incidents/analyze`, `/suppliers`). The briefs' paths are used for now; the health check is at `/api/v1/system/health`. Decide whether to move everything under `/api/v1` once the course projects are submitted.

- **Sales manager name:** `BRIEFING.md` names Megan Clarke in the company overview but Marcos Ibáñez in the Sales department section, and the objection-handling guide also names Marcos Ibáñez. Which one is correct?
- **Data protection:** confirm with the CTO that candidate data is handled under GDPR and which AI providers are approved for processing CV text.

## Change log

| Date | Branch | Change |
| --- | --- | --- |
| 2026-12-31 | `feature/mcp-oauth-tools` | MCP server with 59 tests, Keycloak in Docker, `GET /api/incidents/imported/{ticket_id}`, agent moved to `langchain-mcp-adapters` |
| 2026-12-30 | `feature/langgraph-external-tools` | Ticket and stock tools, source selection, 36 tool tests, 29 evals |
| 2026-12-30 | `feature/langgraph-agent-base` | Agent graph, `/agent` endpoints, 16 graph tests, 9 API tests, 12 evals |
| 2026-12-30 | `feature/sse-notifications` | Tables `rfp` and `rfp_ticket`, three `/rfp` endpoints, live panel on the dashboard, 22 API tests and 13 Jest tests |
| 2026-12-30 | `feature/rag-knowledge-base` | Qdrant in Docker, indexing, search and answers, endpoint, page with dark mode, 27 tests without services, retrieval evaluation |
| 2026-12-30 | `feature/async-tasks` | Redis, Celery worker, dead letter queue and Flower. Added `celery`, `redis` and `flower` |
| 2026-12-30 | `feature/nightly-export` | Nightly export script, `job_runs` table, crontab installer and 19 tests |
| 2026-12-30 | `feature/pipeline-subflows` | Pipeline split into subflows, `tests/pipelines/`, and the `/reporting` page |
| 2026-12-30 | `feature/pipeline-build` | Weekly pipeline with Prefect, `reporting` schema and endpoints. Added `prefect`. The API image includes `data/pipelines` and `data/process`. 38 new API tests (417 total) |
| 2026-12-30 | `feature/telemetry-report` | Technical report (4 metrics, cache, endpoint) and the System health page. Added `pandas`. 26 new API tests (379 total) and 10 new Jest tests (99 total) |
| 2026-12-30 | `feature/telemetry-storage` | `telemetry_events` table, per-event validation and bulk insert in `POST /telemetry/events`, 54 new tests (353 total) |
| 2026-12-30 | `feature/telemetry-capture` | Telemetry service and 24 events in the backoffice, collector endpoint and 2 events in the API, four new inventory columns, unit cost in the entry form, 34 new Jest tests (89 total) and 33 new API tests (299 total) |
| 2026-12-30 | `feature/telemetry-plan` | `docs/telemetry/`: telemetry plan and event schemas |
| 2026-12-30 | `feature/inventory-backoffice` | Four inventory views in the backoffice, `lib/inventory.ts`, 18 new Jest tests (55 total) |
| 2026-12-30 | `feature/pipeline-design` | Design document of the weekly office and programme performance pipeline |
| 2026-12-29 | `feature/inventory-backend` | Inventory API with SQLModel on Supabase, permanent `uuid` for users, supplier schemas moved to `schemas.py`, 31 new tests (266 total) |
| 2026-12-29 | `feature/containerization` | Dockerfiles for `uis/` and `services/`, `docker-compose.yml` and a production override, root `.env.example`, backoffice `/backend` rewrite to the API by service name |
| 2026-12-29 | `feature/bullet-proof-tests` | Per-endpoint auth test modules, `TESTING.md`, pytest-cov, Jest in the backoffice; passwords kept exactly as typed and limited to 72 bytes |
| 2026-12-29 | `feature/incident-manager` | Centralized incident manager (API, seed script, backoffice pages), shared Python package moved to `packages/shared/python`, 23 new tests (124 total) |
| 2026-12-22 | `feature/password-reset` | Forgot, reset and change password (API and both internal apps), Resend email, 23 new tests (100 total) |
| 2026-12-22 | `feature/auth-frontend` | Login, register and profile pages plus a client route guard in the backoffice and the tracker; token sent to `services/api`; `401` ends the session; CORS now allows `PUT` and the tracker's port 3002 |
| 2026-12-22 | `feature/auth-api` | Added JWT auth (users, profiles, login, `get_current_user`), protected the supplier and incident routes, 40 new tests (72 total) |
| 2026-12-21 | `feature/supplier-directory` | Added the TinyDB supplier directory (`models.py`, `database.py`, `seed.py`, `routes/suppliers.py`) with 23 tests and the backoffice `/suppliers` page |
| 2026-12-21 | `feature/incident-file-analyzer` | Added `scripts/analyze.py`, `packages/shared/python`, the first `services/api` endpoints (incident analysis and export) with 9 tests, and the backoffice `/incidents` page |
| 2026-12-21 | `feature/error-handling-audit` | Merged `main` (PR #2). Dropped the old static site files and `404.html`; ported their error handling to `uis/website` (`not-found.tsx`, `error.tsx`, contact form error alert and focus) |
| 2026-12-16 | `feature/website-nextjs-backoffice` | Rebuilt `uis/website/` in Next.js + TypeScript, created `uis/backoffice/`, moved PR #1 domain code to `packages/shared/` with tests, corrected the website SLA claims, updated docs and rules |
| 2026-12-03 | `feature/agent-memory-bank` | Added `memory-bank/`, `AGENTS.md`, `.agents/rules/` and the `update-memory-bank` skill. Adopted `BRIEFING.md`. Moved the public site to `uis/website/`. Added a root `.gitignore` |
