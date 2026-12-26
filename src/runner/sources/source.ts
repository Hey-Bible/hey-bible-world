import type { RunnerConfig } from '../config.js';
import type { GitHub, PullRequest } from '../github.js';

export interface SourceContext {
  config: RunnerConfig;
  github: GitHub;
  /** Every open pull request, listed once for all sources. */
  pulls: PullRequest[];
}

export const issueBranch = (issue: number) => `agent/issue-${issue}`;
