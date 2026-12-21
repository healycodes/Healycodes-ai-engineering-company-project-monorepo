---
description: Handling of candidate, client and employee personal data in data, backend, agent, MCP and workflow code.
scope: file-pattern
alwaysApply: false
globs:
  - "data/**"
  - "services/**"
  - "agents/**"
  - "mcps/**"
  - "workflows/**"
---

# Rule: candidate data privacy

**Scope:** file-pattern. Applies when you read or change files under `data/`, `services/`, `agents/`, `mcps/` or `workflows/`.

Nexova's core asset is personal data: CVs, candidate profiles, client contacts, support tickets and its own employees' HR records. The company is headquartered in Spain, so the team treats this data under GDPR.

## Must

- Commit only synthetic or anonymised data. Sample datasets go in `data/raw/` with a README that states their origin and that they contain no real people.
- Keep personal data out of logs. Log IDs (for example `candidate_id`), never names, emails, phone numbers or CV text.
- Send personal data to an external AI provider or third-party API only through a provider the developer has confirmed as approved. Send the minimum fields the task needs.
- Return the reasoning with every AI score, ranking or match, so a consultant can explain it to the candidate or the client.
- Keep a human in the loop: an agent may suggest discarding a candidate, but only a consultant can apply that decision.
- Read secrets (API keys, database URLs) from environment variables and document each one in the app's `.env.example`.

## Must not

- Commit `.env` files, real CVs, real exports from the ATS, HubSpot or Zendesk, or screenshots that show personal data.
- Use protected characteristics (age, gender, nationality, ethnicity, religion, disability, marital status, photos) as inputs to scoring or matching.
- Hard-code credentials, tokens or personal data in code, prompts, tests or fixtures.

## How to verify

Before committing, run `git diff --cached` and search the staged changes for emails, phone numbers and key-like strings, for example:

```bash
git diff --cached -U0 | grep -nEi '[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}|api[_-]?key|secret|password|token' || echo "nothing found"
```

Every match must be synthetic test data or an environment-variable name, never a real value.
