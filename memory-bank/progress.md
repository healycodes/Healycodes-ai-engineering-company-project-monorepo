# Progress

Last updated: 2026-12-03

The current state of development, what comes next, known issues and open questions. Update this file in every change that alters the state of the project (see step 4 of the delivery workflow in [`AGENTS.md`](../AGENTS.md)).

## Current focus

Branch `feature/agent-memory-bank`: make the repository AI-ready before adding features. Memory bank, `AGENTS.md`, scoped rules in `.agents/rules/`, the `update-memory-bank` skill, and the public site moved to `uis/website/`.

## Done

| What | Where |
| --- | --- |
| Company chosen (Nexova Solutions) and AI ideas documented | `company-choice.md` |
| Official company briefing adopted | `BRIEFING.md` |
| Backend architecture proposal (one FastAPI app, layered, by domain) | `ARCHITECTURE_PROPOSAL.md` |
| Public corporate website (home and contact form) | `uis/website/` |
| Talent Pipeline Tracker for selection consultants (list, filters, detail, notes, create, edit) | `uis/talent-pipeline-tracker/` |
| Coding-agent setup: memory bank, agent rules, workflow skill | `memory-bank/`, `AGENTS.md`, `.agents/` |

## In progress elsewhere

- **PR #1 `feature/domain-models` (open, not merged into `main`):** TypeScript domain models for Candidate, Vacancy and SelectionProcess, with filtering, sorting, search, scoring and validation utilities. It puts code in a root `src/` folder and a root `package.json`, which is a parallel tree under the rules in this repo. Before merging, move that code to its mapped place (for example `packages/shared/` for the types). This needs the developer's decision.

## Next steps

1. Merge this branch after review, then rebase or update PR #1 and relocate its root `src/` code.
2. Create the planned `services/api/` with the FastAPI skeleton: `auth`, `selection` and the `system` health check first.
3. Decide how the planned `uis/backoffice/` relates to `uis/talent-pipeline-tracker/` (fold the tracker into the backoffice, or keep it as a standalone tool).
4. Build the first AI feature for Talent Selection: CV scoring and ranking with explanations, with an evaluation set in `data/eval/`.
5. Fix the website content gaps listed below as part of the website redesign.

## Known issues

- `uis/website/index.html` contains placeholder testimonials (invented client names and companies) and a "98% candidate retention rate" claim that are not in `BRIEFING.md`.
- `uis/website/index.html` claims a "4-week average placement timeframe", which contradicts the published hiring SLA (5, 6 or 8 weeks depending on the profile).
- The website loads Tailwind from the Play CDN, which is meant for prototyping only.
- The website contact form validates input but does not send it anywhere.
- The root `package-lock.json` is empty and has no matching `package.json`.
- `ARCHITECTURE_PROPOSAL.md` uses `backend/` and `frontend/` in its example tree. These map to `uis/` and the planned `services/api/` (see `systemPatterns.md`).

## Open questions for the team

- **Sales manager name:** `BRIEFING.md` names Megan Clarke in the company overview but Marcos Ibáñez in the Sales department section, and the objection-handling guide also names Marcos Ibáñez. Which one is correct?
- **Data protection:** confirm with the CTO that candidate data is handled under GDPR and which AI providers are approved for processing CV text.

## Change log

| Date | Branch | Change |
| --- | --- | --- |
| 2026-12-03 | `feature/agent-memory-bank` | Added `memory-bank/`, `AGENTS.md`, `.agents/rules/` and the `update-memory-bank` skill. Adopted `BRIEFING.md`. Moved the public site to `uis/website/`. Added a root `.gitignore` |
