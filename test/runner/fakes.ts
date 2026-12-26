import { mkdtemp, readdir, readFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { PGlite } from '@electric-sql/pglite';
import { fromPglite, type PgBoss } from 'pg-boss';
import { defaultConfig, type RunnerConfig } from '../../src/runner/config.js';
import type { GitHub, Issue, PullRequest, Review } from '../../src/runner/github.js';
import { defineQueues, openQueue } from '../../src/runner/queue.js';
import type { Repo } from '../../src/runner/repo.js';

export async function tempDir(): Promise<string> {
  return mkdtemp(join(tmpdir(), 'hbw-runner-'));
}

export async function testConfig(overrides: Partial<RunnerConfig> = {}): Promise<RunnerConfig> {
  const dir = await tempDir();
  return {
    ...defaultConfig(join(dir, 'state')),
    repoDir: join(dir, 'repo'),
    logDir: join(dir, 'logs'),
    ...overrides,
  };
}

export function pr(overrides: Partial<PullRequest> & { number: number }): PullRequest {
  return {
    title: `PR ${overrides.number}`,
    url: `https://github.com/Hey-Bible/hey-bible-world/pull/${overrides.number}`,
    headRefName: `branch-${overrides.number}`,
    headRefOid: `${overrides.number}`.padStart(40, 'a'),
    isCrossRepository: false,
    files: [],
    closesIssues: [],
    ...overrides,
  };
}

export interface FakeGitHub extends GitHub {
  calls: string[];
}

export function fakeGitHub(data: { issues?: Issue[]; pulls?: PullRequest[]; reviews?: Record<number, Review[]>; writers?: string[]; labelers?: Record<string, { login: string; isBot: boolean }> } = {}): FakeGitHub {
  const calls: string[] = [];
  return {
    calls,
    async openIssuesWithLabel(label) {
      calls.push(`issues:${label}`);
      return data.issues ?? [];
    },
    async openPullRequests() {
      calls.push('pulls');
      return data.pulls ?? [];
    },
    async reviews(pullNumber) {
      calls.push(`reviews:${pullNumber}`);
      return data.reviews?.[pullNumber] ?? [];
    },
    async labeledBy(issueNumber, label) {
      calls.push(`labeledBy:${issueNumber}:${label}`);
      return data.labelers?.[`${issueNumber}:${label}`] ?? null;
    },
    async canWrite(login) {
      calls.push(`canWrite:${login}`);
      return (data.writers ?? []).includes(login);
    },
  };
}

export interface FakeRepo extends Repo {
  files: Map<string, string>;
  worktrees: string[];
  removed: string[];
  detached: string[];
  fetches: number;
}

/** A repo whose default branch holds `files`. */
export function fakeRepo(files: Record<string, string> = {}): FakeRepo {
  const repo: FakeRepo = {
    files: new Map(Object.entries(files)),
    worktrees: [],
    removed: [],
    detached: [],
    fetches: 0,
    async fetch() {
      repo.fetches++;
    },
    async fileExists(path) {
      return repo.files.has(path);
    },
    async remoteBranchExists() {
      return false;
    },
    async addWorktree(dir) {
      repo.worktrees.push(dir);
    },
    async removeWorktree(dir) {
      repo.removed.push(dir);
    },
    async detachWorktree(dir) {
      repo.detached.push(dir);
    },
  };
  return repo;
}

const MIGRATIONS = join(import.meta.dirname, '../../supabase/migrations');

export interface TestQueue extends AsyncDisposable {
  boss: PgBoss;
  /** Waits for `check` to return something truthy. */
  until<T>(what: string, check: () => Promise<T | null | undefined>): Promise<T>;
}

/** The real queue on an in-process Postgres (PGlite), with this repository's migrations applied. */
export async function testQueue(): Promise<TestQueue> {
  const db = new PGlite();
  for (const file of (await readdir(MIGRATIONS)).sort()) await db.exec(await readFile(join(MIGRATIONS, file), 'utf8'));
  const boss = await openQueue({ db: fromPglite(db), backend: 'pglite', useListenNotify: true, flowIntervalSeconds: 1 });
  await defineQueues(boss, 120);
  return {
    boss,
    async until(what, check) {
      for (let i = 0; i < 400; i++) {
        const found = await check();
        if (found) return found;
        await Bun.sleep(20);
      }
      throw new Error(`Timed out waiting for ${what}`);
    },
    async [Symbol.asyncDispose]() {
      await boss.stop({ timeout: 1000 });
      await db.close();
    },
  };
}
