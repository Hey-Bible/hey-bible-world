import type { RunnerConfig } from '../config.js';
import type { GitHub, PullRequest } from '../github.js';
import type { Repo } from '../repo.js';
import type { Job, JobType } from '../types.js';

export interface SourceContext {
  config: RunnerConfig;
  github: GitHub;
  repo: Repo;
}

/** Finds jobs of one type. Sources only read; they never claim or start anything. */
export interface JobSource {
  type: JobType;
  discover(context: SourceContext): Promise<Job[]>;
}

/** Wraps a GitHub client so each tick lists open pull requests once, however many sources ask. */
export function cachedGitHub(github: GitHub): GitHub {
  let pulls: Promise<PullRequest[]> | null = null;
  return {
    openIssuesWithLabel: (label) => github.openIssuesWithLabel(label),
    openPullRequests: () => (pulls ??= github.openPullRequests()),
    reviews: (pullNumber) => github.reviews(pullNumber),
    labeledBy: (issueNumber, label) => github.labeledBy(issueNumber, label),
    canWrite: (login) => github.canWrite(login),
  };
}

export const issueBranch = (issue: number) => `agent/issue-${issue}`;
export const researchBranch = (entityId: string) => `agent/research-${entityId.replace('.', '-')}`;
