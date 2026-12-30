-- Tables of the reporting schema (PIPELINE_DESIGN.md, sections 4 and 6). Safe to run many times.

create schema if not exists reporting;

-- As in nexova-BRIEFING.md, section 5.
create table if not exists reporting.weekly_office_program_performance (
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

create table if not exists reporting.pipeline_runs (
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
create unique index if not exists pipeline_runs_one_running
  on reporting.pipeline_runs (pipeline) where status = 'running';

-- Only this backend reads and writes them, like the other tables in Supabase.
alter table reporting.weekly_office_program_performance enable row level security;
alter table reporting.pipeline_runs enable row level security;
