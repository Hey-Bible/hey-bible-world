import { mustRun, type CommandRunner } from './exec.js';

/** The git operations the runner needs. Files are read from the remote default branch, not the working tree. */
export interface Repo {
  fetch(): Promise<void>;
  /** Reads a file from origin's default branch, or null if it does not exist there. */
  readFile(path: string): Promise<string | null>;
  fileExists(path: string): Promise<boolean>;
  remoteBranchExists(branch: string): Promise<boolean>;
  /** Creates a worktree at `dir` on a local `branch` that starts from `origin/<branch>` if it exists, else from the default branch. */
  addWorktree(dir: string, branch: string): Promise<void>;
  removeWorktree(dir: string): Promise<void>;
  /** Leaves a worktree in place but frees its branch, so a later run can check the branch out again. */
  detachWorktree(dir: string): Promise<void>;
}

export function gitRepo(repoDir: string, run: CommandRunner, baseBranch = 'main', git = 'git'): Repo {
  const g = (args: string[]) => run(git, ['-C', repoDir, ...args]);
  const must = (args: string[]) => mustRun(run, git, ['-C', repoDir, ...args]);
  const base = `origin/${baseBranch}`;

  const repo: Repo = {
    async fetch() {
      await must(['fetch', '--prune', '--quiet', 'origin']);
    },
    async readFile(path) {
      const result = await g(['show', `${base}:${path}`]);
      return result.code === 0 ? result.stdout : null;
    },
    async fileExists(path) {
      return (await g(['cat-file', '-e', `${base}:${path}`])).code === 0;
    },
    async remoteBranchExists(branch) {
      return (await g(['rev-parse', '--verify', '--quiet', `refs/remotes/origin/${branch}`])).code === 0;
    },
    async addWorktree(dir, branch) {
      const start = (await repo.remoteBranchExists(branch)) ? `origin/${branch}` : base;
      // -B resets a local branch left over from an earlier attempt; --no-track keeps pushes explicit.
      await must(['worktree', 'add', '--no-track', '-B', branch, dir, start]);
    },
    async removeWorktree(dir) {
      await must(['worktree', 'remove', '--force', dir]);
      await g(['worktree', 'prune']);
    },
    async detachWorktree(dir) {
      await mustRun(run, git, ['-C', dir, 'checkout', '--quiet', '--detach']);
    },
  };
  return repo;
}
