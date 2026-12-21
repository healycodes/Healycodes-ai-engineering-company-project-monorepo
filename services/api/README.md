# `services/api` — Nexova backend API

FastAPI service for the Nexova backoffice. It has two features:

- **Supplier directory** (FastAPI + TinyDB + Pydantic): the official list of Nexova's external services, replacing Patricia Solís's spreadsheet. Rules: [`supplier-directory/nexova-BRIEFING.md`](../../supplier-directory/nexova-BRIEFING.md).
- **Incident file analyzer**: the support team uploads the helpdesk CSV export and gets back a summary. The same summary can be downloaded as CSV.

The validation and metrics come from the shared package [`packages/incident-analyzer`](../../packages/incident-analyzer), the same code `scripts/analyze.py` uses. The rules follow [`incidents-analysis/nexova-BRIEFING.md`](../../incidents-analysis/nexova-BRIEFING.md).

## Run it

```bash
cd services/api
uv sync
uv run uvicorn main:app --reload --port 8000
```

Interactive docs: http://localhost:8000/docs

Environment variables are listed in [`.env.example`](./.env.example).

## Layout

```text
services/api/
  main.py            FastAPI app, CORS, routers, seeds an empty directory on startup
  models.py          Pydantic models (Supplier, SupplierCreate, RateUpdate, StatusUpdate)
  database.py        TinyDB initialisation (data/suppliers.json)
  seed.py            Loads the BRIEFING suppliers: `uv run seed`
  routes/
    suppliers.py     Supplier directory endpoints
    incidents.py     Incident analysis endpoints
  tests/             pytest suite
```

## Supplier directory

### Seed the database

```bash
uv run seed
```

This loads the 15 suppliers from the BRIEFING into `data/suppliers.json`. Running it again inserts nothing, because a supplier with the same name and country is skipped. The console reports how many were inserted, how many were skipped and the total. The API also seeds an empty database on startup, so a demo never starts empty. Turn that off with `SEED_ON_STARTUP=false`.

| Variable            | Default                | Purpose                 |
| ------------------- | ---------------------- | ----------------------- |
| `SUPPLIERS_DB_PATH` | `data/suppliers.json`  | TinyDB file location    |
| `SEED_ON_STARTUP`   | `true`                 | Seed when the directory is empty |

### Model

| Field                   | Rule                                                                                   |
| ----------------------- | -------------------------------------------------------------------------------------- |
| `name`                  | required                                                                               |
| `country`               | `Spain` or `USA`                                                                       |
| `categories`            | at least 1 of `job_boards`, `ats_software`, `assessment_tools`, `training_platforms`, `payroll_and_hr_software`, `video_interview`, `background_check`, `office_and_facilities`, `it_and_software_licenses` |
| `monthly_rate`          | number > 0                                                                             |
| `currency`              | `EUR` for Spain, `USD` for USA (other combinations are rejected)                       |
| `status`                | `active` or `suspended`                                                                |
| `updated_at`            | set by the system on create and on every rate change, never accepted from the client  |
| `contract_renewal_date` | optional, `YYYY-MM-DD`                                                                 |
| `contact_email`         | optional, valid email                                                                  |
| `notes`                 | optional                                                                               |

`SupplierCreate` (input) and `Supplier` (response) are separate models, so `id` and `updated_at` can only come from the system. Unknown fields are rejected.

### Endpoints

| Method   | Path                       | Success | Errors |
| -------- | -------------------------- | ------- | ------ |
| `POST`   | `/suppliers`               | `201` supplier with its TinyDB id | `422` invalid input, `409` same name already in that country |
| `GET`    | `/suppliers`               | `200` all suppliers; filter with `?country=Spain`, `?category=ats_software`, `?status=active` (combinable) | `422` unknown country/category/status |
| `GET`    | `/suppliers/{id}`          | `200`   | `404` |
| `PATCH`  | `/suppliers/{id}/rate`     | `200`, with `updated_at` refreshed. Body `{"monthly_rate": 1290}` | `422` rate ≤ 0, `404` |
| `PATCH`  | `/suppliers/{id}/status`   | `200`. Body `{"status": "suspended"}` | `422` other values, `404` |
| `DELETE` | `/suppliers/{id}`          | `204`   | `404` |

Suspending keeps the supplier in the directory, as the BRIEFING asks. `DELETE` is only for records registered by mistake.

```bash
curl "http://localhost:8000/suppliers?country=USA"
curl "http://localhost:8000/suppliers?category=ats_software"
curl -X PATCH http://localhost:8000/suppliers/1/rate -H "Content-Type: application/json" -d '{"monthly_rate": 1290}'
```

Screenshots: [`supplier-directory/screenshots/`](../../supplier-directory/screenshots/).

## Incident file analyzer

| Variable       | Default                                     | Purpose                         |
| -------------- | ------------------------------------------- | ------------------------------- |
| `CORS_ORIGINS` | `http://localhost:3000,http://localhost:3001` | Frontends allowed to call the API |

### Endpoints

| Method | Path                             | What it does                                                |
| ------ | -------------------------------- | ----------------------------------------------------------- |
| `POST` | `/api/incidents/analyze`         | Upload a CSV (`multipart/form-data`, field `file`). Returns the summary as JSON. |
| `GET`  | `/api/incidents/results/export`  | Downloads the last analysis as `results.csv` (one metric per row). |
| `GET`  | `/api/v1/system/health`          | Health check.                                               |

```bash
curl -F "file=@../../scripts/incidents-nexova.csv" http://localhost:8000/api/incidents/analyze
curl -OJ http://localhost:8000/api/incidents/results/export
```

#### Error responses

| Case                                   | Status | `detail`                                    |
| -------------------------------------- | ------ | ------------------------------------------- |
| Empty file                             | 400    | `The file is empty.`                        |
| Not a `.csv` / wrong content type      | 415    | `Only .csv files are accepted.`             |
| File larger than 20 MB                 | 413    | `The file is larger than 20 MB.`            |
| Not UTF-8, missing columns, no records | 422    | Describes the problem (e.g. missing column names) |
| Export before any analysis             | 404    | `No analysis yet. Upload a file ...`        |

#### Privacy

The sample file `scripts/incidents-nexova.csv` is the synthetic test file provided with the 4Geeks BRIEFING. It contains no real customers.


`customer_email` is checked (it must contain `@`) but is never returned, logged or exported. Invalid records are reported by `ticket_id` and row number only.

## Tests

```bash
uv run pytest
```

32 tests. The supplier tests cover the seed data, no duplicates on re-seed, every filter, each validation rule (status, rate ≤ 0, currency vs country, empty categories, bad email or date, client-sent `updated_at`), 404s, the rate timestamp, delete, and data surviving a restart. The incident tests check that the sample file gives exactly the BRIEFING values (100 / 96 / 4, categories, statuses, average 3.84), that no email appears in any response, and every error case above.
