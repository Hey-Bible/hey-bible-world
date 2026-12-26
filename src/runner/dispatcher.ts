import type { RunnerConfig } from './config.js';
import type { GitHub } from './github.js';
import type { Lock, LockDir } from './locks.js';
import type { RunLog } from './records.js';
import type { Repo } from './repo.js';
import { cachedGitHub, type JobSource, type SourceContext } from './sources/source.js';
import type { Job } from './types.js';

export interface TickDeps {
  config: RunnerConfig;
  github: GitHub;
  repo: Repo;
  /** Job locks, one per branch. A live lock is a run in progress. */
  locks: LockDir;
  /** Holds the single lock that keeps two ticks from claiming at once. */
  tickLocks: LockDir;
  runLog: RunLog;
  sources: JobSource[];
  /** Start only these jobs (see `selects`). Unset means every job. */
  only?: string[];
  /** Hands a claimed job to a worker. Must not wait for the run to finish. */
  startWorker(job: Job, lock: Lock): Promise<void>;
  log(message: string): void;
}

export interface TickResult {
  /** Why nothing was started, when the tick stopped early. */
  skipped: 'another tick is running' | 'no free slots' | null;
  active: number;
  started: Job[];
  /** True when a job could be waiting on a busy slot or branch, so another pass is worth making later. */
  waiting: boolean;
  /** Problems with a source or a worker. The tick carries on past them. */
  errors: string[];
}

/** Attempts allowed per job key. A rejected commit is revised once; other jobs get `maxAttempts`. */
export function attemptLimit(job: Job, config: RunnerConfig): number {
  return job.type === 'revise' ? 1 : config.maxAttempts;
}

/** Whether a `--only` selector names this job: its key, or its key without the `@<review id>` part. */
export const selects = (selector: string, job: Job) => job.key === selector || job.key.startsWith(`${selector}@`);

/**
 * One dispatcher pass: count runs in progress, ask each source for jobs in
 * priority order, and start as many as there are free slots. Jobs are locked
 * by branch, so two runs never take the same job or work on the same branch.
 */
export async function tick(deps: TickDeps): Promise<TickResult> {
  const result: TickResult = { skipped: null, active: 0, started: [], waiting: false, errors: [] };
  const tickLock = await deps.tickLocks.acquire('tick');
  if (!tickLock) return { ...result, skipped: 'another tick is running' };

  try {
    result.active = (await deps.locks.active()).length;
    if (result.active >= deps.config.concurrency) return { ...result, skipped: 'no free slots' };

    await deps.repo.fetch();
    await fillSlots(deps, result);
    return result;
  } finally {
    await tickLock.release();
  }
}

/** Starts jobs until the slots are full or the sources run out, recording each in `result`. */
async function fillSlots(deps: TickDeps, result: TickResult): Promise<void> {
  const context: SourceContext = { config: deps.config, github: cachedGitHub(deps.github), repo: deps.repo };
  const { only } = deps;
  const fail = (message: string) => {
    result.errors.push(message);
    deps.log(message);
  };

  for (const source of deps.sources) {
    if (only && !only.some((selector) => selector.startsWith(`${source.type}:`))) continue;
    if (result.active >= deps.config.concurrency) {
      result.waiting = true; // This source was not asked, so it may have work.
      return;
    }
    for (const job of await discover(source, context, fail)) {
      if (only && !only.some((selector) => selects(selector, job))) continue;
      if (await isSpent(deps, job)) continue;
      if (result.active >= deps.config.concurrency) {
        result.waiting = true;
        return;
      }
      const started = await startJob(deps, job, fail);
      if (started === 'branch is busy') result.waiting = true;
      if (started !== 'started') continue;
      result.active++;
      result.started.push(job);
      deps.log(`Started ${job.key} on ${job.branch}`);
    }
  }
}

/** A source's jobs. One that fails is reported and gives none, so the other sources still run. */
async function discover(source: JobSource, context: SourceContext, fail: (message: string) => void): Promise<Job[]> {
  try {
    return await source.discover(context);
  } catch (error) {
    fail(`${source.type} source failed: ${(error as Error).message}`);
    return [];
  }
}

/** Whether a job already succeeded or used up its attempts. */
async function isSpent(deps: TickDeps, job: Job): Promise<boolean> {
  const history = await deps.runLog.history(job.key);
  return history.succeeded || history.unsuccessful >= attemptLimit(job, deps.config);
}

/** Locks a job's branch and hands the job to a worker. */
async function startJob(deps: TickDeps, job: Job, fail: (message: string) => void): Promise<'started' | 'branch is busy' | 'failed'> {
  const lock = await deps.locks.acquire(job.branch, job.key);
  if (!lock) return 'branch is busy';
  try {
    await deps.startWorker(job, lock);
    return 'started';
  } catch (error) {
    await lock.release();
    fail(`Could not start ${job.key}: ${(error as Error).message}`);
    return 'failed';
  }
}
