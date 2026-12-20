import { join } from 'node:path';
import { describe, expect, it } from 'vitest';
import type { RunnerConfig } from '../../src/runner/config.js';
import { tick, type TickDeps } from '../../src/runner/dispatcher.js';
import { LockDir, type Lock } from '../../src/runner/locks.js';
import { RunLog } from '../../src/runner/records.js';
import type { JobSource } from '../../src/runner/sources/index.js';
import type { Job, JobType } from '../../src/runner/types.js';
import { fakeGitHub, fakeRepo, testConfig } from './fakes.js';

const job = (type: JobType, n: number): Job => ({ type, key: `${type}:${n}`, title: `${type} ${n}`, branch: `agent/${type}-${n}`, vars: {} });

function staticSource(type: JobType, jobs: Job[]): JobSource {
  return { type, discover: async () => jobs };
}

async function setup(config: RunnerConfig, sources: JobSource[], extra: Partial<TickDeps> = {}) {
  const held: Lock[] = [];
  const logs: string[] = [];
  const deps: TickDeps = {
    config,
    github: fakeGitHub(),
    repo: fakeRepo(),
    locks: new LockDir(join(config.stateDir, 'locks', 'jobs'), { ttlMs: 60_000, isAlive: () => true }),
    tickLocks: new LockDir(join(config.stateDir, 'locks', 'tick'), { ttlMs: 60_000, isAlive: () => true }),
    runLog: new RunLog(join(config.stateDir, 'runs.jsonl')),
    sources,
    isPaused: async () => false,
    // A worker that keeps running: it holds its lock until the test releases it.
    startWorker: async (_job, lock) => {
      held.push(lock);
    },
    log: (m) => logs.push(m),
    ...extra,
  };
  return { deps, held, logs };
}

async function recordRun(runLog: RunLog, key: string, runId: string, status: 'succeeded' | 'failed') {
  await runLog.append({ event: 'started', runId, jobType: 'issue', jobKey: key, title: key, branch: 'b', startedAt: '2026-12-13T00:00:00.000Z', logPath: 'l', worktree: 'w' });
  await runLog.append({
    event: 'finished', runId, jobType: 'issue', jobKey: key, startedAt: '', endedAt: '', durationMs: 0, status, exitCode: 0, signal: null, model: null, models: [],
    sessionId: null, numTurns: null, tokens: { input: 0, output: 0, cacheCreation: 0, cacheRead: 0 }, costUsd: 0, logPath: 'l', stderrPath: 's', pullRequestUrl: null, error: null,
  });
}

