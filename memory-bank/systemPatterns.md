# System Patterns

Last updated: 2026-12-30

How the system is organised: where each kind of code lives in the monorepo and the architecture patterns we have agreed on. The rule that enforces this is [`.agents/rules/monorepo-structure.md`](../.agents/rules/monorepo-structure.md).

## One company, one monorepo

Everything for Nexova lives in this repository, in the folders the template already maps. Before adding anything to a folder, read that folder's `README.md`. Never create a parallel tree such as a root `frontend/`, `backend/`, `src/`, `app/` or `api/` folder.

## Where application code goes

| Path | What goes here | Status |
| --- | --- | --- |
| `uis/website/` | Public corporate website. Home route `/`, brand and copy aligned with `BRIEFING.md` | Exists (Next.js) |
| `uis/backoffice/` | Internal company app: own layout, separate from the public site, entry view on `/`. Home for internal features (selection, training, support, HR, sales and executive screens) | Exists (Next.js). Talent Selection area: dashboard, candidates, vacancy matching, data checks |
| `uis/talent-pipeline-tracker/` | Existing candidate pipeline tool for selection consultants | Exists (Next.js) |
| `services/` | Backend APIs and workers. One centralised FastAPI app at `services/api/` | `services/api/` (auth, users and profiles, incident analysis, supplier directory, inventory) |

Other folders, by responsibility:

| Path | Responsibility |
| --- | --- |
| `agents/` | Product AI agents for Nexova (for example the Candidate Matching Agent). Start from `agents/_template/` |
| `skills/` | Product skills used by those agents. Not the same as `.agents/skills/` |
| `mcps/` | MCP servers that give agents access to company systems |
| `data/raw/`, `data/pipelines/`, `data/process/`, `data/eval/` | Source data, ETL jobs, processed outputs, evaluation sets. Flow: raw → pipelines → process → consumed by services, UIs and agents |
| `workflows/` | n8n and other automation flows |
| `packages/` | Shared libraries. `packages/shared/` publishes `@repo/shared-types`: the domain models and Milestone 2 business logic (filters, sorting, search, scoring, validation) used by `uis/website` and `uis/backoffice`. `packages/shared/python/` is the Python incident validation and metrics module shared by `scripts/analyze.py` and `services/api` |
| `shared/` | Schemas, templates and static assets that are not a package |
| `tests/pipelines/` | Tests for data and machine learning scripts. Each app and service keeps its own tests |
| `docs/` | Cross-cutting architecture docs and decisions |
| `infra/`, `scripts/`, `internal/` | Deployment config, one-off scripts, internal developer tools |

Decision guide: has screens → `uis/`. Exposes an API or runs in the background → `services/`. Moves or transforms data → `data/`. An AI model does the work → `agents/` (with `skills/` or `mcps/` as needed). Two or more folders import the same code → `packages/`.

### Two "agents" and two "skills" folders

- `.agents/` (dot) configures the **coding agent** that works on this repository: rules in `.agents/rules/`, workflow skills in `.agents/skills/`.
- `agents/` and `skills/` (no dot) are **product code**: the agents and skills built for Nexova in later milestones.

## Backend pattern (agreed in `ARCHITECTURE_PROPOSAL.md`)

- One FastAPI application for the whole company, organised by department domain: `auth`, `selection`, `training`, `support`, `sales`, `hr`, `marketing`, `executive`, plus a `system` health check.
- Layers inside each domain: router (HTTP only) → service (business rules) → repository (database).
- All routes under `/api/v1`, one `APIRouter` per domain, access rules set on the router.
- A domain never reads another domain's tables. It calls that domain's service. The executive domain only reads.
- External tools (HubSpot, Zendesk, the legacy ATS, Google Workspace) are only called from an `integrations/` module.
- CORS lists exact frontend origins, never `*`. Secrets live only in backend environment variables, with a committed `.env.example`.
- Build order: `auth`, `selection` and the health check first.

**Path mapping:** the proposal's example tree uses `backend/` and `frontend/`. In this monorepo those map to `uis/` and `services/api/`. Do not create `backend/` or `frontend/` folders.

## AI patterns

- Every score, ranking or match returns its reasoning together with the result (explainable rankings).
- AI output is advisory: a consultant confirms any decision that affects a candidate or a client.
- Retrieval (RAG) runs over the candidate database for Talent Selection and over the knowledge base for Support.
- Quality is measured with evaluation sets in `data/eval/` before a feature is called done.

## Frontend pattern (website and backoffice)

- Both apps are Next.js App Router projects with the same pinned versions as the tracker. Pages are server components; only interactive pieces (menus, dialogs, forms, filters) are client components.
- Copy and facts for the website live in one typed file, `uis/website/content/site.ts`. Components only render it.
- Domain types and business rules are written once in `packages/shared` and imported as `@repo/shared-types`, never copied into an app. Each app sets `transpilePackages` and `turbopack.root` (the repo root) in `next.config.ts` to compile it.
- The backoffice reads data through `uis/backoffice/lib/data.ts` only, so swapping the synthetic sample data for calls to the planned `services/api` touches one file.
- Telemetry goes through `track()` in `uis/backoffice/lib/telemetry.ts`. A new event needs an entry in `docs/telemetry/`, in `lib/telemetryEvents.ts`, and then the call. Components never call the endpoint themselves.
- Every score or ranking on screen shows its reasons (`explainCandidateScore`) and says the consultant decides.
