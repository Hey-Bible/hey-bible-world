import { readFile, writeFile, copyFile, mkdir } from 'node:fs/promises';
import { join } from 'node:path';
import { describe, expect, it } from 'bun:test';
import { claudeArgs, claudeExecutor, makeRunId, runJob, type AgentExecutor, type AgentRequest } from '../../src/runner/job.js';
import { LockDir } from '../../src/runner/locks.js';
import { RunLog } from '../../src/runner/records.js';
import type { Job } from '../../src/runner/types.js';
import { fakeRepo, testConfig } from './fakes.js';

const FIXTURE = new URL('./fixtures/claude-stream.jsonl', import.meta.url);

const researchJob: Job = {
  type: 'research',
  key: 'research:person.mary',
  title: 'Research Mary (person.mary)',
  branch: 'agent/research-person-mary',
  vars: { entityId: 'person.mary', entityName: 'Mary', entityPath: 'data/people/mary.yaml', entityNotes: 'None.' },
};

async function setup(overrides = {}) {
  const config = await testConfig(overrides);
  const repo = fakeRepo();
  const runLog = new RunLog(join(config.stateDir, 'runs.jsonl'));
  const locks = new LockDir(join(config.stateDir, 'locks'), { ttlMs: 60_000 });
  const lock = (await locks.acquire(researchJob.branch))!;
  return { config, repo, runLog, locks, lock };
}

/** Stands in for `claude`: writes the recorded transcript and exits with the given code. */
function fakeClaude(exitCode = 0, transcript: URL | null = FIXTURE): AgentExecutor & { requests: AgentRequest[] } {
  const requests: AgentRequest[] = [];
  const executor = async (request: AgentRequest) => {
    requests.push(request);
    if (transcript) await copyFile(transcript, request.transcriptPath);
    await writeFile(request.stderrPath, '');
    return { exitCode, signal: null, timedOut: false };
  };
  return Object.assign(executor, { requests });
}

