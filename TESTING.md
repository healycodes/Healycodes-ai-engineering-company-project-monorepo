# Testing

AUTH-088: every authentication endpoint has tests for the happy path, edge cases and failure modes. Tests check what the code decides (who gets a token, which link still works, what gets stored), not how FastAPI formats a response.

| Suite | Where | Tests | Coverage |
| --- | --- | --- | --- |
| API (pytest) | `services/api/tests/` | 452 | 99% on the authentication module, 98% on the whole API |
| Backoffice helpers (Jest) | `uis/backoffice/__tests__/` | 126 | 96% of lines in `lib/auth.ts`, `lib/incidentManager.ts`, `lib/suppliers.ts`, `lib/inventory.ts`, `lib/telemetry.ts`, `lib/telemetryReport.ts`, `lib/reporting.ts`, `lib/knowledge.ts`, `lib/rfp.ts` |
| Worker (pytest) | `tests/workers/` | 6 | A real worker with a real Redis: retries, dead letter queue, and a process that dies halfway |
| Nightly job (pytest) | `tests/scripts/` | 19 | The script as a real process: status, lock with four copies at once, failures, stops. 10 need PostgreSQL |
| Pipeline KPIs (pytest) | `tests/pipelines/test_pipeline.py` | 35 | Every KPI task of `data/pipelines/pipeline.py`, without a database |
| Knowledge base (pytest) | `tests/pipelines/test_rag.py` | 27 | Search, answers and loading, with a fake AI and Qdrant in memory |
| Support agent (pytest) | `tests/pipelines/test_agent_graph.py`, `test_agent_evals.py` | 28 | The graph with a fake model, and evals over recorded traces |

Results from 2026-12-30.

## How to run

**API.** From `services/api`:

```bash
uv sync                        # first time only
uv run pytest                  # all tests
uv run pytest --cov            # with the coverage table
uv run pytest tests/test_login.py                 # one endpoint
uv run pytest -k "TestFailureModes"               # only failure-mode tests, in every module
```

The tests never touch the real `data/` folder or your `.env`: `tests/conftest.py` gives each test its own empty database and a test secret, and turns email sending off.

**Backoffice.** From `uis/backoffice`:

```bash
npm ci                         # first time only
npm test                       # all tests
npm run test:coverage          # with the coverage table (fails under 70% of lines)
```

## How the tests are organised

Each endpoint has its own module. Each module has three groups, so a reader can see the plan at a glance:

- `TestHappyPath`: valid input, the expected decision.
- `TestEdgeCases`: boundary input that should still work or be handled on purpose (case, spaces, exact limits, repeats, reused ids).
- `TestFailureModes`: input that must be refused, and proof that nothing changed afterwards.

## Test plan: authentication API

