import { execFileSync } from 'node:child_process';
import { mkdir, writeFile } from 'node:fs/promises';
import { join } from 'node:path';
import { describe, expect, it } from 'bun:test';
import { runCommand } from '../../src/runner/exec.js';
import { gitRepo } from '../../src/runner/repo.js';
import { tempDir } from './fakes.js';

const git = (cwd: string, ...args: string[]) =>
  execFileSync('git', ['-c', 'user.name=Test', '-c', 'user.email=test@example.test', '-c', 'init.defaultBranch=main', ...args], { cwd, encoding: 'utf8' }).trim();

/** A local "origin" with one commit on main, and a clone of it. No network. */
async function setup() {
  const dir = await tempDir();
  const seed = join(dir, 'seed');
  await mkdir(join(seed, 'research'), { recursive: true });
  await writeFile(join(seed, 'research', 'queue.yaml'), '- { id: person.mary, name: Mary }\n');
  git(dir, 'init', '--quiet', seed);
  git(seed, 'add', '.');
  git(seed, 'commit', '--quiet', '-m', 'seed');
  git(dir, 'clone', '--quiet', '--bare', seed, join(dir, 'origin.git'));
  git(dir, 'clone', '--quiet', join(dir, 'origin.git'), join(dir, 'clone'));
  return { dir, clone: join(dir, 'clone'), repo: gitRepo(join(dir, 'clone'), runCommand) };
}

describe('gitRepo', () => {
  it('reads files from origin/main, not the working tree', async () => {
    const { clone, repo } = await setup();
    await writeFile(join(clone, 'local-only.txt'), 'x');
    await repo.fetch();
    expect(await repo.readFile('research/queue.yaml')).toContain('person.mary');
    expect(await repo.fileExists('research/queue.yaml')).toBe(true);
    expect(await repo.fileExists('local-only.txt')).toBe(false);
    expect(await repo.readFile('data/people/mary.yaml')).toBeNull();
  });

  it('fails when git cannot read, rather than calling the file or branch missing', async () => {
    const { dir } = await setup();
    const broken = gitRepo(join(dir, 'not-a-clone'), runCommand);
    await expect(broken.readFile('research/queue.yaml')).rejects.toThrow('exited with 128');
    await expect(broken.fileExists('research/queue.yaml')).rejects.toThrow('exited with 128');
    await expect(broken.remoteBranchExists('main')).rejects.toThrow('exited with 128');
  });

  it('creates a worktree on a new branch, and can check the branch out again after a kept run is detached', async () => {
    const { dir, repo } = await setup();
    const first = join(dir, 'wt', 'run-1');
    await repo.addWorktree(first, 'agent/issue-1');
    expect(git(first, 'branch', '--show-current')).toBe('agent/issue-1');
    expect(await repo.remoteBranchExists('agent/issue-1')).toBe(false);

    await repo.detachWorktree(first);
    const second = join(dir, 'wt', 'run-2');
    await repo.addWorktree(second, 'agent/issue-1');
    expect(git(second, 'branch', '--show-current')).toBe('agent/issue-1');

    await repo.removeWorktree(second);
    expect(git(join(dir, 'clone'), 'worktree', 'list')).not.toContain('run-2');
  });
});
