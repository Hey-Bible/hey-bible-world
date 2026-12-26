import type { GitHub, Review } from '../github.js';
import type { JobSource } from './source.js';

/** Review states that replace a reviewer's earlier verdict. A plain comment does not. */
const VERDICTS = new Set<Review['state']>(['APPROVED', 'CHANGES_REQUESTED', 'DISMISSED']);

/** Each reviewer's latest verdict, if it is a request for changes, oldest first. */
export function outstandingRequests(reviews: Review[]): Review[] {
  const latest = new Map<string, Review>();
  for (const review of [...reviews].sort((a, b) => a.id - b.id)) {
    if (review.author && VERDICTS.has(review.state)) latest.set(review.author, review);
  }
  return [...latest.values()].filter((r) => r.state === 'CHANGES_REQUESTED').sort((a, b) => a.id - b.id);
}

/** The repository is public, so anyone can request changes. Only people who can push to it count. */
async function fromTrustedPeople(reviews: Review[], github: GitHub): Promise<Review[]> {
  const trusted = [];
  for (const review of reviews) {
    if (!review.authorIsBot && (await github.canWrite(review.author!))) trusted.push(review);
  }
  return trusted;
}

/**
 * Open pull requests whose head commit a person with write access requested changes on.
 * A request stays in force on GitHub after the agent pushes a fix, so only requests made
 * on the current head count. The key is the review's id: each request is revised once,
 * and a second request on the same commit is a new job.
 */
export const reviewSource: JobSource = {
  type: 'revise',
  async discover({ config, github }) {
    const pulls = (await github.openPullRequests())
      .filter((pr) => !pr.isCrossRepository && pr.headRefName.startsWith(config.reviseBranchPrefix))
      .sort((a, b) => a.number - b.number);
    const jobs = [];
    for (const pr of pulls) {
      const onHead = outstandingRequests(await github.reviews(pr.number)).filter((r) => r.commitSha === pr.headRefOid);
      const requests = await fromTrustedPeople(onHead, github);
      const newest = requests.at(-1);
      if (!newest) continue;
      jobs.push({
        type: 'revise' as const,
        key: `revise:${pr.number}@${newest.id}`,
        title: `Revise #${pr.number} ${pr.title}`,
        branch: pr.headRefName,
        vars: {
          prNumber: String(pr.number),
          prTitle: pr.title,
          prUrl: pr.url,
          headSha: pr.headRefOid,
          reviewers: requests.map((r) => r.author).join(', '),
          reviewIds: requests.map((r) => r.id).join(', '),
          reviewUrl: newest.url,
        },
      });
    }
    return jobs;
  },
};
