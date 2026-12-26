-- One row per agent run: what it did, how it ended, and what it cost.
-- pg-boss keeps the jobs in its own schema (pgboss) and creates that itself.
create schema if not exists runner;

create table runner.runs (
  id text primary key,
  job_id uuid not null,
  job_key text not null,
  job_type text not null,
  title text not null,
  branch text not null,
  -- 1 for a job's first run, 2 for its retry.
  attempt integer not null,
  status text not null default 'running' check (status in ('running', 'succeeded', 'failed', 'timed-out', 'stopped', 'error')),
  started_at timestamptz not null,
  ended_at timestamptz,
  exit_code integer,
  signal text,
  model text,
  models text[] not null default '{}',
  session_id text,
  num_turns integer,
  input_tokens bigint not null default 0,
  output_tokens bigint not null default 0,
  cache_creation_tokens bigint not null default 0,
  cache_read_tokens bigint not null default 0,
  cost_usd numeric(12, 6),
  pull_request_url text,
  error text,
  -- Transcripts stay on the machine that ran the agent.
  log_path text not null
);

create index runs_started_at on runner.runs (started_at desc);
create index runs_job_id on runner.runs (job_id);

-- No policies: only the runner's own database connection can read or write runs.
alter table runner.runs enable row level security;