describe('runJob', () => {
  it('runs the agent in a fresh worktree with the filled-in prompt and records tokens, cost and logs', async () => {
    const { config, repo, runLog, locks, lock } = await setup();
    const executor = fakeClaude();
    const times = [new Date('2026-12-13T03:15:00Z'), new Date('2026-12-13T03:22:00Z')];
    const finish = await runJob({ config, repo, runLog, executor, now: () => times.shift()! }, researchJob, 'run-1', lock);

    const worktree = join(config.worktreesDir, 'run-1');
    expect(repo.worktrees).toEqual([worktree]);
    expect(repo.removed).toEqual([worktree]);
    const [request] = executor.requests;
    expect(request!.cwd).toBe(worktree);
    expect(request!.timeoutMs).toBe(120 * 60_000);
    expect(request!.prompt).toContain('**Mary** with the id `person.mary`, at `data/people/mary.yaml`');
    expect(request!.prompt).toContain('branch `agent/research-person-mary`');
    expect(request!.prompt).not.toMatch(/\{\{/);

    expect(finish).toMatchObject({
      status: 'succeeded',
      exitCode: 0,
      durationMs: 7 * 60_000,
      model: 'claude-opus-5-5',
      costUsd: 1.8734215,
      tokens: { input: 10324, output: 15575, cacheCreation: 84211, cacheRead: 1650320 },
      pullRequestUrl: 'https://github.com/Hey-Bible/hey-bible-world/pull/42',
      logPath: join(config.logDir, 'runs', 'run-1.jsonl'),
      error: null,
    });
    expect(await readFile(finish.logPath, 'utf8')).toBe(await readFile(FIXTURE, 'utf8'));

    const [run] = await runLog.runs();
    expect(run).toMatchObject({ runId: 'run-1', jobKey: 'research:person.mary', jobType: 'research', finished: finish });
    expect(await locks.read(researchJob.branch)).toBeNull();
  });

  it('records a failed run, keeps its worktree for inspection and releases the lock', async () => {
    const { config, repo, runLog, locks, lock } = await setup();
    const finish = await runJob({ config, repo, runLog, executor: fakeClaude(1, null) }, researchJob, 'run-2', lock);
    expect(finish).toMatchObject({ status: 'failed', exitCode: 1, costUsd: null, error: 'The transcript has no result message.' });
    // Kept, but detached so a retry can check the branch out again.
    expect(repo.removed).toEqual([]);
    expect(repo.detached).toEqual([join(config.worktreesDir, 'run-2')]);
    expect(await locks.read(researchJob.branch)).toBeNull();
  });

  it('runs the agent with the environment runEnv builds (GitHub App mode)', async () => {
    const { config, repo, runLog, lock } = await setup();
    const executor = fakeClaude();
    const runEnv = async () => ({ PATH: '/state/auth/bin:/usr/bin', GIT_AUTHOR_NAME: 'bezalel[bot]' });
    await runJob({ config, repo, runLog, executor, runEnv }, researchJob, 'run-env', lock);
    expect(executor.requests[0]!.env).toEqual({ PATH: '/state/auth/bin:/usr/bin', GIT_AUTHOR_NAME: 'bezalel[bot]' });
    expect(executor.requests[0]!.prompt).toContain('`Runner: self-hosted-mac`');
  });

  it('leaves the environment alone without runEnv (ambient sign-in)', async () => {
    const { config, repo, runLog, lock } = await setup();
    const executor = fakeClaude();
    await runJob({ config, repo, runLog, executor }, researchJob, 'run-ambient', lock);
    expect(executor.requests[0]!.env).toBeUndefined();
  });

  it('records an error and starts no agent when the app cannot sign in', async () => {
    const { config, repo, runLog, locks, lock } = await setup();
    const executor = fakeClaude();
    const runEnv = async (): Promise<NodeJS.ProcessEnv> => {
      throw new Error('POST /app/installations/777/access_tokens returned 401: Bad credentials');
    };
    const finish = await runJob({ config, repo, runLog, executor, runEnv }, researchJob, 'run-noauth', lock);
    expect(finish).toMatchObject({ status: 'error', error: 'POST /app/installations/777/access_tokens returned 401: Bad credentials' });
    expect(executor.requests).toEqual([]);
    expect(await locks.read(researchJob.branch)).toBeNull();
  });

  it('records a timed-out run', async () => {
    const { config, repo, runLog, lock } = await setup();
    const executor: AgentExecutor = async () => ({ exitCode: null, signal: 'SIGTERM', timedOut: true });
    const finish = await runJob({ config, repo, runLog, executor }, researchJob, 'run-3', lock);
    expect(finish).toMatchObject({ status: 'timed-out', signal: 'SIGTERM', error: 'Stopped after 120 minutes.' });
  });

  it('still records a finish when setup fails', async () => {
    const { config, runLog, locks, lock } = await setup();
    const repo = fakeRepo();
    repo.addWorktree = async () => {
      throw new Error('fatal: a branch named agent/research-person-mary is already checked out');
    };
    const finish = await runJob({ config, repo, runLog, executor: fakeClaude() }, researchJob, 'run-4', lock);
    expect(finish).toMatchObject({ status: 'error', error: 'fatal: a branch named agent/research-person-mary is already checked out' });
    expect((await runLog.runs())[0]?.finished?.status).toBe('error');
    expect(await locks.read(researchJob.branch)).toBeNull();
  });

  it('fails a job whose prompt template has a placeholder the job does not fill', async () => {
    const { config, repo, runLog, lock } = await setup();
    const promptsDir = join(config.stateDir, 'prompts');
    await mkdir(promptsDir, { recursive: true });
    await writeFile(join(promptsDir, 'research.md'), 'Research {{entityId}} using {{nonsense}}.');
    const finish = await runJob({ config: { ...config, promptsDir }, repo, runLog, executor: fakeClaude() }, researchJob, 'run-5', lock);
    expect(finish).toMatchObject({ status: 'error', error: 'Prompt has no value for: nonsense' });
    expect(repo.worktrees).toEqual([]);
  });
});

describe('claudeExecutor', () => {
  it('reports how the agent ended when it exits without reading its prompt', async () => {
    const config = await testConfig();
    await mkdir(config.stateDir, { recursive: true });
    const bin = join(config.stateDir, 'claude');
    await writeFile(bin, '#!/bin/sh\nexec <&-\necho "not signed in" >&2\nexit 3\n', { mode: 0o755 });
    const stderrPath = join(config.stateDir, 'stderr.log');
    const result = await claudeExecutor({ ...config, claude: { ...config.claude, bin } })({
      cwd: config.stateDir,
      prompt: 'x'.repeat(1_000_000), // More than a pipe holds, so the write cannot finish.
      transcriptPath: join(config.stateDir, 'transcript.jsonl'),
      stderrPath,
      timeoutMs: 10_000,
    });
    expect(result).toEqual({ exitCode: 3, signal: null, timedOut: false });
    expect(await readFile(stderrPath, 'utf8')).toContain('not signed in');
  });
});

describe('claudeArgs', () => {
  it('asks for a non-interactive stream-json run with the configured permission mode and model', async () => {
    const config = await testConfig();
    expect(claudeArgs(config)).toEqual(['-p', '--output-format', 'stream-json', '--verbose', '--permission-mode', 'auto', '--permission-prompts', 'none']);
    expect(claudeArgs({ ...config, claude: { ...config.claude, model: 'opus', extraArgs: [] } })).toEqual([
      '-p', '--output-format', 'stream-json', '--verbose', '--permission-mode', 'auto', '--model', 'opus',
    ]);
  });
});

describe('makeRunId', () => {
  it('makes a sortable, readable id', () => {
    const at = new Date('2026-12-13T03:15:00.123Z');
    expect(makeRunId(researchJob, at)).toBe('20261213T031500Z-research-person-mary');
    expect(makeRunId({ ...researchJob, key: `revise:40@${'f'.repeat(40)}` }, at)).toBe('20261213T031500Z-revise-40-fffffff');
  });
});
