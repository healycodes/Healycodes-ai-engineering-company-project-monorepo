# Progress

Last updated: 2026-12-21

The current state of development, what comes next, known issues and open questions. Update this file in every change that alters the state of the project (see step 4 of the delivery workflow in [`AGENTS.md`](../AGENTS.md)).

## Current focus

Branch `feature/error-handling-audit` (PR #4): a consistent error handling strategy across the platform. PR #2 is merged, so the old static site (`index.html`, `application.html`, `validation.js`) no longer exists. Its error handling now lives in the Next.js website: `app/not-found.tsx`, `app/error.tsx`, and a contact form that shows a readable error and focuses the first invalid field.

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
| Coding-agent setup: memory bank, agent rules, workflow skill | `memory-bank/`, `AGENTS.md`, `.agents/` |
| Error handling: tracker API client maps statuses to readable messages and never forwards 5xx bodies; error and 404 pages on the tracker and the website; contact form error alert and focus; `pandas_clean.py` exits 1 on bad input | `uis/talent-pipeline-tracker/`, `uis/website/app/`, `skills/data-analysis/scripts/` |

## In progress elsewhere

- **PR #1 `feature/domain-models` (open, not merged into `main`):** its domain code lives in `packages/shared/` since PR #2. PR #1 can be closed.

## Next steps

1. Merge PR #4 (error handling). Close PR #1, since its code is in `packages/shared/`.
2. Create the planned `services/api/` with the FastAPI skeleton: `auth`, `selection` and the `system` health check first.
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

- **Sales manager name:** `BRIEFING.md` names Megan Clarke in the company overview but Marcos Ibáñez in the Sales department section, and the objection-handling guide also names Marcos Ibáñez. Which one is correct?
- **Data protection:** confirm with the CTO that candidate data is handled under GDPR and which AI providers are approved for processing CV text.

## Change log

| Date | Branch | Change |
| --- | --- | --- |
| 2026-12-21 | `feature/error-handling-audit` | Merged `main` (PR #2). Dropped the old static site files and `404.html`; ported their error handling to `uis/website` (`not-found.tsx`, `error.tsx`, contact form error alert and focus) |
| 2026-12-16 | `feature/website-nextjs-backoffice` | Rebuilt `uis/website/` in Next.js + TypeScript, created `uis/backoffice/`, moved PR #1 domain code to `packages/shared/` with tests, corrected the website SLA claims, updated docs and rules |
| 2026-12-03 | `feature/agent-memory-bank` | Added `memory-bank/`, `AGENTS.md`, `.agents/rules/` and the `update-memory-bank` skill. Adopted `BRIEFING.md`. Moved the public site to `uis/website/`. Added a root `.gitignore` |