| Endpoint | Module | Happy path | Edge cases | Failure modes |
| --- | --- | --- | --- | --- |
| Hashing and tokens (`auth/security.py`) | `test_security.py` | Hash then verify; random salt; access token keeps the user id; 30-minute lifetime; reset token round trip | Spaces in a password are verified exactly; token valid until its last second; two reset links never share an id; broken hash or over-long password returns `False` instead of crashing | Wrong password; expired token (the regression behind AUTH-088); malformed token; another secret; reset token used as a session and the other way round; missing or non-numeric user id |
| `POST /users` (register) | `test_register.py` | User with role `user` and a linked profile; contact data on the profile, not the user; only a bcrypt hash stored; can log in at once | Email stored lowercase; same email in another case is a duplicate; 8 and 72 characters accepted; **spaces at the ends of a password kept**; profile fields optional | Choosing a role; bad email; password too short, too long or empty; missing password; **password over 72 bytes refused, not a crash** |
| `POST /auth/login` | `test_login.py` | Token for that user with the right role; expiry matches the setting; token opens protected routes | Email case and spaces ignored; password case matters; admin token carries `admin`; very long password refused, not a crash | Wrong password and unknown email get the same answer; disabled account; incomplete body; empty password |
| `POST /auth/token` and the token check on every protected route (`get_current_user`) | `test_token.py` | Form login works; a valid token identifies its user; public routes need no token | Token seconds from expiry still works; role inside the token is not trusted; **old token does not open a new account that reused the same id**; email case in form login | 21 protected routes refuse no token; malformed, expired, forged token; deleted or disabled user; form login with a wrong password or no fields |
| `GET /auth/me` | `test_me.py` | Email, role and profile; never the hash | Each user sees only themselves; a missing profile is recreated; role change shows without logging in again | No token; garbage token |
| `GET/PUT/DELETE /users` | `test_users.py` | Update own email and password (old sessions end); admin changes role and deletes with the profile; list without hashes | Email taken by someone else; setting the same email again; empty update; last admin protected; an admin can step down when another exists | Touching another user's account; promoting or disabling yourself; unknown role; unknown user; short new password |
| `/profiles` | `test_profiles.py` | Read and update my profile; admin updates someone else's | Partial update keeps other fields; clear a field with `null`; spaces trimmed from the name; my own profile by id | Another user's profile; unknown user; unknown fields and too-long values |
| `POST /auth/forgot-password` | `test_forgot_password.py` | Registered email gets a link; token lasts 30 minutes | Unknown email: same answer, no email; email case; link goes back to the frontend that asked; 6th request in an hour silently not sent; disabled account gets nothing | Unknown `Origin` never in the link; token never stored in clear; malformed or missing email |
| `POST /auth/reset-password` | `test_reset_password.py` | Fresh link sets the password; older sessions end | Link works once; using one link cancels the others; a link from before a password change stops working; new password keeps its spaces | Expired, malformed, session-type or never-issued token; disabled account; new password too short, empty or over 72 bytes |
| `POST /auth/change-password` | `test_change_password.py` | Password changes and a fresh token keeps this session | Other sessions end; case-only change allowed; open reset links stop working | No session; wrong current password; same as current; empty or invalid fields |
| Reset email (`emailer.py`) | `test_email.py` | Greets by name with the link; with a key the email goes to Resend | Generic greeting without a name; a name with HTML is escaped; without a key the link is printed, not sent | Resend refusing or unreachable never changes the answer; the error never contains the API key |
| Settings and CORS (`config.py`) | `test_config.py` | 30-minute defaults and the three local frontends; CORS allows every method the frontends use | Reset lifetime kept between 15 and 60 minutes; origins trimmed | Missing or blank `JWT_SECRET_KEY` stops the app with a clear message; unknown origin not allowed |

Why these cases: the regression behind AUTH-088 was token expiry, so expiry is tested at the function level (`test_security.py`) and at the endpoint level (`test_token.py`). After that, the cases follow what an attacker or a confused user would try: other people's accounts, tokens of the wrong type, reused links, and input at exactly the limits.

## Bugs found while writing the tests

Both were found by asking what inputs could behave unexpectedly, and are fixed on this branch with tests that fail without the fix.

1. **Spaces at the ends of a password were removed at registration.** `UserCreate` strips whitespace from every text field, the password included. Login does not strip, so someone who registered with `"  secret-pass  "` could never log in with it. Fix: passwords are now a `Password` type in `users/models.py` that is kept exactly as typed. Tests: `test_register.py::TestEdgeCases::test_spaces_at_the_ends_of_a_password_are_kept`, `test_reset_password.py::TestEdgeCases::test_new_password_keeps_its_spaces`.
2. **A password over 72 bytes crashed the API with a 500.** The limit was 72 *characters*, but bcrypt reads at most 72 *bytes* and the library raises past that. Forty `ñ` are 40 characters but 80 bytes. Fix: the `Password` type also rejects more than 72 bytes with a clear message (`422`), on register, update, reset and change. The backoffice and tracker `passwordProblem()` check the same rule before sending. Tests: `test_register.py::TestFailureModes::test_password_longer_than_72_bytes_is_rejected_not_a_crash`, `test_reset_password.py`, `test_change_password.py`, `__tests__/auth.test.ts`.

