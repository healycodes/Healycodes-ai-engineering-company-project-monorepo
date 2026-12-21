# `@repo/shared-types`

Nexova domain models and the Milestone 2 business logic, shared by `uis/backoffice` and `uis/website`. The code comes from PR #1 (`feature/domain-models`), moved from its root `src/` folder to this package so it sits in a mapped folder.

## Contents

| Path | Export | What it holds |
| --- | --- | --- |
| `types/` | `@repo/shared-types/types` | `Candidate`, `Vacancy`, `SelectionProcess` and their status, stage, seniority, English and availability types |
| `domain/collections.ts` | `@repo/shared-types/domain` | Generic and candidate filters, single and multi-field sorting, `groupBy` |
| `domain/search.ts` | ″ | Linear lookups by ID and email, binary search by expected salary (needs a list sorted by `expectedSalary`) |
| `domain/transformations.ts` | ″ | Candidate-to-vacancy scoring (0–100) and ranking, `explainCandidateScore` (the points and reason per criterion), aggregations (by seniority, by status, average salary, top skills, fill rate) |
| `domain/validations.ts` | ″ | `isValidEmail`, `validateCandidate`, `validateVacancy` |
| `sample-data.ts` | `@repo/shared-types/sample-data` | Synthetic candidates, vacancies and selection processes. The first three candidates and the first vacancy are the Milestone 2 fixtures |

## Scoring

| Criterion | Max | Rule |
| --- | --- | --- |
| Skills | 40 | All required skills: 40; at least half: 20; plus 10 per preferred skill (max 20); capped at 40 |
| Experience | 20 | Inside the range: 20; up to 2 years outside: 10 |
| Seniority | 15 | Same level: 15; one level away: 7 |
| English | 15 | At or above the required level |
| Salary | 10 | Inside the range: 10; up to 20% above: 5 |

Scores are advisory. Apps must show the reasons (`explainCandidateScore`) and leave the decision to a consultant.

## Use it from an app

The package ships TypeScript source, with no build step. In the app:

1. `package.json`: `"@repo/shared-types": "file:../../packages/shared"`
2. `next.config.ts`: `transpilePackages: ["@repo/shared-types"]` and `turbopack.root` set to the repo root
3. `tsconfig.json`: `"allowImportingTsExtensions": true` (imports inside the package end in `.ts` so Node can run the tests directly)

## Tests

```bash
cd packages/shared
npm test
```

They use the `node:test` runner with Node's built-in TypeScript support (Node 22.6 or newer), so there is nothing to install. They are the PR #1 Playwright unit tests, ported, plus tests for the score breakdown.
