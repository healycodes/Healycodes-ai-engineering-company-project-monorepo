-- Dead letter queue: the tasks that failed all their attempts. Safe to run many times.

create table if not exists dead_letter_tasks (
  id uuid primary key default gen_random_uuid(),
  task_id uuid not null unique,
  task_name text not null,
  args jsonb not null,
  attempt integer not null,
  error text not null,
  failed_at timestamptz not null default now()
);

create index if not exists dead_letter_tasks_failed_at on dead_letter_tasks (failed_at);

-- Only this backend reads and writes it, like the other tables in Supabase.
alter table dead_letter_tasks enable row level security;
