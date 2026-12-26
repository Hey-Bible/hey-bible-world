import { execFile, execFileSync } from 'node:child_process';
import { mkdir, readdir, writeFile } from 'node:fs/promises';
import { join } from 'node:path';
import { describe, expect, it } from 'bun:test';
import type { RunSummary } from '../../src/runner/records.js';
import { tempDir } from './fakes.js';

const CLI = join(import.meta.dirname, '../../src/runner/cli.ts');
const FIXTURE = join(import.meta.dirname, 'fixtures/claude-stream.jsonl');

/** A state dir, a clone of a local repository with one queued research job, and stand-ins for gh and claude. */
async function setup() {
  const dir = await tempDir();
  const git = (...args: string[]) => execFileSync('git', ['-c', 'user.name=Test', '-c', 'user.email=test@example.test', '-c', 'init.defaultBranch=main', ...args], { cwd: dir });
  await mkdir(join(dir, 'origin', 'research'), { recursive: true });
  await writeFile(join(dir, 'origin', 'research', 'queue.yaml'), '- { id: person.mary, name: Mary }\n');
  git('init', '--quiet', 'origin');
  git('-C', 'origin', 'add', '.');
  git('-C', 'origin', 'commit', '--quiet', '-m', 'seed');
  git('clone', '--quiet', 'origin', 'clone');

  await writeFile(join(dir, 'gh'), `#!/bin/sh\ntouch '${dir}/gh-called'\necho "[]"\n`, { mode: 0o755 });
  await writeFile(join(dir, 'claude'), `#!/bin/sh\ncat > '${dir}/prompt.txt'\ncat '${FIXTURE}'\n`, { mode: 0o755 });
  const stateDir = join(dir, 'state');
  await mkdir(stateDir);
  await writeFile(
    join(stateDir, 'config.json'),
    JSON.stringify({ repoDir: join(dir, 'clone'), logDir: join(dir, 'logs'), ghBin: join(dir, 'gh'), claude: { bin: join(dir, 'claude') } }),
  );

  const runner = (...args: string[]) =>
    new Promise<{ code: number; out: string }>((resolve) => {
      const child = execFile(process.execPath, [CLI, ...args], { env: { ...process.env, HBW_RUNNER_STATE_DIR: stateDir } }, (_, stdout, stderr) =>
        resolve({ code: child.exitCode ?? -1, out: stdout + stderr }),
      );
    });
  return { dir, stateDir, runner };
}

/** Waits for the detached worker to record how its run ended. */
async function finishedRun(runner: (...args: string[]) => Promise<{ out: string }>): Promise<RunSummary> {
  for (let i = 0; i < 100; i++) {
    const { runs } = JSON.parse((await runner('runs', '--json')).out) as { runs: RunSummary[] };
    if (runs[0]?.finished) return runs[0];
    await Bun.sleep(50);
  }
  throw new Error('the run never finished');
}

describe('runner', () => {
  it('starts a worker for a queued job, records the run and does not start it again', async () => {
    const { dir, stateDir, runner } = await setup();
    const first = await runner('tick');
    expect(first.out).toContain('Started research:person.mary on agent/research-person-mary');
    expect(first.code).toBe(0);

    const run = await finishedRun(runner);
    expect(run.finished).toMatchObject({ status: 'succeeded', exitCode: 0, error: null });
    expect(run.finished!.costUsd).toBeGreaterThan(0);
    expect(await Bun.file(join(dir, 'prompt.txt')).text()).toContain('`person.mary`');
    expect(await readdir(join(stateDir, 'worktrees'))).toEqual([]);

    expect((await runner('tick')).out).toContain('started 0, 0 running, 0 error(s)');
  }, 20_000);

  it('starts nothing while paused', async () => {
    const { dir, runner } = await setup();
    await runner('pause', 'reviewing');
    expect((await runner('status')).out).toContain('Paused: reviewing');
    expect((await runner('tick')).out).toContain('Tick: paused.');
    expect(await readdir(dir)).not.toContain('gh-called');
    await runner('resume');
    expect((await runner('status')).out).toContain('Running (not paused).');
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
