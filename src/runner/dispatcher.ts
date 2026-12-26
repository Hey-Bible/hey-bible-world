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
  /** Hands a claimed job to a worker. Must not wait for the run to finish. */
  startWorker(job: Job, lock: Lock): Promise<void>;
  log(message: string): void;
}

export interface TickResult {
  /** Why nothing was started, when the tick stopped early. */
  skipped: 'another tick is running' | 'no free slots' | null;
  active: number;
  started: Job[];
  /** Problems with a source or a worker. The tick carries on past them. */
  errors: string[];
}

/** Attempts allowed per job key. A rejected commit is revised once; other jobs get `maxAttempts`. */
export function attemptLimit(job: Job, config: RunnerConfig): number {
  return job.type === 'revise' ? 1 : config.maxAttempts;
}

/**
 * One dispatcher pass: count runs in progress, ask each source for jobs in
 * priority order, and start as many as there are free slots. Jobs are locked
 * by branch, so two runs never take the same job or work on the same branch.
 */
export async function tick(deps: TickDeps): Promise<TickResult> {
  const result: TickResult = { skipped: null, active: 0, started: [], errors: [] };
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
  const fail = (message: string) => {
    result.errors.push(message);
    deps.log(message);
  };

  for (const source of deps.sources) {
    if (result.active >= deps.config.concurrency) return;
    for (const job of await discover(source, context, fail)) {
      if (result.active >= deps.config.concurrency) return;
      if (!(await startJob(deps, job, fail))) continue;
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

/** Locks a job and hands it to a worker. False if it is finished, out of attempts, locked by another run, or failed to start. */
async function startJob(deps: TickDeps, job: Job, fail: (message: string) => void): Promise<boolean> {
  const history = await deps.runLog.history(job.key);
  if (history.succeeded || history.unsuccessful >= attemptLimit(job, deps.config)) return false;
  const lock = await deps.locks.acquire(job.branch, job.key);
  if (!lock) return false;
  try {
    await deps.startWorker(job, lock);
    return true;
  } catch (error) {
    await lock.release();
    fail(`Could not start ${job.key}: ${(error as Error).message}`);
    return false;
  }
}
