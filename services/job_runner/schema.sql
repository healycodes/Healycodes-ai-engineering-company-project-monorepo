-- Control table of the scheduled jobs. Safe to run many times: job_runner creates it on the first run.
--
-- Not the same as reporting.pipeline_runs: this table says what the nightly script did, and
-- pipeline_runs says what the pipeline did inside its own process.

create table if not exists job_runs (
  id uuid primary key default gen_random_uuid(),
  job_name text not null,
  target_date date not null,
  status text not null default 'pending' check (status in ('pending', 'processing', 'completed', 'failed')),
  started_at timestamptz,
  finished_at timestamptz,
  error_message text,
  created_at timestamptz not null default now()
);

create index if not exists job_runs_job_name_target_date on job_runs (job_name, target_date);

-- The lock is the status itself. These two rules only make the database refuse what the script
-- already checks, for the case of two copies that ask in the same millisecond.
create unique index if not exists job_runs_one_processing on job_runs (job_name) where status = 'processing';
create unique index if not exists job_runs_one_completed on job_runs (job_name, target_date) where status = 'completed';

-- Only this backend reads and writes it, like the other tables in Supabase.
alter table job_runs enable row level security;
