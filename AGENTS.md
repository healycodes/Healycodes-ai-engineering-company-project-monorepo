# AGENTS.md — Nexova Solutions monorepo

Instructions for any coding agent working in this repository. They apply to every change, whatever tool runs the agent. If an instruction here conflicts with a request, stop and ask the developer.

This repository is the engineering monorepo of **Nexova Solutions**, an HR consulting and talent acquisition firm (Valencia, Spain + Miami, US). The company briefing is [`BRIEFING.md`](./BRIEFING.md).

## 1. Start of every session: read the memory bank

Before you plan or change anything, read these files in this order:

1. [`memory-bank/projectbrief.md`](./memory-bank/projectbrief.md): the company, the problem, the objectives.
2. [`memory-bank/productContext.md`](./memory-bank/productContext.md): users, business rules (SLAs, pricing, escalation), domain vocabulary, data sensitivity.
3. [`memory-bank/systemPatterns.md`](./memory-bank/systemPatterns.md): where each kind of code lives and the agreed architecture.
4. [`memory-bank/techContext.md`](./memory-bank/techContext.md): stack, decisions, constraints, check commands.
5. [`memory-bank/progress.md`](./memory-bank/progress.md): current state, next steps, known issues, open questions.

Then, before working in a folder:

- Read that folder's `README.md`, and the nearest `AGENTS.md` inside it if there is one (for example `uis/talent-pipeline-tracker/AGENTS.md`). A nested `AGENTS.md` adds rules for its folder. It never cancels this file.
- Load the rules in `.agents/rules/` that apply (see section 4).

If the memory bank contradicts the code or `BRIEFING.md`, do not guess. Tell the developer what disagrees and fix the memory bank once they confirm.

## 2. Where code goes

Never create a parallel application tree (a root `frontend/`, `backend/`, `src/`, `app/`, `api/` and so on). Use the folders the template already maps:

| Path | What goes here |
| --- | --- |
| `uis/website/` | Public corporate website (home route `/`, brand and copy aligned with `BRIEFING.md`) |
| `uis/backoffice/` | Internal company app, own layout separate from the public site, entry view on `/` |
| `packages/shared/` | Domain types and business logic shared by the apps (`@repo/shared-types`) |
| `services/` | Backend APIs and workers. One FastAPI app, planned at `services/api/` (not created yet) |
| `agents/`, `skills/`, `mcps/` | Product AI code for Nexova. Not the same as `.agents/` |

The full map and the reasons behind it are in [`memory-bank/systemPatterns.md`](./memory-bank/systemPatterns.md) and [`.agents/rules/monorepo-structure.md`](./.agents/rules/monorepo-structure.md).

## 3. Delivery workflow: mandatory before every commit

Run these steps in this order before every commit. Do not skip a step, and do not commit if any step fails.

1. **Check the branch.** Run `git branch --show-current`. Work only on a `feature/<short-name>` or `fix/<short-name>` branch created from an up-to-date `main`. Never commit to `main` directly.
2. **Review the scope of the change.** Run `git status` and `git diff`. Every changed file must belong to the task you were given, sit in its mapped folder (section 2), and stay out of the protected paths (section 5) unless the developer confirmed it. Revert anything unrelated.
3. **Run the checks for every area you touched.** Use the commands in the "Check commands" table in [`memory-bank/techContext.md`](./memory-bank/techContext.md). All of them must pass. If an area has no automated check yet, verify it by hand and say how in the commit body.
4. **Update the memory bank.** Run the [`update-memory-bank`](./.agents/skills/update-memory-bank/SKILL.md) skill. At minimum, update `memory-bank/progress.md` with what changed on this branch, and `memory-bank/techContext.md` or `memory-bank/systemPatterns.md` if a decision, dependency or structure changed. The skill's check script must pass:

   ```bash
   python3 .agents/skills/update-memory-bank/scripts/check_memory_bank.py
   ```

