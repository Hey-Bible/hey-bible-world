import { mustRun, type CommandRunner } from './exec.js';

/** The git operations the runner needs. Files are looked up on the remote default branch, not the working tree. */
export interface Repo {
  fetch(): Promise<void>;
  /** Whether origin's default branch has the file, as of the last fetch. */
  fileExists(path: string): Promise<boolean>;
  remoteBranchExists(branch: string): Promise<boolean>;
  /** Creates a worktree at `dir` on a local `branch` that starts from `origin/<branch>` if it exists, else from the default branch. */
  addWorktree(dir: string, branch: string): Promise<void>;
  removeWorktree(dir: string): Promise<void>;
  /** Leaves a worktree in place but frees its branch, so a later run can check the branch out again. */
  detachWorktree(dir: string): Promise<void>;
}

export function gitRepo(repoDir: string, run: CommandRunner, baseBranch = 'main', git = 'git'): Repo {
  const must = (args: string[]) => mustRun(run, git, ['-C', repoDir, ...args]);
  const base = `origin/${baseBranch}`;

  let fetching: Promise<unknown> | null = null;

  const repo: Repo = {
    // Two fetches at once would fail on each other's ref locks, so they share one.
    async fetch() {
      fetching ??= must(['fetch', '--prune', '--quiet', 'origin']).finally(() => {
        fetching = null;
      });
      await fetching;
    },
    // ls-tree prints nothing for a missing path and fails for anything else. `git show` fails for both.
    async fileExists(path) {
      return (await must(['ls-tree', '--full-tree', '--name-only', base, '--', path])) !== '';
    },
    async remoteBranchExists(branch) {
      return (await must(['for-each-ref', '--format=%(refname)', `refs/remotes/origin/${branch}`]))
        .split('\n')
        .includes(`refs/remotes/origin/${branch}`);
    },
    async addWorktree(dir, branch) {
      const start = (await repo.remoteBranchExists(branch)) ? `origin/${branch}` : base;
      // -B resets a local branch left over from an earlier attempt; --no-track keeps pushes explicit.
      await must(['worktree', 'add', '--no-track', '-B', branch, dir, start]);
    },
    async removeWorktree(dir) {
      await must(['worktree', 'remove', '--force', dir]);
      await must(['worktree', 'prune']);
    },
    async detachWorktree(dir) {
      await mustRun(run, git, ['-C', dir, 'checkout', '--quiet', '--detach']);
    },
  };
  return repo;
}
