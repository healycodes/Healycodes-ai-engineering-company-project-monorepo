# Nexova Solutions — backoffice

Internal app for Nexova staff, with its own layout (sidebar + content area), separate from the public site in [`uis/website`](../website/README.md). The entry view is on `/`.

The first area is **Talent Selection**. It shows the Milestone 2 domain logic (models, filters, sorting, search, scoring and validation from PR #1, now in [`packages/shared`](../../packages/shared/README.md)) working on screen. Each card names the function that produced it.

## Login

Every view below needs a session. Without one you are sent to `/login`, and back to the page you wanted after logging in.

| Route | What it does |
| --- | --- |
| `/login` | Email and password → `POST /auth/login`. The token goes to `localStorage` (`nexova.backoffice.token`). Wrong credentials show a clear error. Has a **Forgot your password?** link |
| `/register` | `POST /users` with the optional profile fields (name, phone, address), then `POST /auth/login` with the same credentials. Field-level errors for a bad email, a short password, mismatched passwords or an email that already exists |
| `/account/profile` | Email and role from `GET /auth/me`, and name, phone and address from the linked profile, editable through `PUT /profiles/me`. Also linked from the sidebar |
| `/forgot-password` | Email form → `POST /auth/forgot-password`. Always shows the same confirmation and disables the form, whether or not the address is registered |
| `/reset-password` | Opened from the emailed link. Reads `?token=` from the URL, asks for the new password twice, calls `POST /auth/reset-password`, then goes to `/login` with a success message. An invalid, expired or used link shows a clear error and a link back to `/forgot-password` |
| `/account/change-password` | Current, new and confirmation. Checks the new password and confirmation match before calling `POST /auth/change-password`; shows success or the error (wrong current password). Stores the fresh token, so this session continues while others end. Linked from the profile page |

How it works (`lib/auth.ts`, `components/auth/`):

- `app/(app)/` holds the protected views. Its layout wraps them in `RequireAuth`, a **client** guard: no token → `/login`; with a token it calls `GET /auth/me` before showing anything. Next.js middleware runs on the server and can't read `localStorage`, so it is not used.
- `authFetch()` adds `Authorization: Bearer <token>` to every call to `services/api` (suppliers, incidents, profile).
- Any `401` from the API clears the token and redirects to `/login?reason=expired`.
- **Log out** (sidebar) removes the token and replaces the page with `/login`, so Back can't reopen a protected view. Logging out in one tab logs out the others.
- `app/(auth)/` holds `/login`, `/register`, `/forgot-password` and `/reset-password`. Someone who already has a token is sent straight in from `/login` and `/register`. `/forgot-password` and `/reset-password` always open, so an emailed link works even when signed in.

The public website in [`uis/website`](../website/README.md) has no login and no token check.

Screenshots: [`docs/screenshots/`](./docs/screenshots/).

## Routes

| Route | What it shows | Milestone 2 functions |
| --- | --- | --- |
| `/` | Dashboard: candidate KPIs, candidates by status and seniority, top skills, vacancies with their best match and fill rate, the selection pipeline by stage | `countCandidatesByStatus`, `calculateAverageSalary`, `calculateVacancyFillRate`, `filterByCriteria`, `groupCandidatesBySeniority`, `findTopSkills`, `rankCandidatesForVacancy`, `groupBy`, `findCandidateById` |
| `/candidates` | Candidate explorer: look up by ID or email, filter by status, seniority, availability and skills, sort by experience, salary or several fields; exact salary lookup on the sorted list | `findCandidateById`, `findCandidateByEmail`, `filterCandidatesBy*`, `sortCandidatesBy*`, `sortByMultipleFields`, `binarySearchCandidateBySalary` |
| `/matching` | Candidates ranked for a chosen vacancy (`?vacancy=V-2024-0892`), with a points breakdown and reasons for every score | `rankCandidatesForVacancy`, `explainCandidateScore`, `filterCandidatesBySkills`, `validateVacancy` |
| `/checks` | Candidate rules run live while you edit a record, and the validation result of every stored candidate and vacancy | `validateCandidate`, `validateVacancy` |
| `/suppliers` | Supplier directory for Patricia Solís: filter by country and category without reloading, register a supplier (client-side checks + API errors shown), edit the monthly rate inline, suspend or reactivate per row, active/suspended badges, renewals within 60 days highlighted | `GET/POST /suppliers`, `PATCH /suppliers/{id}/rate`, `PATCH /suppliers/{id}/status` in [`services/api`](../../services/api/README.md) |
| `/inventory/products` | Assets of both offices with their current stock, their minimum and a coloured level: healthy, low or out of stock. Filter by office. Each row links to a new entry or exit for that asset | `GET /inventory/products` in [`services/api`](../../services/api/README.md) |
| `/inventory/orders/inbound` | Register an asset entry (a delivery), with its unit cost. Assets are chosen by name, and the form clears with a confirmation | `POST /inventory/orders/inbound` |
| `/inventory/orders/outbound` | Register an asset exit (an allocation or a consumption). Shows the current stock of the chosen asset, warns if the quantity is higher, and shows the API's message next to the quantity if it is rejected | `GET /inventory/products/{id}`, `POST /inventory/orders/outbound` |
| `/inventory/orders` | Read-only history of entries and exits, with the email and `user_uuid` of who registered each one | `GET /inventory/orders`, `GET /users` |
| `/knowledge` | Sales assistant: a question about services, prices, times or objections, or about a ticket or the stock of a product. The answer comes from Nexova's documents, the incident manager or the inventory. The only page with dark mode for now | `POST /agent/query` in [`services/api`](../../services/api/README.md) |
| `/` (panel) | Proposal requests from clients. New ones appear live, and it connects again by itself without losing any | `GET /rfp/tickets` and `/rfp/tickets/stream` in [`services/api`](../../services/api/README.md) |
| `/reporting` | Weekly Office & Programme Performance, for the CEO and L&D: Material Cost, Kits Delivered, Shortage Frequency and Cost Variance Frequency of each office, week by week. Says when last week's report is missing | `GET /reporting/weekly-office-program-performance`, `GET /reporting/pipeline-runs/latest` in [`services/api`](../../services/api/README.md) |
| `/telemetry` | System health, for the engineering team: events per day, error rate, API latency and failed logins. Last 7 days, or the days you choose (UTC) | `GET /telemetry/report` in [`services/api`](../../services/api/README.md) |
| `/incident-manager` | Incident manager: every incident in one list, newest first, filtered by status, origin and branch. Change status inline (only the allowed moves; reverts with a message if saving fails). Summary panel by status, category, origin and branch, which fails on its own without breaking the list. Loading, error-with-retry and empty states | `GET /api/incidents`, `PATCH /api/incidents/{id}/status`, `GET /api/incidents/summary` |
| `/incident-manager/new` | Register an incident: all fields required and checked before sending, branch highlighted when the origin is a branch, errors next to each field (from the browser or the API), button disabled while saving, form cleared with a confirmation | `POST /api/incidents` |
| `/incidents` | Incident analysis for Customer Support: upload the helpdesk CSV (drag and drop or file picker), see totals, invalid records by rule, breakdown by category and status, satisfaction index, and download `results.csv` | `POST /api/incidents/analyze`, `GET /api/incidents/results/export` in [`services/api`](../../services/api/README.md) |

## Telemetry

`lib/telemetry.ts` is the only file that sends telemetry. A component calls `track("event_type", { ... })`; the service adds the ids and the time, removes any property that is not in the [plan](../../docs/telemetry/telemetry-plan.md), and sends the events in batches.

| Event | Sent from |
| --- | --- |
| `inbound_order_created`, `kit_cost_variance_detected` | `createEntry()` in `lib/inventory.ts` |
| `outbound_order_created`, `outbound_order_rejected`, `stock_threshold_triggered` | `createExit()` in `lib/inventory.ts` |
| `user_login_succeeded`, `user_login_failed`, `session_expired`, `user_registered`, `password_reset_requested`, `password_reset_failed` | `lib/auth.ts` |
| `form_validation_failed`, `form_abandoned` | `useFormTelemetry()` in the entry, exit, incident, supplier, register and profile forms |
| `supplier_rate_changed`, `supplier_status_changed` | `SupplierDirectory.tsx` |
| `incident_status_changed` | `IncidentBoard.tsx` |
| `incident_file_analyzed` | `lib/incidents.ts` |
| `candidate_search_performed` | `CandidateExplorer.tsx` |
| `page_viewed`, `web_vital_recorded` | `TelemetryListeners.tsx`, in the root layout |
| `frontend_error_captured` | `TelemetryListeners.tsx` and `app/error.tsx` |
| `api_request_failed`, `api_latency_recorded` | `measuredFetch()`, used by every call to the API |
| `telemetry_batch_dropped` | `lib/telemetry.ts` |

- **When:** every 10 seconds, or as soon as there are 20 events. When the tab is hidden or closed, the rest goes out with `navigator.sendBeacon`.
- **If it fails:** 3 more tries, after 1, 2 and 4 seconds. The screens keep working.
- **To see it:** open the browser tools, **Network** tab, filter by `telemetry`, and use the app for 10 seconds.
  [What it looks like](./docs/screenshots/telemetry-batch-devtools.png).
- **To turn it off:** leave `NEXT_PUBLIC_TELEMETRY_ENDPOINT` empty.

## Business rules it respects

- Scores and rankings are **advisory**. Every score shows its reasons, nobody is discarded automatically, and the page says the consultant decides (`memory-bank/productContext.md`).
- Only **synthetic** data: `packages/shared/sample-data.ts`. No real candidates, clients or employees.
- No protected characteristics are used in scoring.

## Tech

Next.js 16.3.7 (App Router), React 19.2.8, TypeScript 5, Tailwind CSS 4, ESLint 9, with the same pinned versions as the other apps. Data comes from `lib/data.ts`, which re-exports the shared sample data today. When `services/api` exists, replace it with API calls and leave the pages unchanged.

## Run it locally

```bash
cd uis/backoffice
npm ci
npm run dev        # http://localhost:3001
```

Login, the profile, `/incidents` and `/suppliers` call the backend. Start it in another terminal (see [`services/api`](../../services/api/README.md)):

```bash
cd services/api
uv sync
cp .env.example .env    # set JWT_SECRET_KEY
uv run uvicorn main:app --reload --port 8000 --timeout-graceful-shutdown 5
```

Then open http://localhost:3001, choose **Register**, and you're in.

The API address defaults to `http://localhost:8000`. Change it with `NEXT_PUBLIC_API_URL` in `uis/backoffice/.env.local`. The inventory uses the same address. Set `NEXT_PUBLIC_INVENTORY_API_URL` only if it runs somewhere else.

Telemetry goes to `NEXT_PUBLIC_TELEMETRY_ENDPOINT`. Copy `.env.example` to `.env.local` to set it, and restart `npm run dev`.

`/inventory` also needs `DATABASE_URL` in `services/api/.env` (see its README).

## Checks

```bash
npm run lint
npm run typecheck
npm run build
```

Unit tests for the helpers in `lib/` (Jest, see [`TESTING.md`](../../TESTING.md)):

```bash
npm test
npm run test:coverage
```

Then, with `services/api` running: open `/` without a session (you land on `/login`), register, open `/`, `/candidates`, `/matching`, `/checks`, `/suppliers`, `/inventory`, `/incident-manager`, `/incidents` and `/account/profile`, log out, and confirm the browser console has no errors.

## Not yet

- No role-based screens yet: every logged-in user sees every view.
- Read-only: nothing is saved.