## How AI was used

An AI coding agent was given each endpoint's code and asked for inputs that could produce unexpected behaviour. That is how the two bugs above came up. It also drafted test boilerplate. Every test was reviewed before it was kept. One suggested test turned out to be wrong, not the code: a token "issued 29 minutes ago" for an account created a second earlier is refused on purpose, by the reused-id guard. That test was rewritten to check a token close to expiry instead.

## Backoffice endpoints (API-042)

Two non-authentication endpoint groups have their own suites, covering valid use, limits and refusals:

| Group | Module | Coverage |
| --- | --- | --- |
| Supplier directory (`/suppliers`) | `test_suppliers.py` | 99% of `routes/suppliers.py` |
| Inventory (`/inventory`) | `test_inventory.py` | 100% of `routers/inventory.py` and `inventory/service.py`. Two of its tests need PostgreSQL and are skipped without `TEST_DATABASE_URL` (see the top of the file) |
| Telemetry (`/telemetry/events`) | `test_telemetry.py` | 100% of `routers/telemetry.py`, `telemetry/service.py` and `telemetry/contract.py`, 96% of `telemetry/events.py`. One test compares each event class with `event-schemas.json`. One needs PostgreSQL and is skipped without `TEST_DATABASE_URL` |
| Technical report (`/telemetry/report`) | `test_telemetry_report.py` | 100% of `telemetry/analysis.py` and `telemetry/report.py`: the numbers of each metric, both ends of the period, days in UTC, filters in the SQL, and the 60-second cache |
| Weekly pipeline (`data/pipelines/`) and `/reporting` | `tests/pipelines/test_pipeline.py`, `test_weekly_pipeline.py` | The four KPIs, each subflow alone, idempotency, late events, retries, a load that fails halfway, two runs at once, cache, coverage and permissions. The second module needs PostgreSQL and is skipped without `TEST_DATABASE_URL` |
| Task queue (`/tasks`) | `test_tasks.py` | Status of a task in each phase, unknown ids, and Redis down |
| Incident manager (`/api/incidents`) | `test_incident_manager.py` | 100% of `routes/incident_manager.py`, `incidents/service.py`, `incidents/models.py` and `incidents/seed.py` |
| Incident file analyzer (`/api/incidents/analyze`) | `test_incidents.py` | 95% of `routes/incidents.py` |

## Frontend helpers (FE-019)

| File | What is tested |
| --- | --- |
| `__tests__/auth.test.ts` | Token storage (including blocked storage), `safeNext` (never redirects to another site), `passwordProblem` (same rules as the API, including the 72-byte limit), `authJson` (token sent, 422 and 400 field errors, non-JSON errors, unreachable API, 401 ends the session), `onAuthChange` (other tabs), `login` and `register` |
| `__tests__/incidentManager.test.ts` | Status moves match the API's lifecycle, branch labels match the BRIEFING, filters become query parameters, a refused change reaches the caller |
| `__tests__/suppliers.test.ts` | `daysUntil` for contract renewals (today is 0 at any hour, past dates negative, no date), category labels, filters and error messages |
| `__tests__/telemetryReport.test.ts` | The period sent to the API, days without events, and the numbers prepared for the charts |
| `__tests__/reporting.test.ts` | Weeks, KPI names, totals by office, a week never calculated, and an old report |
| `__tests__/telemetry.test.ts` | Envelope and allowlist, batches of 20 or 10 seconds, retries and the report of lost events, `sendBeacon`, addresses and errors without personal data, limits, sampling, the form tracker, and when each inventory and login event is sent |
| `__tests__/inventory.test.ts` | Stock levels at and around the minimum, quantity and form checks, the over-stock warning, the token on every request, and the API's own message on a `400` |
