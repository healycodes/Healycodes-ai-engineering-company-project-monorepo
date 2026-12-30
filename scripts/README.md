# `scripts` folder

This folder contains **helper scripts** for the monorepo: development automation, maintenance utilities, repetitive tasks (setup, lint, migrations, data generation, etc.), and internal tooling.

- **Main purpose**: group support tools that do not belong to a specific app, agent, or pipeline but make the team’s work easier.
- **Recommendation**: document each script (what it does, parameters, requirements, usage examples) and keep them reproducible (and safe) across environments.

## `analyze.py` — Nexova support-ticket analysis

Validates the helpdesk CSV export and prints the summary Roberto Díaz's team needs: valid and invalid records (with the reason), breakdown by category and status, and the satisfaction index for closed tickets. Rules: [`incidents-analysis/nexova-BRIEFING.md`](../incidents-analysis/nexova-BRIEFING.md).

```bash
cd scripts
python analyze.py incidents-nexova.csv
```

Needs only Python 3.10+, no installs. At the end it asks `Export results to CSV? [y / n]`; `y` saves `results.csv` with one metric per row. Use `-o other.csv` to choose another file name.

Customer emails are never printed or exported. Invalid records are listed by `ticket_id` and row only.

The logic lives in [`packages/shared/python`](../packages/shared/python) and is shared with `services/api`.

## `nightly_export.py` — nightly job

Backs up yesterday's telemetry to `data/raw/` and runs the data pipeline. How to run it, its schedule and its control table: [`services/job_runner`](../services/job_runner/README.md).

> _Spanish version: [README.es.md](./README.es.md)._