describe('tick', () => {
  it('starts no more runs than the concurrency limit, and fills slots as runs finish', async () => {
    const config = await testConfig({ concurrency: 2 });
    const jobs = [1, 2, 3, 4, 5].map((n) => job('issue', n));
    const { deps, held } = await setup(config, [staticSource('issue', jobs)]);

    const first = await tick(deps);
    expect(first.started.map((j) => j.key)).toEqual(['issue:1', 'issue:2']);
    expect(first.active).toBe(2);

    const second = await tick(deps);
    expect(second).toMatchObject({ skipped: 'no free slots', started: [] });

    // issue:1 finishes.
    await recordRun(deps.runLog, 'issue:1', 'run-1', 'succeeded');
    await held[0]!.release();
    const third = await tick(deps);
    // issue:2 is still locked, so the free slot goes to issue:3.
    expect(third.started.map((j) => j.key)).toEqual(['issue:3']);
  });

  it('takes jobs from sources in priority order', async () => {
    const config = await testConfig({ concurrency: 3 });
    const { deps } = await setup(config, [staticSource('revise', [job('revise', 1)]), staticSource('issue', [job('issue', 1), job('issue', 2)]), staticSource('research', [job('research', 1)])]);
    expect((await tick(deps)).started.map((j) => j.key)).toEqual(['revise:1', 'issue:1', 'issue:2']);
  });

  it('never gives one job to two runs, even when two ticks race', async () => {
    const config = await testConfig({ concurrency: 5 });
    const jobs = [1, 2, 3].map((n) => job('issue', n));
    const { deps, held } = await setup(config, [staticSource('issue', jobs)]);
    // Separate tick locks so both ticks really run at once; the job locks must still hold.
    const other = { ...deps, tickLocks: new LockDir(join(config.stateDir, 'locks', 'tick2'), { ttlMs: 60_000 }) };
    const [a, b] = await Promise.all([tick(deps), tick(other)]);
    const keys = [...a.started, ...b.started].map((j) => j.key).sort();
    expect(keys).toEqual(['issue:1', 'issue:2', 'issue:3']);
    expect(held).toHaveLength(3);
  });

  it('does nothing while another tick holds the tick lock', async () => {
    const config = await testConfig();
    const { deps } = await setup(config, [staticSource('issue', [job('issue', 1)])]);
    await deps.tickLocks.acquire('tick');
    expect(await tick(deps)).toMatchObject({ skipped: 'another tick is running', started: [] });
  });

  it('does nothing while paused, without asking GitHub', async () => {
    const config = await testConfig();
    const repo = fakeRepo();
    const { deps } = await setup(config, [staticSource('issue', [job('issue', 1)])], { isPaused: async () => true, repo });
    expect(await tick(deps)).toMatchObject({ skipped: 'paused', started: [] });
    expect(repo.fetches).toBe(0);
  });

  it('skips jobs that already succeeded or used up their attempts, and revises a rejected commit once', async () => {
    const config = await testConfig({ concurrency: 5, maxAttempts: 2 });
    const { deps } = await setup(config, [staticSource('revise', [job('revise', 1)]), staticSource('issue', [job('issue', 1), job('issue', 2), job('issue', 3)])]);
    const record = (key: string, runId: string, status: 'succeeded' | 'failed') => recordRun(deps.runLog, key, runId, status);
    await record('revise:1', 'a', 'failed');
    await record('issue:1', 'b', 'succeeded');
    await record('issue:2', 'c', 'failed');
    await record('issue:2', 'd', 'failed');
    await record('issue:3', 'e', 'failed');
    expect((await tick(deps)).started.map((j) => j.key)).toEqual(['issue:3']);
  });

  it('starts only the jobs it was asked for, and asks no other source', async () => {
    const config = await testConfig({ concurrency: 5 });
    const revise = (pr: number) => ({ ...job('revise', pr), key: `revise:${pr}@99` });
    const untouched: JobSource = { type: 'research', discover: async () => { throw new Error('should not be asked'); } };
    const { deps } = await setup(config, [staticSource('revise', [revise(3), revise(30)]), staticSource('issue', [job('issue', 1), job('issue', 12)]), untouched], { only: ['revise:3', 'issue:12'] });
    const result = await tick(deps);
    expect(result.started.map((j) => j.key)).toEqual(['revise:3@99', 'issue:12']);
    expect(result).toMatchObject({ waiting: false, errors: [] });
  });

  it('says work is waiting when a job finds its slot or branch busy, and not when the job is already done', async () => {
    const config = await testConfig({ concurrency: 2 });
    const { deps } = await setup(config, [staticSource('issue', [job('issue', 1), job('issue', 2), job('issue', 3)])]);
    expect(await tick({ ...deps, only: ['issue:1'] })).toMatchObject({ waiting: false });
    expect(await tick({ ...deps, only: ['issue:1'] })).toMatchObject({ waiting: true, started: [] }); // Its branch is locked.
    expect(await tick(deps)).toMatchObject({ waiting: true, active: 2 }); // issue:3 has no slot.

    const done = await setup(await testConfig({ concurrency: 1 }), [staticSource('issue', [job('issue', 1), job('issue', 2)])]);
    await recordRun(done.deps.runLog, 'issue:2', 'a', 'succeeded');
    expect(await tick(done.deps)).toMatchObject({ waiting: false, active: 1 });
  });

  it('reports a failing source and still runs the others', async () => {
    const config = await testConfig();
    const broken: JobSource = { type: 'revise', discover: async () => { throw new Error('gh: rate limited'); } };
    const { deps, logs } = await setup(config, [broken, staticSource('issue', [job('issue', 1)])]);
    const result = await tick(deps);
    expect(result.errors).toEqual(['revise source failed: gh: rate limited']);
    expect(result.started.map((j) => j.key)).toEqual(['issue:1']);
    expect(logs).toContain('revise source failed: gh: rate limited');
  });

  it('releases the lock when a worker cannot start', async () => {
    const config = await testConfig();
    const { deps } = await setup(config, [staticSource('issue', [job('issue', 1)])], {
      startWorker: async () => {
        throw new Error('spawn failed');
      },
    });
    const result = await tick(deps);
    expect(result.started).toEqual([]);
    expect(result.errors).toEqual(['Could not start issue:1: spawn failed']);
    expect(await deps.locks.read('agent/issue-1')).toBeNull();
  });
});
