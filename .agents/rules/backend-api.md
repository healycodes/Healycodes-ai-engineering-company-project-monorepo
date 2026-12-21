---
description: Conventions for the centralised Nexova FastAPI backend in services/, from ARCHITECTURE_PROPOSAL.md.
scope: file-pattern
alwaysApply: false
globs:
  - "services/**"
---

# Rule: backend API

**Scope:** file-pattern. Applies when you read or change files under `services/`.

The agreed design is in `ARCHITECTURE_PROPOSAL.md` and summarised in `memory-bank/systemPatterns.md`. Its example paths `backend/` and `frontend/` map to `services/api/` and `uis/`.

## Must

- Build one FastAPI application at `services/api/` for the whole company. Add new endpoints to it instead of creating new services. A separate worker in `services/<worker-name>/` is allowed only when it truly cannot run inside the API, and the developer confirms it.
- Organise code by department domain (`auth`, `selection`, `training`, `support`, `sales`, `hr`, `marketing`, `executive`, `system`), each with router, schemas, models, service and repository.
- Keep routers thin: receive the request, call a service, return the response. Business rules live in services. Database access lives in repositories.
- Mount one `APIRouter` per domain under `/api/v1/<domain>` and set access rules on the router.
- Call another domain only through its service, never through its repository or tables. The `executive` domain only reads.
- Call HubSpot, Zendesk, the legacy ATS and Google Workspace only from the `integrations/` module.
- Load settings from environment variables in one config module and list every variable in `services/api/.env.example`.
- Configure `CORSMiddleware` once, with the exact frontend origins.
- Expose a health check at `/api/v1/system/health`.
- Write tests for every service function that holds a business rule (for example the 4-week executive-search escalation) and document how to run them in `services/api/README.md`.

## Must not

- Use `allow_origins=["*"]`.
- Return or log personal data that the endpoint does not need (see `candidate-data-privacy.md`).
- Create a root `backend/`, `api/` or `server/` folder, or a second FastAPI app.
