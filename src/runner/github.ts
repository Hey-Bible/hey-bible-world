import { mustRun, type CommandRunner } from './exec.js';

export interface Issue {
  number: number;
  title: string;
  url: string;
  labels: string[];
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

export interface Review {
  id: number;
  /** Null when the account has been deleted. */
  author: string | null;
  authorIsBot: boolean;
  state: 'APPROVED' | 'CHANGES_REQUESTED' | 'COMMENTED' | 'DISMISSED' | 'PENDING';
  /** The commit the review was made on. */
  commitSha: string | null;
  url: string;
}

/** The GitHub reads the job sources need. */
export interface GitHub {
  openIssuesWithLabel(label: string): Promise<Issue[]>;
  openPullRequests(): Promise<PullRequest[]>;
  /** Every review on a pull request. */
  reviews(pullNumber: number): Promise<Review[]>;
  /** Who most recently added `label` to an issue. Null when the account has been deleted or nobody did. */
  labeledBy(issueNumber: number, label: string): Promise<{ login: string; isBot: boolean } | null>;
  /** Whether a person can push to the repository. */
  canWrite(login: string): Promise<boolean>;
}

const LIMIT = '200';

/** Reads GitHub through the `gh` CLI, which handles auth. */
export function ghGitHub(repo: string, run: CommandRunner, gh = 'gh'): GitHub {
  return {
    async openIssuesWithLabel(label) {
      const out = await mustRun(run, gh, ['issue', 'list', '-R', repo, '--state', 'open', '--label', label, '--limit', LIMIT, '--json', 'number,title,url,labels']);
      type Raw = Omit<Issue, 'labels'> & { labels: { name: string }[] };
      return (JSON.parse(out) as Raw[]).map(({ number, title, url, labels }) => ({ number, title, url, labels: labels.map((l) => l.name) }));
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

    async reviews(pullNumber) {
      const out = await mustRun(run, gh, ['api', '--paginate', '--slurp', `repos/${repo}/pulls/${pullNumber}/reviews?per_page=100`]);
      type Raw = { id: number; user: { login: string; type: string } | null; state: Review['state']; commit_id: string | null; html_url: string };
      return (JSON.parse(out) as Raw[][]).flat().map((r) => ({
        id: r.id,
        author: r.user?.login ?? null,
        authorIsBot: r.user?.type === 'Bot',
        state: r.state,
        commitSha: r.commit_id,
        url: r.html_url,
      }));
    },

    async labeledBy(issueNumber, label) {
      const out = await mustRun(run, gh, ['api', '--paginate', '--slurp', `repos/${repo}/issues/${issueNumber}/events?per_page=100`]);
      type Raw = { id: number; event: string; label?: { name: string }; actor: { login: string; type: string } | null };
      const added = (JSON.parse(out) as Raw[][])
        .flat()
        .filter((e) => e.event === 'labeled' && e.label?.name === label)
        .sort((a, b) => a.id - b.id)
        .at(-1);
      return added?.actor ? { login: added.actor.login, isBot: added.actor.type === 'Bot' } : null;
    },

    // Not the review's author_association: that hides private organization members from an app.
    async canWrite(login) {
      const out = await mustRun(run, gh, ['api', `repos/${repo}/collaborators/${encodeURIComponent(login)}/permission`]);
      return ['admin', 'write'].includes((JSON.parse(out) as { permission: string }).permission);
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
