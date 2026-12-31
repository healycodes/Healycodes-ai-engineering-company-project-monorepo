# Running Nexova with Docker

Ticket #infra-40. One command starts the whole platform for development, with the same versions on every machine. The same images run in production on the VPS.

| Container | What runs in it | Port on your machine |
| --- | --- | --- |
| `ui` | Public website (`uis/website`) and backoffice (`uis/backoffice`), Node 22 Alpine | 3000 and 3001 |
| `api` | FastAPI (`services/api`), Python 3.13, dependencies from `services/requirements.txt` installed with `uv` | 8000 |
| `qdrant` | Vector database of the knowledge base ([`rag`](./rag/rag-design.md)). Only open to your machine | 6333 |
| `mcp` | Company tools for AI agents, an MCP server ([`company-tools`](../mcps/company-tools/README.md)). Only open to your machine | 8765 |
| `keycloak` | Login provider of the MCP server, only in development | 8080 |
| `redis` | Task queue. Only open to your machine | 6379 |
| `worker` | Celery worker, the same image as `api` ([`async-tasks`](./async-tasks/README.md)) | |
| `flower` | Monitoring of the queue, only in development | 5555 |

All of them are on the `nexova-net` network. Inside it, they reach each other by service name: the backoffice's Next.js server forwards every `/backend/...` request to `http://api:8000` (`API_INTERNAL_URL`). The browser only talks to the backoffice, so no `localhost:8000` URL is needed and there are no CORS problems.

## Files

| File | Purpose |
| --- | --- |
| `docker-compose.yml` | Development stack: source code mounted, `next dev` and `uvicorn --reload` |
| `docker-compose.prod.yml` | Production override for the VPS: no mounts, apps built once, no reload, restart on reboot |
| `.env.example` | Every setting both services read. Copy it to `.env` (git-ignored) |
| `uis/Dockerfile`, `uis/start.sh` | UI image; `start.sh` starts both apps and stops the container if one of them stops |
| `services/Dockerfile` | API image |
| `uis/.dockerignore`, `services/.dockerignore` | What never goes into an image: `node_modules`, `.next`, `__pycache__`, `*.pyc`, `.env*`, `tests/`, logs |
| `uis/Dockerfile.dockerignore`, `services/Dockerfile.dockerignore` | The same rules for Compose, which builds from the repository root so the images can include `packages/shared` |

## Development

Needs Docker Desktop, or Docker Engine with Compose v2.

```bash
cp .env.example .env
# set JWT_SECRET_KEY in .env, e.g. to the output of:
python3 -c "import secrets; print(secrets.token_urlsafe(48))"
# secrets of the MCP server and its login provider
python3 mcps/company-tools/prepare.py
docker compose up
```

The first start takes a few minutes while the images build. Then open:

- Website: http://localhost:3000
- Backoffice: http://localhost:3001 (register, then log in)
- API docs: http://localhost:8000/docs

Edit any file in `uis/website`, `uis/backoffice`, `packages/shared` or `services/api`, and the app reloads by itself. Users and incidents are saved in `services/api/data/` on your machine.

| Task | Command |
| --- | --- |
| Start in the background | `docker compose up -d` |
| See the logs | `docker compose logs -f api` (or `ui`) |
| Stop | `docker compose down` |
| Rebuild after a dependency change | `docker compose up --build` |
| Load the incident history | `docker compose exec api python ../../scripts/seed_incidents.py` |
| Run the API tests | `cd services/api && uv run pytest` (tests are kept out of the image) |

If `services/api` dependencies change, regenerate the requirements file with the package manager:

```bash
cd services && uv export --project api --frozen --no-dev --no-hashes --no-emit-project -o requirements.txt
```

## Production on the VPS

```bash
git clone https://github.com/healycodes/Healycodes-ai-engineering-company-project-monorepo.git nexova
cd nexova
cp .env.example .env   # then edit .env: secret and the VPS address (see below)
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build
```

In the VPS's `.env`:

- `JWT_SECRET_KEY`: a new long random value, not the one from your laptop.
- `FRONTEND_URL=http://<VPS-IP>:3001`
- `CORS_ORIGINS=http://<VPS-IP>:3000,http://<VPS-IP>:3001`
- `RESEND_API_KEY`: optional, for real reset emails.

The production override runs the code inside the image (no mounts), builds both Next.js apps once and serves them with `next start`, runs Uvicorn without `--reload`, keeps TinyDB data in the `api-data` volume, and restarts the containers when the VPS reboots. The first start takes a few minutes while Next.js builds.

To update after merging to `main`:

```bash
cd nexova && git pull
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build
```

## Secrets

`docker-compose.yml`, `docker-compose.prod.yml` and both Dockerfiles contain no secrets. Every value comes from `.env`, which is listed in `.gitignore`. Images never contain a `.env` file (`.dockerignore`). If a secret is ever committed, treat it as leaked and replace it.
