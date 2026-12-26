import type { PgBoss } from 'pg-boss';
import type { RunnerConfig } from './config.js';
import type { GitHub } from './github.js';
import { addTask } from './queue.js';
import type { Repo } from './repo.js';
import { settleMerged } from './research.js';
import { issueJobs } from './sources/issues.js';
import { reviseJobs } from './sources/review.js';

export interface SyncDeps {
  config: RunnerConfig;
  boss: PgBoss;
  github: GitHub;
  repo: Repo;
}

export interface SyncResult {
  /** Titles of tasks added to the queue. */
  added: string[];
  /** Entities found on main, whose dependents may now start. */
  merged: string[];
}

/**
 * Brings the queue up to date with GitHub: adds requested changes and labeled issues that are
 * not in it yet, and releases research that was waiting for a merge. Safe to run at any time.
 */
export async function sync({ config, boss, github, repo }: SyncDeps): Promise<SyncResult> {
  await repo.fetch();
  const merged = await settleMerged(boss, (path) => repo.fileExists(path));
  const context = { config, github, pulls: await github.openPullRequests() };
  const added = [];
  for (const job of [...(await reviseJobs(context)), ...(await issueJobs(context))]) {
    if (await addTask(boss, job)) added.push(job.title);
  }
  return { added, merged };
}
