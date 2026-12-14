import { mustRun, type CommandRunner } from './exec.js';

export interface Issue {
  number: number;
  title: string;
  url: string;
}

export interface PullRequest {
  number: number;
  title: string;
  url: string;
  headRefName: string;
  headRefOid: string;
  isCrossRepository: boolean;
  /** Paths the pull request changes. */
  files: string[];
  /** Issues the pull request will close when merged. */
  closesIssues: number[];
}

export interface CommitStatus {
  context: string;
  state: 'error' | 'failure' | 'pending' | 'success';
  description: string | null;
  targetUrl: string | null;
}

/** The GitHub reads the job sources need. */
export interface GitHub {
  openIssuesWithLabel(label: string): Promise<Issue[]>;
  openPullRequests(): Promise<PullRequest[]>;
  /** The latest status for each context on a commit. */
  commitStatuses(sha: string): Promise<CommitStatus[]>;
}

const LIMIT = '200';

/** Reads GitHub through the `gh` CLI, which handles auth. */
export function ghGitHub(repo: string, run: CommandRunner, gh = 'gh'): GitHub {
  return {
    async openIssuesWithLabel(label) {
      const out = await mustRun(run, gh, ['issue', 'list', '-R', repo, '--state', 'open', '--label', label, '--limit', LIMIT, '--json', 'number,title,url']);
      return (JSON.parse(out) as Issue[]).map(({ number, title, url }) => ({ number, title, url }));
    },

    async openPullRequests() {
      const fields = 'number,title,url,headRefName,headRefOid,isCrossRepository,files,closingIssuesReferences';
      const out = await mustRun(run, gh, ['pr', 'list', '-R', repo, '--state', 'open', '--limit', LIMIT, '--json', fields]);
      type Raw = Omit<PullRequest, 'files' | 'closesIssues'> & {
        files: { path: string }[] | null;
        closingIssuesReferences: { number: number }[] | null;
      };
      return (JSON.parse(out) as Raw[]).map((pr) => ({
        number: pr.number,
        title: pr.title,
        url: pr.url,
        headRefName: pr.headRefName,
        headRefOid: pr.headRefOid,
        isCrossRepository: pr.isCrossRepository,
        files: (pr.files ?? []).map((f) => f.path),
        closesIssues: (pr.closingIssuesReferences ?? []).map((i) => i.number),
      }));
    },

    async commitStatuses(sha) {
      const out = await mustRun(run, gh, ['api', `repos/${repo}/commits/${sha}/status`]);
      type Raw = { statuses: { context: string; state: CommitStatus['state']; description: string | null; target_url: string | null }[] };
      return (JSON.parse(out) as Raw).statuses.map((s) => ({
        context: s.context,
        state: s.state,
        description: s.description,
        targetUrl: s.target_url,
      }));
    },
  };
}

/**
 * Creates or updates `label` in `repo` (`gh label create --force`), once: the marker
 * keeps the tick from asking GitHub on every pass. Needs issues: write.
 */
export async function ensureLabel(
  run: CommandRunner,
  gh: string,
  repo: string,
  label: string,
  marker: { has(): Promise<boolean>; set(): Promise<void> },
): Promise<boolean> {
  if (await marker.has()) return false;
  await mustRun(run, gh, ['label', 'create', label, '-R', repo, '--force', '--color', '5319e7', '--description', 'Opened by the Hey Bible World runner']);
  await marker.set();
  return true;
}
