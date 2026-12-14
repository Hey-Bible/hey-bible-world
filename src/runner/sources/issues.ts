import { issueBranch, type JobSource } from './source.js';

/** Open issues with the runner's label that no open pull request is already handling. */
export const issueSource: JobSource = {
  type: 'issue',
  async discover({ config, github }) {
    const [issues, pulls] = await Promise.all([github.openIssuesWithLabel(config.issueLabel), github.openPullRequests()]);
    const handled = new Set<number>();
    const branches = new Set(pulls.map((pr) => pr.headRefName));
    for (const pr of pulls) for (const n of pr.closesIssues) handled.add(n);

    return issues
      .filter((issue) => !handled.has(issue.number) && !branches.has(issueBranch(issue.number)))
      .sort((a, b) => a.number - b.number)
      .map((issue) => ({
        type: 'issue' as const,
        key: `issue:${issue.number}`,
        title: `#${issue.number} ${issue.title}`,
        branch: issueBranch(issue.number),
        vars: {
          issueNumber: String(issue.number),
          issueTitle: issue.title,
          issueUrl: issue.url,
        },
      }));
  },
};
