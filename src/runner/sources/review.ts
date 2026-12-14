import type { JobSource } from './source.js';

/**
 * Open pull requests whose head commit a reviewer rejected: the review status
 * (`automate-it/review` by default) is `failure`. The key includes the head SHA,
 * so a rejected commit is revised once; a new push that is rejected again is a new job.
 */
export const reviewSource: JobSource = {
  type: 'revise',
  async discover({ config, github }) {
    const pulls = (await github.openPullRequests())
      .filter((pr) => !pr.isCrossRepository && pr.headRefName.startsWith(config.reviseBranchPrefix))
      .sort((a, b) => a.number - b.number);
    const jobs = [];
    for (const pr of pulls) {
      const statuses = await github.commitStatuses(pr.headRefOid);
      const review = statuses.find((s) => s.context === config.reviewStatusContext);
      if (review?.state !== 'failure') continue;
      jobs.push({
        type: 'revise' as const,
        key: `revise:${pr.number}@${pr.headRefOid}`,
        title: `Revise #${pr.number} ${pr.title}`,
        branch: pr.headRefName,
        vars: {
          prNumber: String(pr.number),
          prTitle: pr.title,
          prUrl: pr.url,
          headSha: pr.headRefOid,
          reviewContext: review.context,
          reviewDescription: review.description ?? '(none)',
          reviewUrl: review.targetUrl ?? '(none)',
        },
      });
    }
    return jobs;
  },
};
