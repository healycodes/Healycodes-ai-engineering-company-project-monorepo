# Weekly Office & Programme Performance pipeline

Design document, part 1 of 3. No code yet. The business rules come from [`nexova-BRIEFING.md`](./nexova-BRIEFING.md).

**Purpose:** produce, every Monday morning, the per-office and per-programme table behind Laura's *Weekly Office & Programme Performance Report*, with Material Cost, Kits Delivered, Shortage Frequency and Cost Variance Frequency, calculated from `inbound_order_created`, `outbound_order_created`, `stock_threshold_triggered` and `kit_cost_variance_detected`.

| | |
| --- | --- |
| Who reads it | Laura (CEO) and Elena (L&D Manager) |
| How often | Weekly, Mondays at 06:00 UTC (07:00 in Valencia in winter) |
| One row is | One office, one programme, one ISO week |
| Source | `telemetry_events`, read only |
| Destination | `reporting.weekly_office_program_performance` |

Contents: [1. Current state](#1-current-state) · [2. Source](#2-source-and-extraction) · [3. Data flow](#3-data-flow) · [4. Destination](#4-destination) · [5. Idempotency](#5-idempotency-and-updates) · [6. Execution log](#6-execution-log) · [7. Recovery](#7-recovery-and-concurrent-runs) · [8. Prefect](#8-prefect) · [9. Endpoints](#9-endpoints) · [10. Design questions](#10-design-questions) · [11. Open points](#11-open-points)

## 1. Current state

**What exists**

- The backoffice and the API capture 26 events (`docs/telemetry/telemetry-plan.md`). Five are mandatory, and four of those feed this pipeline.
- `POST /telemetry/events` checks each event and saves it in `telemetry_events`, in Supabase. The primary key is the `eventId`, so an event that is sent twice is stored once. Nothing updates or deletes a row.
- `GET /telemetry/report` answers questions for engineers: events per day, error rate, API latency and failed logins, for the last 7 days.
- The orders themselves are in `asset_entry` and `asset_exit`. They are the source of truth for stock.

**What is missing**

Nobody can answer this without calling Elena or Patricia:

> How much did each office spend on material for each programme last week, how many kits reached people, and where did material run short or get more expensive?

The technical report can't answer it. It counts events by day and type, not money or kits by office and programme. It has no weekly cut, its result lives in memory for 60 seconds, and it keeps no history to compare weeks. It stays as it is: this pipeline doesn't change `services/api/telemetry/analysis.py` or `GET /telemetry/report`.

## 2. Source and extraction

| | |
| --- | --- |
| Table | `telemetry_events` |
| Format | One row per event. `id` (uuid), `event_type` (text), `timestamp` (timestamptz, UTC), and `tags` (jsonb) with the event's properties |
| New rows | Continuously, in batches, up to about 10 seconds after each action. A closed tab or a network failure can delay or lose some |
| Changes to rows | None. Events are only added |
| Volume | Tens of these four events per week and office today. They fit in memory many times over |

The database filters, so only the four event types and the weeks being calculated are read:

```sql
select id, event_type, timestamp, tags
from telemetry_events
where event_type in ('inbound_order_created', 'outbound_order_created',
                     'stock_threshold_triggered', 'kit_cost_variance_detected')
  and timestamp >= :window_start   -- a Monday, 00:00 UTC, included
  and timestamp <  :window_end;    -- a Monday, 00:00 UTC, not included
```

One `inbound_order_created`, as it arrives in `tags`:

```json
{
  "office": "valencia", "programme_id": "basic-leadership", "product_category": "training_kit",
  "product_id": 6, "order_id": 5, "quantity": 20, "unit_cost": 12.5, "currency": "EUR",
  "eventId": "…", "requestId": "…", "sessionId": "…", "userId": "…", "schemaVersion": "1.0.0"
}
```

The cost that the BRIEFING asks to check already exists: `unit_cost` was added in the capture project. No telemetry schema changes are needed.

**Second, optional read:** the number of rows per week and office in `asset_entry` and `asset_exit`, only for assets with a `product_category`, because the others send no events. It is used to measure how many events were lost (section 6), never to calculate a KPI.

`userId` and `sessionId` are not used and are dropped after extraction. No personal data reaches the `reporting` schema.

## 3. Data flow

```mermaid
flowchart TD
  CRON["Prefect schedule<br/>Mondays 06:00 UTC"] --> OPEN
  MANUAL["POST /reporting/pipeline-runs"] --> OPEN
  OPEN["open_run<br/>one run at a time"] --> EXTRACT

  subgraph E["1. Extraction"]
    TE[("telemetry_events")] --> EXTRACT["extract_events<br/>4 event types, closed weeks"]
  end
  subgraph T["2. Transformation"]
    CLEAN["Check each event<br/>and find its week_start"] --> GROUP["transform_weekly_performance<br/>group by office, programme_id, week_start"]
  end
  subgraph L["3. Load"]
    LOAD["load_weekly_performance<br/>upsert in one transaction"] --> WOPP[("reporting.weekly_office_program_performance")]
  end

  EXTRACT --> CLEAN
  GROUP --> LOAD
  EXTRACT -.-> COVER["check_coverage<br/>optional: events against orders"]
  ORDERS[("asset_entry, asset_exit")] -.-> COVER
  LOAD --> CLOSE["close_run"]
  COVER -.-> CLOSE
  CLOSE --> RUNS[("reporting.pipeline_runs")]
  WOPP --> KPI["GET /reporting/weekly-office-program-performance"]
```

**Which weeks.** Only closed weeks, never the current one. Each run calculates the last 4 closed weeks again, not just the newest, so an event that arrives up to three weeks late still ends up in the right week. If the pipeline has been stopped for longer, the window starts at the first week that has no completed run.

**Transformation**, in this order:

1. Take `office`, `programme_id`, `quantity`, `unit_cost` and `currency` out of `tags`.
2. Set aside events without office or programme, or with a currency that isn't the office's (`valencia` is `EUR`, `miami` is `USD`). They are counted in the log, never guessed.
3. Convert `timestamp` to a UTC date, and `week_start` to the Monday of that week.
4. Group by `office`, `programme_id` and `week_start`:

| Column | KPI | Calculation |
| --- | --- | --- |
| `total_material_cost` | Material Cost per Office/Programme | Sum of `quantity × unit_cost` of `inbound_order_created`, as decimals, rounded to cents at the end |
| `kits_delivered_count` | Kits Delivered | Count of `outbound_order_created` |
| `shortage_events_count` | Shortage Frequency | Count of `stock_threshold_triggered` |
| `cost_variance_events_count` | Cost Variance Frequency | Count of `kit_cost_variance_detected` |
| `currency` | | From the office. Never converted, never added together |

A combination with at least one event gets a row, with 0 in the KPIs that had none. For example, the week of 2026-12-28 with one delivery of 20 leadership workbooks in Valencia at 12.50 and one USB-C hub handed out in Miami:

| office | programme_id | week_start | total_material_cost | kits_delivered_count | shortage | variance | currency |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `valencia` | `basic-leadership` | 2026-12-28 | 250.00 | 0 | 0 | 0 | `EUR` |
| `miami` | `onboarding` | 2026-12-28 | 0.00 | 1 | 0 | 0 | `USD` |

## 4. Destination

A new schema, `reporting`, with two tables. The pipeline never writes to `telemetry_events` or to the inventory tables.

```sql
create schema if not exists reporting;

-- Exactly as in the BRIEFING, section 5.
create table reporting.weekly_office_program_performance (
  id uuid primary key default gen_random_uuid(),
  office text not null,
  programme_id text not null,
  week_start date not null,
  total_material_cost numeric not null default 0,
  kits_delivered_count integer not null default 0,
  shortage_events_count integer not null default 0,
  cost_variance_events_count integer not null default 0,
  currency text not null,
  computed_at timestamptz not null default now(),
  unique (office, programme_id, week_start)
);
```

`reporting.pipeline_runs` is in section 6. Both have row level security on, like the other tables, so Supabase's public API can't read them.

## 5. Idempotency and updates

**The rule:** a week is always calculated from all its events, and the result *replaces* what was there. Nothing is ever added to an existing number. Running once or five times gives the same table.

**Three layers against duplicates**

| Layer | Key | Mechanism |
| --- | --- | --- |
| Event | `eventId`, which is the primary key of `telemetry_events` | `on conflict do nothing` when it is stored |
| Row of the report | `(office, programme_id, week_start)` | Unique constraint and upsert |
| Run | One `running` row per pipeline | Unique index (section 6) |

**The load** is one transaction with two statements:

```sql
insert into reporting.weekly_office_program_performance as t
  (office, programme_id, week_start, total_material_cost, kits_delivered_count,
   shortage_events_count, cost_variance_events_count, currency)
values (…)
on conflict (office, programme_id, week_start) do update set
  total_material_cost = excluded.total_material_cost,
  kits_delivered_count = excluded.kits_delivered_count,
  shortage_events_count = excluded.shortage_events_count,
  cost_variance_events_count = excluded.cost_variance_events_count,
  currency = excluded.currency,
  computed_at = now()
where (t.total_material_cost, t.kits_delivered_count, t.shortage_events_count,
       t.cost_variance_events_count, t.currency)
  is distinct from
      (excluded.total_material_cost, excluded.kits_delivered_count, excluded.shortage_events_count,
       excluded.cost_variance_events_count, excluded.currency);

-- Rows of these weeks that the new calculation no longer produces.
delete from reporting.weekly_office_program_performance
where week_start = any(:weeks)
  and (office, programme_id, week_start) not in (…the keys just calculated…);
```

The `where` leaves equal rows alone, so a repeated run changes nothing, not even `computed_at`. The `delete` only matters if a rule is corrected later: events never disappear, so in a normal run it finds nothing.

**What happens if the load fails and the pipeline runs again**

1. The connection drops after some rows. The transaction was not committed, so PostgreSQL undoes all of them. The table still has the previous complete version, and readers never see half a week.
2. The run is marked `failed`, with `phase = loading`.
3. The next run reads the same closed weeks and calculates the same rows. It can also include events that arrived in between.
4. The upsert writes them all. The result is the same as if the first run had worked.

**If the source updates records instead of adding them.** `telemetry_events` doesn't, but the strategy is ready for it, because it doesn't depend on "new rows since last time". Each run reads the current state of the whole window and replaces the result. If an event of last week was corrected at the source, the next run overwrites that week's row through its unique key. The old value is kept in the log (`changed_rows`). For a source too big to read again, the change would be to add an `updated_at` column there, read only the weeks with changes since the last completed run, and still calculate those weeks in full.

## 6. Execution log

One row per run. It is written when the run *starts*, so a run that dies also leaves a trace.

```sql
create table reporting.pipeline_runs (
  run_id uuid primary key default gen_random_uuid(),
  pipeline text not null,
  trigger text not null check (trigger in ('schedule', 'manual', 'cli', 'backfill')),
  triggered_by text,
  status text not null check (status in ('running', 'completed', 'failed')),
  phase text not null check (phase in ('starting', 'extracting', 'transforming', 'loading', 'done')),
  window_start date not null,
  window_end date not null,
  started_at timestamptz not null default now(),
  finished_at timestamptz,
  events_read integer,
  events_rejected integer,
  orders_expected integer,
  rows_written integer,
  changed_rows jsonb not null default '[]',
  warnings jsonb not null default '[]',
  error text
);

-- Only one run at a time.
create unique index pipeline_runs_one_running
  on reporting.pipeline_runs (pipeline) where status = 'running';
```

| Field | Type | Why an audit needs it |
| --- | --- | --- |
| `run_id` | uuid | Names one run. It also goes in the Prefect logs, so both can be read together |
| `pipeline` | text | The same table can serve future pipelines |
| `trigger` | text | Tells a scheduled run from one that a person started |
| `triggered_by` | text | `uuid` of the person who started a manual run. No name or email |
| `status` | text | Did it work? The first thing to look at |
| `phase` | text | How far it got: where to look after a failure |
| `window_start`, `window_end` | date | Which weeks this run is responsible for. Without them, "completed" says nothing about last week |
| `started_at`, `finished_at` | timestamptz | How long it took, and if it was ready on Monday morning. No `finished_at` means it is running or it died |
| `events_read` | integer | 0 with a completed run means a quiet week. No run at all means that the pipeline didn't work |
| `events_rejected` | integer | Events set aside. More than 0 means that a number in the report may be too low |
| `orders_expected` | integer | Orders in `asset_entry` and `asset_exit` for the same weeks. Compared with the order events, it measures what telemetry lost |
| `rows_written` | integer | Rows inserted or changed. 0 in a repeated run is the proof of idempotency |
| `changed_rows` | jsonb | Old and new values of rows that were already published. If Laura asks why last week's number moved, the answer is here |
| `warnings` | jsonb | Problems that didn't stop the run, such as low coverage |
| `error` | text | Type of the error and the task. Never the full message, which can contain the database address |

**From a report row back to the click that caused it:** row → `week_start`, `office` and `programme_id` → events with those `tags` → `requestId`, which is also in the other events of the same action. To know which run wrote a row, look for the completed run whose `started_at` and `finished_at` contain its `computed_at`.

**Coverage.** `check_coverage` divides the order events by `orders_expected`. Below 95%, the run adds a warning with the office and the week. The report is still published, and the warning is visible in the status endpoint.

## 7. Recovery and concurrent runs

**After a failure.** Each task that uses the database tries again 3 times, after 10, 30 and 60 seconds, which covers a short cut. If that isn't enough, the run ends as `failed`. A person can start it again, or the next schedule does it. Either way it starts from the extraction: it takes seconds, and data calculated before the failure could already be old.

**What is persisted as a checkpoint** is not partial data but which weeks are done: a week is done when a `completed` run covers it. The next window starts at the first week that isn't, so a month without runs repairs itself.

**Two runs at once.** The schedule starts at 06:00 and someone clicks "Run now" at 06:05:

1. `open_run` inserts its row with `status = 'running'`. The unique index accepts only one per pipeline.
2. The second insert fails, so that run never starts. The endpoint answers `409` with the `run_id` of the one in progress.
3. If a run has been `running` for more than 30 minutes, its process died. `open_run` marks it as `failed` and continues, so a dead run can't block the pipeline forever.

A row in a table is used instead of a PostgreSQL session lock, because the API connects through Supabase's transaction pooler, where session locks don't work.

**Late events.** An event with a `timestamp` from last week that arrives today is included by the next run, because it calculates the last 4 weeks again. The row is replaced, not increased, and the change is recorded in `changed_rows`. For anything older, a person starts a `backfill` for that week.

## 8. Prefect

One main flow in `data/pipelines/pipeline.py`. The calculation is in `data/process/weekly_performance.py`, as a plain function that can be tested without Prefect or a database.

**Flow** `weekly_office_program_performance(window_start=None, window_end=None, trigger="schedule", triggered_by=None)`

| Task | Input → output | Retries | If it fails |
| --- | --- | --- | --- |
| `open_run` | Window → `run_id` | 3 | The flow stops. Nothing was read or written |
| `extract_events` | Window → raw events | 3 | Run `failed`, phase `extracting` |
| `transform_weekly_performance` | Raw events → rows of the report, and the number of rejected events | 0: the same input fails the same way | Run `failed`, phase `transforming` |
| `load_weekly_performance` | Rows → rows written, changed rows | 3: the load is idempotent, so repeating it is safe | Run `failed`, phase `loading`. The table keeps the previous version |
| `check_coverage` | Window, events → warnings | 1 | Called with `return_state=True`: the run continues and only adds a warning |
| `close_run` | Result → final row in the log | 3 | The row stays `running` and is closed by the 30-minute rule |

**States**

| State | Where | What it means here |
| --- | --- | --- |
| `Scheduled` | Flow | Waiting for Monday |
| `Running` | Flow and tasks | There is a `running` row in `pipeline_runs` |
| `AwaitingRetry` | Tasks with the database | A short cut. Nobody has to act yet |
| `Completed` | Flow | The table has the closed weeks |
| `Failed` | Flow | A critical task used all its retries. A hook on the flow writes `failed` and the phase |
| `Failed` | `check_coverage` only | Accepted. The flow still ends as `Completed` |

**Schedule:** cron `0 6 * * 1`, time zone UTC. The week closes at 00:00 UTC, which is Sunday evening in Miami. Six hours give time for the last batches and still arrive before work starts in both offices.

**Blocks and variables**

| Name | Kind | Contents |
| --- | --- | --- |
| `nexova-supabase` | `Secret` block | Connection link to Supabase. Never in the code or in the repository |
| `nexova-pipeline-alerts` | Notification block | Where a `Failed` run is reported |
| `pipeline_window_weeks` | Variable | `4` |
| `pipeline_min_coverage` | Variable | `0.95` |

**Later:** part 3 splits the three stages into subflows. The tasks are already separated that way, so it only changes how they are grouped.

## 9. Endpoints

In a new module, `services/api/reporting/`, separate from `services/api/telemetry/`. The BRIEFING calls it `services/reporting/`: in this repository the FastAPI app lives in `services/api/`. The endpoints only check permissions and shape the answer. All the logic stays in `data/pipelines/`.

| Endpoint | What for | Calls in `data/pipelines/` | Who |
| --- | --- | --- | --- |
| `GET /reporting/weekly-office-program-performance?week_start=2026-12-28` | **KPI query.** All offices and programmes of a week. By default, the most recent calculated week | `queries.get_weekly_performance(week_start)` | Any logged-in user |
| `GET /reporting/pipeline-runs/latest` | **Status.** The last run: status, phase, times, counts and warnings | `runs.get_latest_run()` | Any logged-in user |
| `POST /reporting/pipeline-runs` | **Manual trigger.** Optional `week_start` for a backfill | `runs.request_run()`, then the flow `pipeline.weekly_office_program_performance` in the background | `admin` and `manager` |

**KPI query**, as in the BRIEFING:

```json
{
  "week_start": "2026-12-28",
  "entries": [
    {
      "office": "valencia", "programme_id": "basic-leadership", "total_material_cost": 250.00,
      "kits_delivered_count": 0, "shortage_events_count": 0, "cost_variance_events_count": 0, "currency": "EUR"
    }
  ]
}
```

| Case | Answer |
| --- | --- |
| The week was calculated and had no activity | `200` with `"entries": []` |
| The week has not been calculated | `404` with a clear message. An empty list would look like a quiet week |
| `week_start` is not a Monday | `422` |

**Manual trigger:** `202` with the `run_id`, without waiting for the end. `409` if a run is in progress. `422` for a week that isn't closed.

## 10. Design questions

| Question | Answer in this design |
| --- | --- |
| **1. Duplicates at the source** | The key is `eventId`. It is the primary key of `telemetry_events`, and the insert ignores one that already exists. The pipeline counts rows, so it can't count an event twice. Two real orders by mistake have two `eventId`s and two `order_id`s: that is a business error, and it is corrected with an order |
| **2. Run again after a failed load** | The load is one transaction, so 847 of 1,412 rows can't happen: it is all or nothing. The next run calculates the same weeks and replaces them (section 5) |
| **3. Late events** | The last 4 weeks are calculated again in each run. Old and new values go to `changed_rows` (section 7) |
| **4. Silence or true absence** | A completed run with `events_read = 0` is a quiet week. Orders in the database without events means that capture failed (`orders_expected`). No completed run for the week means that the pipeline didn't run. The status endpoint shows the three cases |
| **5. Traceability** | `requestId` joins the events of one action, and `run_id` joins the log, Prefect and the window (section 6). An event belongs to a week by its own `timestamp`, not by when it was processed, so two windows processed together can't create a false peak |
| **6. Growth or loss** | The events are compared with the orders, which are stored by another path. If both go up, the business grows. If orders stay and events go down, measurements are being lost, and coverage falls below 95% |
| **7. Database outage** | Retries first. Then `failed`, with its phase. The next run starts at the first week without a completed run (section 7) |
| **8. Buffer in the browser** | Not now. The backoffice keeps events in memory, tries again 3 times, and uses `sendBeacon` when the tab closes. `localStorage` would survive a long cut, but it leaves data on shared computers and sends events days late. An order can't be registered without a connection anyway, so little would be gained. If it is added one day, it belongs in the frontend service, and the server already removes duplicates |
| **9. Retry of the sending** | The `eventId` does the work of an `Idempotency-Key`, one per event. `200` means that the valid events are stored, also if they already were. `503`, `500` or no answer means try again: repeating is always safe |
| **10. Concurrent runs** | One `running` row per pipeline, by a unique index. The second one gets `409`. A dead run is closed after 30 minutes (section 7) |

## 11. Open points

| Point | Proposal for v1 | Who decides |
| --- | --- | --- |
| **"Kits delivered" counts orders, not units.** The BRIEFING defines `kits_delivered_count` as the count of `outbound_order_created`. One order of 10 kits counts as 1 | Follow the BRIEFING, and show it in the report as deliveries. `quantity` is in the event, so changing it later only needs a backfill | Elena |
| `onboarding` is a programme for equipment of new hires, not a training | Include it. The BRIEFING says "training or onboarding material" | Laura and Elena |
| Weeks are cut at 00:00 UTC, so Sunday night in Miami belongs to the next week | Follow the BRIEFING (UTC) | Laura |
| A lost event makes the cost too low, although the order exists | Show the coverage next to the report. Reading the cost from `asset_entry` would be exact, but the BRIEFING sets `telemetry_events` as the source | Sergio (CTO) |
| The API image doesn't include `data/` today | Part 2 adds it to `services/Dockerfile`, so the endpoints can import from `data/pipelines/` | Technology |

## 12. Part 3: subflows, tests and dashboard

Added when the pipeline was taken to production level. Sections 1 to 11 are the original design.

**Subflows.** The main flow only coordinates. Each phase can run alone, with everything it needs as a parameter:

| Subflow | Input → output | Tasks |
| --- | --- | --- |
| `extract_office_programme_events` | Window → events | `read_telemetry_events` |
| `transform_weekly_kpis` | Events → rows, and events set aside | `set_aside_invalid_events`, `material_cost_per_office_programme`, `kits_delivered`, `shortage_frequency`, `cost_variance_frequency`, `weekly_kpi_rows` |
| `load_weekly_office_program_performance` | Run, window, rows → rows changed | `upsert_weekly_kpis` |
| `check_order_coverage` (optional, `return_state=True`) | Window, events → orders, warnings | `compare_events_with_orders` |

These names replace `extract_events`, `transform_weekly_performance`, `load_weekly_performance` and `check_coverage` of section 8. `open_run`, `record_phase` and `close_run` stay in the main flow, because they belong to the run and not to a phase.

**Enhancements that come from the design questions**

| Enhancement | Question | Why it was worth building |
| --- | --- | --- |
| The dashboard says when last week's report is missing, and tells it apart from a week without activity | 4. Silence or true absence | It is the failure that Laura can't see: an old report looks like a new one |
| The dashboard says when orders of the week were not recorded | 6. Growth or loss | A cost that is too low looks like good news |
| One run at a time, and a dead run doesn't block the next (built in part 2) | 10. Concurrent runs | The schedule and a manual run can meet |

**Tests:** `python -m pytest tests/pipelines/test_pipeline.py`, from the repository root. No database.

**Dashboard:** `/reporting` in the backoffice, from `GET /reporting/weekly-office-program-performance`.
