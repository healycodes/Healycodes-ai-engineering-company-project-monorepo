# `services/api` — Nexova backend API

FastAPI service for the Nexova backoffice. Its first feature is the **incident file analyzer**: the support team uploads the helpdesk CSV export and gets back a summary. The same summary can be downloaded as CSV.

The validation and metrics come from the shared package [`packages/incident-analyzer`](../../packages/incident-analyzer), the same code `scripts/analyze.py` uses. The rules follow [`incidents-analysis/nexova-BRIEFING.md`](../../incidents-analysis/nexova-BRIEFING.md).

## Run it

```bash
cd services/api
uv sync
uv run uvicorn main:app --reload --port 8000
```

Interactive docs: http://localhost:8000/docs

Environment variables are listed in [`.env.example`](./.env.example).

| Variable       | Default                                     | Purpose                         |
| -------------- | ------------------------------------------- | ------------------------------- |
| `CORS_ORIGINS` | `http://localhost:3000,http://localhost:3001` | Frontends allowed to call the API |

## Endpoints

| Method | Path                             | What it does                                                |
| ------ | -------------------------------- | ----------------------------------------------------------- |
| `POST` | `/api/incidents/analyze`         | Upload a CSV (`multipart/form-data`, field `file`). Returns the summary as JSON. |
| `GET`  | `/api/incidents/results/export`  | Downloads the last analysis as `results.csv` (one metric per row). |
| `GET`  | `/api/v1/system/health`          | Health check.                                               |

```bash
curl -F "file=@../../scripts/incidents-nexova.csv" http://localhost:8000/api/incidents/analyze
curl -OJ http://localhost:8000/api/incidents/results/export
```

### Error responses

| Case                                   | Status | `detail`                                    |
| -------------------------------------- | ------ | ------------------------------------------- |
| Empty file                             | 400    | `The file is empty.`                        |
| Not a `.csv` / wrong content type      | 415    | `Only .csv files are accepted.`             |
| File larger than 20 MB                 | 413    | `The file is larger than 20 MB.`            |
| Not UTF-8, missing columns, no records | 422    | Describes the problem (e.g. missing column names) |
| Export before any analysis             | 404    | `No analysis yet. Upload a file ...`        |

### Privacy

The sample file `scripts/incidents-nexova.csv` is the synthetic test file provided with the 4Geeks BRIEFING. It contains no real customers.


`customer_email` is checked (it must contain `@`) but is never returned, logged or exported. Invalid records are reported by `ticket_id` and row number only.

## Tests

```bash
uv run pytest
```

The tests check that the sample file gives exactly the BRIEFING values (100 / 96 / 4, categories, statuses, average 3.84), that no email appears in any response, and every error case above.
