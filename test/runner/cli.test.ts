import { execFile, execFileSync } from 'node:child_process';
import { mkdir, readdir, writeFile } from 'node:fs/promises';
import { join } from 'node:path';
import { describe, expect, it } from 'bun:test';
import type { RunSummary } from '../../src/runner/records.js';
import { tempDir } from './fakes.js';

const CLI = join(import.meta.dirname, '../../src/runner/cli.ts');
const FIXTURE = join(import.meta.dirname, 'fixtures/claude-stream.jsonl');

/** A state dir, a clone of a local repository with a research queue, and stand-ins for gh and claude. One run at a time. */
async function setup({ queue = '- { id: person.mary, name: Mary }\n', claudeExit = 0 } = {}) {
  const dir = await tempDir();
  const git = (...args: string[]) => execFileSync('git', ['-c', 'user.name=Test', '-c', 'user.email=test@example.test', '-c', 'init.defaultBranch=main', ...args], { cwd: dir });
  await mkdir(join(dir, 'origin', 'research'), { recursive: true });
  await writeFile(join(dir, 'origin', 'research', 'queue.yaml'), queue);
  git('init', '--quiet', 'origin');
  git('-C', 'origin', 'add', '.');
  git('-C', 'origin', 'commit', '--quiet', '-m', 'seed');
  git('clone', '--quiet', 'origin', 'clone');

  await writeFile(join(dir, 'gh'), `#!/bin/sh\ntouch '${dir}/gh-called'\necho "[]"\n`, { mode: 0o755 });
  await writeFile(join(dir, 'claude'), `#!/bin/sh\ncat > '${dir}/prompt.txt'\ncat '${FIXTURE}'\nexit ${claudeExit}\n`, { mode: 0o755 });
  const stateDir = join(dir, 'state');
  await mkdir(stateDir);
  await writeFile(
    join(stateDir, 'config.json'),
    JSON.stringify({ concurrency: 1, repoDir: join(dir, 'clone'), logDir: join(dir, 'logs'), ghBin: join(dir, 'gh'), claude: { bin: join(dir, 'claude') } }),
  );

  const runner = (...args: string[]) =>
    new Promise<{ code: number; out: string }>((resolve) => {
      const child = execFile(process.execPath, [CLI, ...args], { env: { ...process.env, HBW_RUNNER_STATE_DIR: stateDir } }, (_, stdout, stderr) =>
        resolve({ code: child.exitCode ?? -1, out: stdout + stderr }),
      );
    });
  return { dir, stateDir, runner };
}

type Runner = (...args: string[]) => Promise<{ code: number; out: string }>;
const recorded = async (runner: Runner) => (JSON.parse((await runner('runs', '--json')).out) as { runs: RunSummary[] }).runs;

/** Waits for the detached workers to record how `count` runs ended. Newest first. */
async function finishedRuns(runner: Runner, count: number): Promise<RunSummary[]> {
  for (let i = 0; i < 100; i++) {
    const runs = await recorded(runner);
    if (runs.filter((run) => run.finished).length >= count) return runs;
    await Bun.sleep(50);
  }
  throw new Error(`${count} run(s) never finished`);
}

const TWO = '- { id: person.mary, name: Mary }\n- { id: person.joseph, name: Joseph }\n';

describe('runner', () => {
  it('starts a worker for a queued job, records the run and does not start it again', async () => {
    const { dir, stateDir, runner } = await setup();
    const first = await runner('tick');
    expect(first.out).toContain('Started research:person.mary on agent/research-person-mary');
    expect(first.code).toBe(75); // The only slot is taken, so work may be left.

    const [run] = await finishedRuns(runner, 1);
    expect(run!.finished).toMatchObject({ status: 'succeeded', exitCode: 0, error: null });
    expect(run!.finished!.costUsd).toBeGreaterThan(0);
    expect(await Bun.file(join(dir, 'prompt.txt')).text()).toContain('`person.mary`');
    expect(await readdir(join(stateDir, 'worktrees'))).toEqual([]);

    // The run's own follow-up pass finds nothing left to start.
    const tickLog = Bun.file(join(dir, 'logs', 'tick.log'));
    for (let i = 0; i < 100 && !(await tickLog.text()).includes('started 0, 0 running, 0 error(s)'); i++) await Bun.sleep(50);
    expect(await tickLog.text()).toContain('started 0, 0 running, 0 error(s)');
    expect(await recorded(runner)).toHaveLength(1);
  }, 20_000);

  it('starts the next job itself when a run succeeds', async () => {
    const { runner } = await setup({ queue: TWO });
    expect((await runner('tick')).out).toContain('started 1, 1 running');
    const runs = await finishedRuns(runner, 2);
    expect(runs.map((run) => run.jobKey)).toEqual(['research:person.joseph', 'research:person.mary']);
  }, 20_000);

  it('does not start another job after a failed run', async () => {
    const { dir, runner } = await setup({ queue: TWO, claudeExit: 1 });
    await runner('tick');
    await finishedRuns(runner, 1);
    await Bun.sleep(1_000); // Longer than a follow-up pass takes to start a run.
    expect(await recorded(runner)).toHaveLength(1);
    expect((await Bun.file(join(dir, 'logs', 'tick.log')).text()).match(/Tick:/g)).toHaveLength(1);
  }, 20_000);

  it('starts nothing while paused', async () => {
    const { dir, runner } = await setup();
    await runner('pause', 'reviewing');
    expect((await runner('status')).out).toContain('Paused: reviewing');
    expect((await runner('tick')).out).toContain('Tick: paused.');
    expect(await readdir(dir)).not.toContain('gh-called');
    await runner('resume'); // Looks for work at once.
    expect((await runner('status')).out).toContain('Running (not paused).');
    await finishedRuns(runner, 1);
  }, 20_000);

  it('stops rather than carrying on when it cannot tell whether it is paused', async () => {
    const { stateDir, runner } = await setup();
    await mkdir(join(stateDir, 'paused')); // Exists, but cannot be read as a file.
    const { code, out } = await runner('tick');
    expect(code).toBe(1);
    expect(out).toContain('EISDIR');
    expect(out).not.toContain('Started');
  }, 20_000);
});