5. **Stage and check for secrets and personal data.** Stage only the files reviewed in step 2 plus the memory bank files from step 4 (`git add <paths>`, never `git add -A` blindly). Run `git diff --cached` and confirm there are no `.env` files, API keys, tokens or passwords, and no real candidate, client or employee data (names, emails, phone numbers, CV text). Only synthetic data may be committed.
6. **Commit with a clear message.** Commit exactly what you checked in step 5. Use [Conventional Commits](https://www.conventionalcommits.org/): `<type>(<scope>): <summary>` with type `feat`, `fix`, `docs`, `refactor`, `test`, `chore` or `ci`, a summary under 72 characters, and a body that explains why.
7. **Report back.** Tell the developer what changed, which checks ran and their results, and anything left open. Do not push, open a pull request or merge unless the developer asks.

## 4. Rules in `.agents/rules/`

Each rule declares its scope in its front matter:

- `always`: applies to every task.
- `file-pattern`: applies when you read or change files that match its `globs`.
- `agent-requested`: load it when its `description` matches the task.

| Rule | Scope | Applies to |
| --- | --- | --- |
| [`monorepo-structure.md`](./.agents/rules/monorepo-structure.md) | always | Where new code, apps and docs go |
| [`candidate-data-privacy.md`](./.agents/rules/candidate-data-privacy.md) | file-pattern | `data/**`, `services/**`, `agents/**`, `mcps/**`, `workflows/**` |
| [`website.md`](./.agents/rules/website.md) | file-pattern | `uis/website/**` |
| [`talent-pipeline-tracker.md`](./.agents/rules/talent-pipeline-tracker.md) | file-pattern | `uis/talent-pipeline-tracker/**` |
| [`backend-api.md`](./.agents/rules/backend-api.md) | file-pattern | `services/**` |
| [`talent-selection-domain.md`](./.agents/rules/talent-selection-domain.md) | agent-requested | Features about candidates, vacancies, CV scoring, matching or the selection pipeline |

Workflow skills live in `.agents/skills/<skill>/SKILL.md`. Current skills: [`update-memory-bank`](./.agents/skills/update-memory-bank/SKILL.md).

## 5. Do not modify without explicit confirmation from the developer

Ask first, and wait for a clear "yes", before you create, edit, move or delete anything here:

| Path | Why it is protected |
| --- | --- |
| `BRIEFING.md` | Official company briefing, the source of truth for business facts |
| `AGENTS.md`, `.agents/**` | The team agreement on how agents work in this repo |
| `memory-bank/projectbrief.md` | Business scope. Other memory bank files are updated as part of step 4 |
| `company-choice.md`, `ARCHITECTURE_PROPOSAL.md` | Submitted milestone documents |
| `CONTEXT.md`, `CONTEXT.es.md`, root `README.md`, root `README.es.md` | Template orientation docs |
| `.gitignore`, any `.env*` file | Protects secrets from being committed |
| `package.json` and lockfiles (`package-lock.json`) | Dependency changes. Never hand-edit a lockfile, regenerate it with the package manager |
| `uis/talent-pipeline-tracker/AGENTS.md` | Generated by `next dev`. Leave it as the framework writes it |
| `agents/_template/`, `skills/_template/` | Starting templates for future product code |
| `data/raw/**` | Source data is never edited in place. Pipelines write to `data/process/` |
| `.github/**`, `infra/**` | CI/CD and deployment configuration |
| `main` branch and git history | No direct commits, force pushes, rebases of shared branches or history rewrites |

## 6. Stop and ask when

- The task needs a new top-level folder or a new application.
- A requirement contradicts `BRIEFING.md` or the business rules in `memory-bank/productContext.md`.
- You would add, remove or upgrade a dependency.
- A change touches authentication, permissions, secrets or personal data.
- A check fails and the fix is outside the scope of the task.
- You are not sure which folder something belongs in.
