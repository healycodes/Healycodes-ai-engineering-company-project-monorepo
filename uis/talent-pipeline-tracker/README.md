# Nexova Talent Pipeline Tracker

Internal tool for **Nexova Solutions' Talent Selection Operations** team (Javier Almeida's 40 selection consultants). It replaces the shared spreadsheet, scattered interview notes and email status updates used during recruitment campaigns with a single view of every candidate in the pipeline.

Built as the *Talent Pipeline Tracker* milestone of the 4Geeks Academy AI Engineering programme, on top of the Talent Tracker REST API ([docs](https://playground.4geeks.com/tracker/api/v1/docs)).

## What consultants can do

| Need | Where |
| --- | --- |
| See every candidate with position, process status and selection stage | `/` |
| Filter by status and stage (kept in the URL: `?status=&stage=`) and search by name or email — no page reloads | `/` |
| Open a candidate's full profile (contact, LinkedIn, CV, experience, application date) | `/candidates/[id]` |
| Change status or stage in one interaction, or advance to the next stage with one click (`PATCH`) | `/candidates/[id]` |
| Read, add and delete internal consultant notes | `/candidates/[id]` |
| Register a new candidate (`POST`) | `/candidates/new` |
| Correct a candidate's data (`PUT`) | `/candidates/[id]/edit` |

Every request shows a loading state, an error state (with *Try again* where it makes sense) and success feedback. Filters are preserved when moving from the list to a candidate and back.

### Nexova terminology

The API values stay as the backend defines them; the UI shows them in Nexova's selection vocabulary (`lib/pipeline.ts`):

| API `status` | Shown as | | API `stage` | Shown as |
| --- | --- | --- | --- | --- |
| `received` | Application received | | `pending` | Awaiting CV screening |
| `in_progress` | In selection process | | `review` | Consultant CV review |
| `selected` | Selected for placement | | `personal_interview` | Competency interview |
| `discarded` | Discarded | | `technical_interview` | Technical interview |
| | | | `offer_presented` | Offer presented |

## Tech

Next.js (App Router) · React · TypeScript · Tailwind CSS. No external state library — hooks and one React context.

```
app/
  (app)/layout.tsx             login guard (RequireAuth) + header + footer
  (app)/page.tsx               candidate list (filters + table)
  (app)/candidates/new/page.tsx      register form
  (app)/candidates/[id]/layout.tsx   loads the candidate once (CandidateProvider)
  (app)/candidates/[id]/page.tsx     detail view
  (app)/candidates/[id]/edit/page.tsx edit form
  (app)/account/profile/page.tsx     my profile
  (auth)/login, (auth)/register      public login and registration
components/
  candidates/                  list view: CandidateFilters, CandidateList
  candidate/                   detail view: CandidateProvider (context), CandidateDetail,
                               PipelineControls, NotesPanel, CandidateForm, EditCandidate
  auth/                        RequireAuth (guard + session), login, register and profile forms
  layout/  ui/                 header with user menu, badges, spinner / alert / error state
hooks/
  useAsyncResource.ts          loading / success / error state for any fetch
  useCandidates.ts useNotes.ts usePipelineQuery.ts useDebouncedValue.ts
lib/
  api.ts                       every API call (async/await, typed, readable errors), incl. login
  session.ts                   token in localStorage, redirects to /login, logout (no HTTP)
  pipeline.ts                  Nexova labels, badge styles, date formatting
types/
  candidate.ts                 API types (Candidate, Note, inputs, responses)
  auth.ts                      Nexova account API types (Me, Profile, login and register inputs)
```

**State without prop drilling:** list filters live in the URL and are read with `useSearchParams` by whichever component needs them (`usePipelineQuery`). On the candidate page, `CandidateProvider` (in the `[id]` layout) holds the candidate and exposes `updatePipeline` / `saveProfile`; the profile, pipeline controls, notes and edit form all read it with `useCandidate()`. After a `PATCH`, `PUT`, `POST` or note change the local state is updated from the API response, so the UI changes without reloading.

## Login

Every tracker view needs a Nexova staff session. The login comes from `services/api` (the Nexova account API), not from the Talent Tracker API.

| Route | What it does |
| --- | --- |
| `/login` | `POST /auth/login`; the token is stored in `localStorage` (`nexova.tracker.token`). Has a **Forgot your password?** link |
| `/register` | `POST /users` with optional name, phone and address, then `POST /auth/login`. Field-level errors |
| `/account/profile` | Email and role from `GET /auth/me`; name, phone and address editable through `PUT /profiles/me` |
| `/forgot-password` | Email form → `POST /auth/forgot-password`. Always shows the same confirmation and disables the form, whether or not the address is registered |
| `/reset-password` | Opened from the emailed link. Reads `?token=` from the URL, asks for the new password twice, calls `POST /auth/reset-password`, then goes to `/login` with a success message. An invalid, expired or used link shows a clear error and a link back to `/forgot-password` |
| `/account/change-password` | Current, new and confirmation. Checks the new password and confirmation match before calling `POST /auth/change-password`; shows success or the error (wrong current password). Stores the fresh token, so this session continues while others end. Linked from the profile page |

- `app/(app)/` (the pipeline, candidate pages and profile) is wrapped in `RequireAuth`, a **client** guard: no token → `/login?next=…`, then back to that page after logging in. Middleware can't read `localStorage`, so it is not used.
- Calls to the Nexova account API (in `lib/api.ts`) send `Authorization: Bearer <token>`. A `401` clears the token and redirects to `/login`.
- The token is **never** sent to the Talent Tracker API: it belongs to the Nexova account API only.
- **Log out** in the header removes the token and goes to `/login`.

Screenshot: [`docs/screenshots/profile.png`](./docs/screenshots/profile.png).

## Run it

```bash
cd uis/talent-pipeline-tracker
cp .env.example .env.local
npm install
npm run dev -- --port 3002
```

Open http://localhost:3002 (in Codespaces, open the forwarded port 3002). Port 3002 keeps it clear of the public website (3000) and the backoffice (3001), and it is in the API's default `CORS_ORIGINS`. Login needs [`services/api`](../../services/api/README.md) running on port 8000.

| Variable | Purpose |
| --- | --- |
| `NEXT_PUBLIC_API_URL` | Base URL of the Talent Tracker API, e.g. `https://playground.4geeks.com/tracker/api/v1` |
| `NEXT_PUBLIC_AUTH_API_URL` | Base URL of the Nexova account API for login and profile, default `http://localhost:8000` |

Other scripts: `npm run build`, `npm run start`, `npm run lint`.
