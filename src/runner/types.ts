/** The kinds of work the runner knows how to start. */
export const JOB_TYPES = ['revise', 'issue', 'research', 'render'] as const;
export type JobType = (typeof JOB_TYPES)[number];

/** One unit of work found by a job source. */
export interface Job {
  type: JobType;
  /**
   * Identifies the job across ticks. Two runs never hold the same key at once,
   * and attempts are counted per key. Examples: `issue:12`, `research:person.mary`,
   * `revise:34@<review id>`.
   */
  key: string;
  /** A short human-readable description, shown in `status` and `runs`. */
  title: string;
  /** The branch the run works on. New work starts it from the default branch. */
  branch: string;
  /**
   * Other repositories of the same owner, by name, that the run may write to. Its token
   * always covers the runner's own repository.
   */
  extraRepos?: string[];
  /** Values for the job type's prompt template placeholders. */
  vars: Record<string, string>;
}

/** Token counts for one run, summed over every model it used. */
export interface TokenUsage {
  input: number;
  output: number;
  cacheCreation: number;
  cacheRead: number;
}

export type RunStatus = 'succeeded' | 'failed' | 'timed-out' | 'error';

/** Written when a run starts. */
export interface RunStarted {
  event: 'started';
  runId: string;
  jobType: JobType;
  jobKey: string;
  title: string;
  branch: string;
  startedAt: string;
  logPath: string;
  worktree: string;
}

/** Written when a run ends, whether or not the agent succeeded. */
export interface RunFinished {
  event: 'finished';
  runId: string;
  jobType: JobType;
  jobKey: string;
  startedAt: string;
  endedAt: string;
  durationMs: number;
  status: RunStatus;
  exitCode: number | null;
  signal: string | null;
  model: string | null;
  models: string[];
  sessionId: string | null;
  numTurns: number | null;
  tokens: TokenUsage;
  costUsd: number | null;
  logPath: string;
  stderrPath: string;
  pullRequestUrl: string | null;
  error: string | null;
}

/** Written by `runner reset <key>`: attempts before it no longer count. */
export interface JobReset {
  event: 'reset';
  jobKey: string;
  at: string;
}

export type RunEvent = RunStarted | RunFinished | JobReset;
