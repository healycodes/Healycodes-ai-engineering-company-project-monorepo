---
description: Conventions that keep the existing Talent Pipeline Tracker (Next.js) working when it is changed.
scope: file-pattern
alwaysApply: false
globs:
  - "uis/talent-pipeline-tracker/**"
---

# Rule: Talent Pipeline Tracker

**Scope:** file-pattern. Applies when you read or change files under `uis/talent-pipeline-tracker/`.

The tracker is the selection consultants' view of every candidate in a recruitment campaign. It runs on the 4Geeks Talent Tracker REST API.

## Must

- Read `uis/talent-pipeline-tracker/AGENTS.md` first. This Next.js version (16.3.7) has breaking changes, so check the docs in `node_modules/next/dist/docs/` before using a Next.js API.
- Keep every HTTP call in `lib/api.ts` and every API type in `types/candidate.ts`.
- Keep API field names and enum values exactly as the backend defines them (`full_name`, `in_progress`, `personal_interview` and so on). The Nexova labels shown to users live only in `lib/pipeline.ts`.
- Keep list filters in the URL (`?status=&stage=`) and read them through `usePipelineQuery`.
- Keep candidate state in `CandidateProvider` and read it with `useCandidate()`. Do not drill props through the detail components.
- Give every request a loading state, an error state and success feedback, as the existing components do (`components/ui/Feedback.tsx`).
- Read the API base URL from `NEXT_PUBLIC_API_URL` and keep `.env.example` up to date.
- Run `cd uis/talent-pipeline-tracker && npm ci && npm run lint && npm run build` before committing. Both must pass.

## Must not

- Add a state-management library, a UI kit or any other dependency without the developer's confirmation.
- Change the pinned `next`, `react` or `react-dom` versions as part of a feature. Upgrades are their own change.
- Edit `uis/talent-pipeline-tracker/AGENTS.md` by hand. `next dev` writes it.
- Commit `.env.local`, `node_modules/` or `.next/`.
