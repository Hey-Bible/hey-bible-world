import type { RunnerConfig } from './config.js';
import type { GitHub } from './github.js';
import type { Lock, LockDir } from './locks.js';
import type { RunLog } from './records.js';
import type { Repo } from './repo.js';
import { cachedGitHub, type JobSource } from './sources/source.js';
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
  isPaused(): Promise<boolean>;
  /** Hands a claimed job to a worker. Must not wait for the run to finish. */
  startWorker(job: Job, lock: Lock): Promise<void>;
  log(message: string): void;
}

export interface TickResult {
  /** Why nothing was started, when the tick stopped early. */
  skipped: 'paused' | 'another tick is running' | 'no free slots' | null;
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
  const { config, locks, runLog, log } = deps;
  const result: TickResult = { skipped: null, active: 0, started: [], waiting: false, errors: [] };

  if (await deps.isPaused()) {
    result.skipped = 'paused';
    return result;
  }
  const tickLock = await deps.tickLocks.acquire('tick');
  if (!tickLock) {
    result.skipped = 'another tick is running';
    return result;
  }

  try {
    let active = (await locks.active()).length;
    result.active = active;
    if (active >= config.concurrency) {
      result.skipped = 'no free slots';
      return result;
    }

    await deps.repo.fetch();
    const context = { config, github: cachedGitHub(deps.github), repo: deps.repo };

    const { only } = deps;
    for (const source of deps.sources) {
      if (only && !only.some((selector) => selector.startsWith(`${source.type}:`))) continue;
      if (active >= config.concurrency) {
        result.waiting = true;
        break;
      }
      let jobs: Job[];
      try {
        jobs = await source.discover(context);
      } catch (error) {
        const message = `${source.type} source failed: ${(error as Error).message}`;
        result.errors.push(message);
        log(message);
        continue;
      }
      for (const job of jobs) {
        if (only && !only.some((selector) => selects(selector, job))) continue;
        const history = await runLog.history(job.key);
        if (history.succeeded || history.unsuccessful >= attemptLimit(job, config)) continue;
        if (active >= config.concurrency) {
          result.waiting = true;
          break;
        }
        const lock = await locks.acquire(job.branch, job.key);
        if (!lock) {
          result.waiting = true;
          continue;
        }
        try {
          await deps.startWorker(job, lock);
        } catch (error) {
          await lock.release();
          const message = `Could not start ${job.key}: ${(error as Error).message}`;
          result.errors.push(message);
          log(message);
          continue;
        }
        active++;
        result.started.push(job);
        log(`Started ${job.key} on ${job.branch}`);
      }
    }
    result.active = active;
    return result;
  } finally {
    await tickLock.release();
  }
}
