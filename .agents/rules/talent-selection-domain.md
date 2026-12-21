---
description: Load when the task involves candidates, vacancies, CV scoring or ranking, candidate search or matching, shortlists, or selection-pipeline status. Business rules and vocabulary for Nexova's Talent Selection Operations.
scope: agent-requested
alwaysApply: false
globs: []
---

# Rule: Talent Selection domain

**Scope:** agent-requested. Load this rule when the task is about candidates, vacancies, CV scoring or ranking, candidate search or matching, shortlists, or the status of a selection process, wherever the code lives.

Talent Selection Operations (Javier Almeida, 40 consultants) is Nexova's core business and this project's main focus. Full context: `memory-bank/projectbrief.md` and `memory-bank/productContext.md`.

## Must

- Respect the committed average delivery times when you compute deadlines, alerts or dashboards: executive 8 weeks (shortlist of 3), managerial 6 weeks (shortlist of 3 to 4), specialised technical 5 weeks (shortlist of 3). They are averages, not guarantees.
- Model the escalation rule: an executive search with no qualified candidate presented after 4 weeks escalates to Javier Almeida, and the client receives an action plan.
- Return the reasoning with every score, ranking or match: which requirements matched, which did not, and why the candidate ranks where they do.
- Leave the final decision to a consultant. AI output may suggest, never apply, a discard or a shortlist.
- Keep each pipeline vocabulary exactly as its source defines it (Talent Tracker API values in the tracker, domain-model values from PR #1) and map between them in one place. The two vocabularies are listed in `memory-bank/productContext.md`.
- Use only synthetic candidates in fixtures, demos and evaluation sets, and store evaluation sets in `data/eval/`.
- Check for conflicts of interest: Nexova never runs searches for two direct competitors in the same selection process at the same time.

## Must not

- Score or filter candidates on protected characteristics (age, gender, nationality, ethnicity, religion, disability, marital status, photos).
- Promise clients a delivery time shorter than the published averages.
- Invent new statuses or stages without the developer's confirmation.
