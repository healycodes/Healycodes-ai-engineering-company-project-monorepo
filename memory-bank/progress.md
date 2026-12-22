# Progress

Last updated: 2026-12-21

The current state of development, what comes next, known issues and open questions. Update this file in every change that alters the state of the project (see step 4 of the delivery workflow in [`AGENTS.md`](../AGENTS.md)).

## Current focus

Branch `feature/incident-file-analyzer`: the Incident File Analyzer for Customer Support (Roberto Díaz). A script in `scripts/analyze.py`, shared logic in `packages/incident-analyzer`, the first endpoints of `services/api`, and an `/incidents` page in the backoffice. Rules and expected numbers come from `incidents-analysis/nexova-BRIEFING.md`.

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
| Incident File Analyzer: CSV validation and metrics (100 rows → 96 valid, 4 invalid, average satisfaction 3.84), console script with CSV export, `POST /api/incidents/analyze` and `GET /api/incidents/results/export`, backoffice upload page. Customer emails never leave the analysis | `scripts/analyze.py`, `packages/incident-analyzer/`, `services/api/`, `uis/backoffice/app/incidents/` |
| Coding-agent setup: memory bank, agent rules, workflow skill | `memory-bank/`, `AGENTS.md`, `.agents/` |
| Error handling: tracker API client maps statuses to readable messages and never forwards 5xx bodies; error and 404 pages on the tracker and the website; contact form error alert and focus; `pandas_clean.py` exits 1 on bad input | `uis/talent-pipeline-tracker/`, `uis/website/app/`, `skills/data-analysis/scripts/` |

## In progress elsewhere

- Nothing open. PR #1 was closed: its domain code lives in `packages/shared/` since PR #2.

## Next steps

1. Merge the Incident File Analyzer PR, then the Supplier Directory (TinyDB) branch.
2. Grow `services/api/` with the authentication projects (`auth`), then `selection`.
3. Decide how `uis/backoffice/` relates to `uis/talent-pipeline-tracker/` (fold the tracker into the backoffice, or keep it as a standalone tool). Add authentication to the backoffice before it is deployed.
4. Build the first AI feature for Talent Selection: CV scoring and ranking with explanations, with an evaluation set in `data/eval/`.
5. Replace the placeholder testimonials on the website with approved content.

## Known issues

- The website testimonials (`uis/website/content/site.ts`) are placeholders with invented client names and companies that are not in `BRIEFING.md`.
- The website contact form validates input but does not send it anywhere.
- Milestone 2 scoring gives full skill points (40/40) to a candidate missing a required skill when they match at least half the required skills and both preferred skills, because preferred points can fill the cap. The backoffice breakdown makes this visible. Whether to change the rule is a team decision; the current tests expect it.
- The backoffice has no authentication.
- The root `package-lock.json` is empty and has no matching `package.json`.
- `ARCHITECTURE_PROPOSAL.md` uses `backend/` and `frontend/` in its example tree. These map to `uis/` and the planned `services/api/` (see `systemPatterns.md`).

## Open questions for the team

- **API paths:** `backend-api.md` asks for routes under `/api/v1/<domain>`, but the course briefs grade exact paths (`/api/incidents/analyze`, `/suppliers`). The briefs' paths are used for now; the health check is at `/api/v1/system/health`. Decide whether to move everything under `/api/v1` once the course projects are submitted.

- **Sales manager name:** `BRIEFING.md` names Megan Clarke in the company overview but Marcos Ibáñez in the Sales department section, and the objection-handling guide also names Marcos Ibáñez. Which one is correct?
- **Data protection:** confirm with the CTO that candidate data is handled under GDPR and which AI providers are approved for processing CV text.

## Change log

| Date | Branch | Change |
| --- | --- | --- |
| 2026-12-21 | `feature/incident-file-analyzer` | Added `scripts/analyze.py`, `packages/incident-analyzer`, the first `services/api` endpoints (incident analysis and export) with 9 tests, and the backoffice `/incidents` page |
| 2026-12-21 | `feature/error-handling-audit` | Merged `main` (PR #2). Dropped the old static site files and `404.html`; ported their error handling to `uis/website` (`not-found.tsx`, `error.tsx`, contact form error alert and focus) |
| 2026-12-16 | `feature/website-nextjs-backoffice` | Rebuilt `uis/website/` in Next.js + TypeScript, created `uis/backoffice/`, moved PR #1 domain code to `packages/shared/` with tests, corrected the website SLA claims, updated docs and rules |
| 2026-12-03 | `feature/agent-memory-bank` | Added `memory-bank/`, `AGENTS.md`, `.agents/rules/` and the `update-memory-bank` skill. Adopted `BRIEFING.md`. Moved the public site to `uis/website/`. Added a root `.gitignore` |
