import { REPO_NAME } from '../github-app.js';
import type { GitHub, Issue } from '../github.js';
import type { Job } from '../types.js';
import { issueBranch, type SourceContext } from './source.js';

/** `repo:hey-bible-web` on an issue lets its run write to that repository too. */
const REPO_LABEL = 'repo:';

/**
 * The other repositories an issue's labels allow. The runner's app can edit labels, so a
 * label counts only when a person with write access added it. Otherwise a run could widen
 * the next run's access.
 */
async function extraRepos(issue: Issue, github: GitHub, ownRepo: string): Promise<string[]> {
  const repos = [];
  for (const label of issue.labels) {
    const name = label.startsWith(REPO_LABEL) ? label.slice(REPO_LABEL.length).trim() : '';
    if (!REPO_NAME.test(name) || name === ownRepo) continue;
    const by = await github.labeledBy(issue.number, label);
    if (by && !by.isBot && (await github.canWrite(by.login))) repos.push(name);
  }
  return repos.sort();
}

/** Open issues with the runner's label that no open pull request is already handling. */
export async function issueJobs({ config, github, pulls }: SourceContext): Promise<Job[]> {
  const handled = new Set(pulls.flatMap((pr) => pr.closesIssues));
  const branches = new Set(pulls.map((pr) => pr.headRefName));
  const [owner, ownRepo] = config.repo.split('/') as [string, string];

  const open = (await github.openIssuesWithLabel(config.issueLabel))
    .filter((issue) => !handled.has(issue.number) && !branches.has(issueBranch(issue.number)))
    .sort((a, b) => a.number - b.number);
  const jobs: Job[] = [];
  for (const issue of open) {
    const extra = await extraRepos(issue, github, ownRepo);
    jobs.push({
      type: 'issue',
      key: `issue:${issue.number}`,
      title: `#${issue.number} ${issue.title}`,
      branch: issueBranch(issue.number),
      ...(extra.length ? { extraRepos: extra } : {}),
      vars: {
        issueNumber: String(issue.number),
        issueTitle: issue.title,
        issueUrl: issue.url,
        extraRepos: extra.length ? extra.map((name) => `${owner}/${name}`).join(', ') : 'none',
      },
    });
  }
  return jobs;
}
