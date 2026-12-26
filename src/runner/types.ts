/** The kinds of work the runner knows how to start. Each has a prompt template of the same name. */
export type JobType = 'revise' | 'issue' | 'research';

/** One unit of work, stored as a pg-boss job's data. */
export interface Job {
  type: JobType;
  /** Identifies the work, and gives the job its id. Examples: `issue:12`, `research:person.mary`, `revise:34@<review id>`. */
  key: string;
  /** A short human-readable description, shown in `status`, `runs` and the dashboard. */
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

/** `stopped` means the job was cancelled or the runner shut down; `error` means the agent never got to run. */
export type RunStatus = 'succeeded' | 'failed' | 'timed-out' | 'stopped' | 'error';

/** What is known when a run starts. */
export interface RunStarted {
  runId: string;
  /** The pg-boss job. */
  jobId: string;
  /** 1 for the job's first run, 2 for its retry. */
  attempt: number;
  job: Job;
  startedAt: Date;
  logPath: string;
}

/** How a run ended, whether or not the agent succeeded. */
export interface RunFinished {
  runId: string;
  endedAt: Date;
  status: RunStatus;
  exitCode: number | null;
  signal: string | null;
  model: string | null;
  models: string[];
  sessionId: string | null;
  numTurns: number | null;
  tokens: TokenUsage;
  costUsd: number | null;
  pullRequestUrl: string | null;
  error: string | null;
}
