---
name: update-memory-bank
description: Bring memory-bank/ in line with the changes on the current branch before committing. Use at step 4 of the delivery workflow in AGENTS.md, after any change that alters the state, structure, decisions or dependencies of the Nexova monorepo.
---

# Skill: update-memory-bank

## Objective

Update `memory-bank/` so that it describes the repository exactly as it is after the changes on the current branch, and prove it with the check script.

This skill does one thing: it syncs the memory bank. It does not write application code, change `BRIEFING.md` or commit.

## When to use

- Step 4 of the delivery workflow in `AGENTS.md`, before every commit that changes anything outside `memory-bank/`.
- After a decision is made (a new dependency, a new folder, a changed convention, a resolved open question).
- When the developer reports that the memory bank is out of date.

## Inputs

| Input | Required | Default | How to get it |
| --- | --- | --- | --- |
| Base branch | No | `main` | The branch this work will merge into |
| Current branch name | Yes | — | `git branch --show-current` |
| Changed files | Yes | — | `git diff --name-only $(git merge-base main HEAD)` plus `git status --porcelain` |
| Change summary | Yes | — | One or two sentences from the developer or the task: what changed and why |
| Decisions and open questions | No | none | Anything decided, or left for the team to decide, while doing the task |

## Steps

1. Read all five memory bank files (`projectbrief.md`, `productContext.md`, `systemPatterns.md`, `techContext.md`, `progress.md`).
2. List the changed files and sort each one into the memory bank files it affects:

   | If the change… | Update |
   | --- | --- |
   | changes what exists, what is next, a known issue or an open question | `progress.md` (always, for any change outside `memory-bank/`) |
   | adds, removes or upgrades a dependency, a tool, a command or an environment variable | `techContext.md` |
   | records a technical decision or a new constraint | `techContext.md` ("Decisions made" or "Technical constraints") |
   | creates, moves or removes an app, service, agent or folder, or changes the architecture | `systemPatterns.md` |
   | changes a business rule, user or domain term (with a source in `BRIEFING.md` or the Nexova reference documents) | `productContext.md` |
   | changes the company, the problem or the objectives | `projectbrief.md`. **Protected: ask the developer first** |

3. In `progress.md`:
   - set "Current focus" to the current branch and task;
   - move finished items to "Done" and remove next steps that are complete;
   - add or remove known issues and open questions;
   - add one row to "Change log": today's date, the branch name in backticks, and a one-line summary.
4. Edit only the sections affected. Write facts that are true now, in plain language. Cite repo paths in backticks. If a path does not exist yet, say "planned" or "not created yet" on the same line.
5. Set `Last updated: YYYY-MM-DD` to today's date in every file you edited.
6. Run the check script from the repository root and fix every failure:

   ```bash
   python3 .agents/skills/update-memory-bank/scripts/check_memory_bank.py --base main
   ```

7. Show the developer the memory bank diff (`git diff memory-bank/`) and the check output.

## Output

- Edited files in `memory-bank/` (never files outside it).
- The check script output, ending in `Memory bank check: PASSED`.
- A short note to the developer listing which memory bank files changed and why.

## Acceptance criteria

Every criterion is checked automatically by `scripts/check_memory_bank.py` (exit code `0` = all pass), except AC7, which the developer verifies in review.

| # | Criterion | How it is verified |
| --- | --- | --- |
| AC1 | `projectbrief.md`, `productContext.md`, `systemPatterns.md`, `techContext.md` and `progress.md` exist in `memory-bank/` and are not empty | Script: `AC1 required files exist` |
| AC2 | Every memory bank file starts with a `# ` heading and has a `Last updated: YYYY-MM-DD` line with a valid date that is not in the future | Script: `AC2 headings and dates` |
| AC3 | No placeholder text (`TODO`, `TBD`, `FIXME`, `XXX`, "lorem ipsum", `<placeholder>`, "[fill in") | Script: `AC3 no placeholders` |
| AC4 | Every relative Markdown link in the memory bank resolves to an existing file | Script: `AC4 links resolve` |
| AC5 | Every repo path cited in backticks exists, unless its line marks it as planned, not created yet or not merged | Script: `AC5 cited paths exist` |
| AC6 | If the branch changes any file outside `memory-bank/`, `progress.md` was changed too and mentions the current branch name in backticks | Script: `AC6 progress.md reflects this branch` |
| AC7 | What the memory bank says matches the diff and `BRIEFING.md`: nothing invented, nothing that is no longer true | Developer review of `git diff memory-bank/` |

The skill is done only when the script prints `Memory bank check: PASSED` and the developer accepts the diff.

## Out of scope

- Editing `BRIEFING.md`, `AGENTS.md` or `.agents/**`.
- Changing `projectbrief.md` without the developer's confirmation.
- Committing, pushing or opening pull requests (steps 5 to 7 of the delivery workflow do that).

## Example

Task: create `services/api/` with a health check on branch `feature/api-skeleton`.

- `systemPatterns.md`: `services/` status changes from "Not created yet (planned)" to "Exists (FastAPI)".
- `techContext.md`: add FastAPI and its Python version to "Stack in the repository today", and add the API's test command to "Check commands".
- `progress.md`: "Current focus" becomes `feature/api-skeleton`. Remove next step 2 and add a change log row with the date, the branch name and "Created services/api with the /api/v1/system/health endpoint".
- Run the script and confirm `Memory bank check: PASSED`.
