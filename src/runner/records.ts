import type { Db } from 'pg-boss';
import type { JobType, RunFinished, RunStarted, RunStatus, TokenUsage } from './types.js';

/** A row of `runner.runs` (see supabase/migrations). */
export interface RunRecord {
  id: string;
  jobKey: string;
  jobType: JobType;
  title: string;
  attempt: number;
  /** `running` also covers a run whose Mac lost power before it could record an end. */
  status: RunStatus | 'running';
  startedAt: Date;
  endedAt: Date | null;
  model: string | null;
  tokens: TokenUsage;
  costUsd: number | null;
  pullRequestUrl: string | null;
  error: string | null;
  logPath: string;
}

/** The run history: one row per run, with its tokens and cost. */
export class RunStore {
  constructor(private readonly db: Db) {}

  async start({ runId, jobId, attempt, job, startedAt, logPath }: RunStarted): Promise<void> {
    await this.db.executeSql(
      `insert into runner.runs (id, job_id, job_key, job_type, title, branch, attempt, started_at, log_path)
       values ($1, $2, $3, $4, $5, $6, $7, $8, $9)`,
      [runId, jobId, job.key, job.type, job.title, job.branch, attempt, startedAt.toISOString(), logPath],
    );
  }

  async finish(run: RunFinished): Promise<void> {
    await this.db.executeSql(
      `update runner.runs set ended_at = $2, status = $3, exit_code = $4, signal = $5, model = $6, models = $7, session_id = $8,
         num_turns = $9, input_tokens = $10, output_tokens = $11, cache_creation_tokens = $12, cache_read_tokens = $13,
         cost_usd = $14, pull_request_url = $15, error = $16
       where id = $1`,
      [
        run.runId, run.endedAt.toISOString(), run.status, run.exitCode, run.signal, run.model, run.models, run.sessionId,
        run.numTurns, run.tokens.input, run.tokens.output, run.tokens.cacheCreation, run.tokens.cacheRead,
        run.costUsd, run.pullRequestUrl, run.error,
      ],
    );
  }

  /** Runs, newest first. */
  async list(limit: number | null = null): Promise<RunRecord[]> {
    // Postgres drivers return bigint and numeric as text, so ask for floats.
    const { rows } = await this.db.executeSql(
      `select id, job_key as "jobKey", job_type as "jobType", title, attempt, status, started_at as "startedAt", ended_at as "endedAt",
         model, cost_usd::float8 as "costUsd", pull_request_url as "pullRequestUrl", error, log_path as "logPath",
         json_build_object('input', input_tokens, 'output', output_tokens, 'cacheCreation', cache_creation_tokens, 'cacheRead', cache_read_tokens) as tokens
       from runner.runs order by started_at desc limit $1`,
      [limit],
    );
    return rows as RunRecord[];
  }
}

export interface Totals {
  runs: number;
  succeeded: number;
  costUsd: number;
  tokens: TokenUsage;
}

export function totals(runs: RunRecord[]): Totals {
  const t: Totals = { runs: runs.length, succeeded: 0, costUsd: 0, tokens: { input: 0, output: 0, cacheCreation: 0, cacheRead: 0 } };
  for (const run of runs) {
    if (run.status === 'succeeded') t.succeeded++;
    t.costUsd += run.costUsd ?? 0;
    t.tokens.input += run.tokens.input;
    t.tokens.output += run.tokens.output;
    t.tokens.cacheCreation += run.tokens.cacheCreation;
    t.tokens.cacheRead += run.tokens.cacheRead;
  }
  return t;
}
