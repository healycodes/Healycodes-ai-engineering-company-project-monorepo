---
description: Where new code, apps and docs go in the Nexova monorepo. Prevents parallel app trees and duplicated folders.
scope: always
alwaysApply: true
globs: []
---

# Rule: monorepo structure

**Scope:** always active, for every task.

## Must

- Put each piece of work in the folder the template maps for it:
  - Public website → `uis/website/`
  - Internal company app → `uis/backoffice/` (own layout, separate from the public site, entry view on `/`)
  - Backend API → `services/api/` (one FastAPI app for the whole company, split by department domain)
  - Background worker that cannot live inside the API → its own subfolder in `services/`
  - Product AI agent → `agents/<agent-name>/`, starting from `agents/_template/`
  - Product skill → `skills/<skill-name>/`, starting from `skills/_template/`
  - MCP server → `mcps/<server-name>/`
  - Data → `data/raw/`, `data/pipelines/`, `data/process/`, `data/eval/`
  - Code imported by two or more apps → `packages/`
  - Cross-cutting docs and decisions → `docs/`
- Read the target folder's `README.md` before adding anything to it.
- Give every new app, service, agent or pipeline its own subfolder with a `README.md` (objective, tech, how to run, how to test), and add it to the catalog in the parent folder's README (for example the table in `uis/README.md`).
- Keep coding-agent configuration in `.agents/` (rules and workflow skills) and product code in `agents/` and `skills/`. Never mix the two.
- When you create a planned folder (`uis/backoffice/`, `services/api/`), update the status in `memory-bank/systemPatterns.md` and `memory-bank/progress.md` in the same change.

## Must not

- Create a parallel tree such as a root `frontend/`, `backend/`, `src/`, `app/`, `api/`, `web/` or `server/`.
- Create a second public website or a second general-purpose internal app next to `uis/website/` and `uis/backoffice/`.
- Put application code (HTML, JS, TS, Python modules) at the repository root.
- Follow the `backend/` and `frontend/` example paths in `ARCHITECTURE_PROPOSAL.md`. They map to `services/api/` and `uis/`.

## How to verify

Run `git status --porcelain` and check that every new path starts with one of the mapped folders above (or `memory-bank/`, `.agents/`, `docs/`). Any new top-level folder or new root code file means the change breaks this rule.
