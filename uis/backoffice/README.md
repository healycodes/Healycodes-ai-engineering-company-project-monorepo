# Nexova Solutions — backoffice

Internal app for Nexova staff, with its own layout (sidebar + content area), separate from the public site in [`uis/website`](../website/README.md). The entry view is on `/`.

The first area is **Talent Selection**. It shows the Milestone 2 domain logic (models, filters, sorting, search, scoring and validation from PR #1, now in [`packages/shared`](../../packages/shared/README.md)) working on screen. Each card names the function that produced it.

## Routes

| Route | What it shows | Milestone 2 functions |
| --- | --- | --- |
| `/` | Dashboard: candidate KPIs, candidates by status and seniority, top skills, vacancies with their best match and fill rate, the selection pipeline by stage | `countCandidatesByStatus`, `calculateAverageSalary`, `calculateVacancyFillRate`, `filterByCriteria`, `groupCandidatesBySeniority`, `findTopSkills`, `rankCandidatesForVacancy`, `groupBy`, `findCandidateById` |
| `/candidates` | Candidate explorer: look up by ID or email, filter by status, seniority, availability and skills, sort by experience, salary or several fields; exact salary lookup on the sorted list | `findCandidateById`, `findCandidateByEmail`, `filterCandidatesBy*`, `sortCandidatesBy*`, `sortByMultipleFields`, `binarySearchCandidateBySalary` |
| `/matching` | Candidates ranked for a chosen vacancy (`?vacancy=V-2024-0892`), with a points breakdown and reasons for every score | `rankCandidatesForVacancy`, `explainCandidateScore`, `filterCandidatesBySkills`, `validateVacancy` |
| `/checks` | Candidate rules run live while you edit a record, and the validation result of every stored candidate and vacancy | `validateCandidate`, `validateVacancy` |
| `/suppliers` | Supplier directory for Patricia Solís: filter by country and category without reloading, register a supplier (client-side checks + API errors shown), edit the monthly rate inline, suspend or reactivate per row, active/suspended badges, renewals within 60 days highlighted | `GET/POST /suppliers`, `PATCH /suppliers/{id}/rate`, `PATCH /suppliers/{id}/status` in [`services/api`](../../services/api/README.md) |
| `/incidents` | Incident analysis for Customer Support: upload the helpdesk CSV (drag and drop or file picker), see totals, invalid records by rule, breakdown by category and status, satisfaction index, and download `results.csv` | `POST /api/incidents/analyze`, `GET /api/incidents/results/export` in [`services/api`](../../services/api/README.md) |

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

The `/incidents` and `/suppliers` pages call the backend. Start it in another terminal (see [`services/api`](../../services/api/README.md)):

```bash
cd services/api
uv sync
uv run uvicorn app.main:app --reload --port 8000
```

The API address defaults to `http://localhost:8000`. Change it with `NEXT_PUBLIC_API_URL` in `uis/backoffice/.env.local`.

## Checks

```bash
npm run lint
npm run typecheck
npm run build
```

Then open `/`, `/candidates`, `/matching` and `/checks` and confirm the browser console has no errors.

## Not yet

- No authentication. Add it (through the `auth` domain of `services/api`) before deploying anywhere public.
- Read-only: nothing is saved.
