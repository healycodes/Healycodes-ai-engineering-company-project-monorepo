# `services/job_runner`

Status of the scheduled jobs, in the `job_runs` table of Supabase. Today there is one job: [`scripts/nightly_export.py`](../../scripts/nightly_export.py). Nothing here uses FastAPI.

```text
pending -> processing -> completed
                      -> failed
```

## The nightly job

Every night it saves the telemetry of the day before in `data/raw/telemetry_YYYY-MM-DD.csv`, and runs the data pipeline.

```bash
# from the repository root, after `cd services/api && uv sync`
uv run --project services/api python scripts/nightly_export.py
TARGET_DATE=2026-12-28 uv run --project services/api python scripts/nightly_export.py   # another day
```

- **It uses `DATABASE_URL`**, from the environment or from `services/api/.env`. The first run creates `job_runs` ([`schema.sql`](./schema.sql)).
- **"Yesterday" is in UTC.** `TARGET_DATE` must be a day that is over: today's file would be a backup of half a day.
- **The CSV is only a backup.** The pipeline reads the database. The files are not committed, because they have the ids of real users.

| Exit code | Meaning |
| --- | --- |
| `0` | Completed, skipped because that day was already done, or cancelled because another run was in progress |
| `1` | Failed. The reason is in `job_runs.error_message` and in the log |
| `2` | `TARGET_DATE` is wrong. Nothing was recorded |

## Schedule

`15 3 * * *`, in the crontab of the server ([`nightly_export.cron`](../../scripts/nightly_export.cron)).

```bash
scripts/install_nightly_cron.sh            # install, or update
scripts/install_nightly_cron.sh --remove
tail -f scripts/logs/nightly_export.log
```

It needs `uv` on that machine. The system's crontab was chosen because it has nothing to maintain, and it keeps working when the API is stopped or being deployed.

## Lock and repetitions

- **The lock is the `processing` status.** There is no other table or flag. A second copy that finds it ends without an error. Two partial unique indexes make the database refuse a second `processing` row, for copies that start in the same millisecond.
- **Once per day.** If there is a `completed` row for the job and the date, nothing is done again. A `failed` one can be repeated.
- **No zombies.** Any error, Ctrl+C or a normal stop ends as `failed`, and the pipeline is stopped too. After a power cut nothing can be recorded, so a later run closes any row that has been `processing` for more than 2 hours.

## `job_runs` and `reporting.pipeline_runs`

| Table | What it says |
| --- | --- |
| `job_runs` | What the nightly script did: export, start of the pipeline, lock, one completed run per day |
| `reporting.pipeline_runs` | What the pipeline did inside its own process: weeks, events, rows, warnings |

## Tests

```bash
TEST_DATABASE_URL=postgresql://postgres:local@localhost:5432/postgres \
  uv run --project services/api python -m pytest tests/scripts/test_nightly_export.py
```
