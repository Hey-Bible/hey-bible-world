import { describe, expect, it } from 'bun:test';
import type { CommandRunner } from '../../src/runner/exec.js';
import type { PullRequest, Review } from '../../src/runner/github.js';
import { withEnv } from '../../src/runner/exec.js';
import { ensureLabel, ghGitHub } from '../../src/runner/github.js';
import { issueJobs } from '../../src/runner/sources/issues.js';
import { reviseJobs } from '../../src/runner/sources/review.js';
import { fakeGitHub, pr, testConfig } from './fakes.js';

const issue = (number: number, title = `Issue ${number}`, labels = ['agent']) => ({ number, title, labels, url: `https://github.com/Hey-Bible/hey-bible-world/issues/${number}` });

describe('issueJobs', () => {
  it('returns open agent issues in number order, skipping ones an open pull request handles', async () => {
    const config = await testConfig();
    const github = fakeGitHub({
      issues: [issue(9), issue(3), issue(4), issue(5)],
      pulls: [pr({ number: 20, closesIssues: [4] }), pr({ number: 21, headRefName: 'agent/issue-5' })],
    });
    const jobs = await issueJobs({ config, github, pulls: await github.openPullRequests() });
    expect(github.calls).toContain('issues:agent');
    expect(jobs).toEqual([
      {
        type: 'issue',
        key: 'issue:3',
        title: '#3 Issue 3',
        branch: 'agent/issue-3',
        vars: { issueNumber: '3', issueTitle: 'Issue 3', issueUrl: 'https://github.com/Hey-Bible/hey-bible-world/issues/3', extraRepos: 'none' },
      },
      expect.objectContaining({ key: 'issue:9', branch: 'agent/issue-9' }),
    ]);
  });
});

describe('issueJobs: other repositories', () => {
  const discover = async (labels: string[], labelers: Record<string, { login: string; isBot: boolean }>) => {
    const github = fakeGitHub({ issues: [issue(7, 'Fix the page', ['agent', ...labels])], labelers, writers: ['bobby', 'hey-bible-joseph[bot]'] });
    const [job] = await issueJobs({ config: await testConfig(), github, pulls: [] });
    return job!;
  };

  it('adds a repository when a person with write access added its label', async () => {
    const job = await discover(['repo:hey-bible-web'], { '7:repo:hey-bible-web': { login: 'bobby', isBot: false } });
    expect(job.extraRepos).toEqual(['hey-bible-web']);
    expect(job.vars.extraRepos).toBe('Hey-Bible/hey-bible-web');
  });

  it.each([
    ['a bot, even one that can write', { login: 'hey-bible-joseph[bot]', isBot: true }],
    ['someone without write access', { login: 'stranger', isBot: false }],
  ])('ignores a label added by %s', async (_, labeler) => {
    const job = await discover(['repo:hey-bible-web'], { '7:repo:hey-bible-web': labeler });
    expect(job.extraRepos).toBeUndefined();
    expect(job.vars.extraRepos).toBe('none');
  });

  it('ignores a label nobody is on record as adding, and names that are not repositories', async () => {
    expect((await discover(['repo:hey-bible-web'], {})).extraRepos).toBeUndefined();
    const by = { login: 'bobby', isBot: false };
    expect((await discover(['repo:../x', 'repo:', 'repo:hey-bible-world'], { '7:repo:../x': by, '7:repo:': by, '7:repo:hey-bible-world': by })).extraRepos).toBeUndefined();
  });
});

describe('labeledBy', () => {
  it('returns whoever added the label last, across pages', async () => {
    const event = (id: number, event: string, label: string, login: string, type = 'User') => ({ id, event, label: { name: label }, actor: { login, type } });
    const pages = [
      [event(1, 'labeled', 'repo:hey-bible-web', 'bobby'), event(2, 'unlabeled', 'repo:hey-bible-web', 'bobby')],
      [event(3, 'labeled', 'repo:hey-bible-web', 'hey-bible-joseph[bot]', 'Bot'), event(4, 'labeled', 'agent', 'bobby')],
    ];
    const run: CommandRunner = async () => ({ code: 0, stdout: JSON.stringify(pages), stderr: '' });
    const github = ghGitHub('Hey-Bible/hey-bible-world', run);
    expect(await github.labeledBy(7, 'repo:hey-bible-web')).toEqual({ login: 'hey-bible-joseph[bot]', isBot: true });
    expect(await github.labeledBy(7, 'repo:other')).toBeNull();
  });
});

describe('reviseJobs', () => {
  const head = 'f'.repeat(40);
  const old = 'e'.repeat(40);
  const review = (id: number, author: string | null, state: Review['state'], overrides: Partial<Review> = {}): Review => ({
    id,
    author,
    authorIsBot: false,
    state,
    commitSha: head,
    url: `https://example.test/review/${id}`,
    ...overrides,
  });
  const discover = async (reviews: Review[], overrides: Partial<PullRequest> = {}) => {
    const github = fakeGitHub({
      pulls: [pr({ number: 40, headRefName: 'agent/issue-7', headRefOid: head, ...overrides })],
      reviews: { 40: reviews },
      writers: ['bobby', 'ruth'],
    });
    return { github, jobs: await reviseJobs({ config: await testConfig(), github, pulls: await github.openPullRequests() }) };
  };

  it('returns an agent pull request with changes requested, keyed by review id', async () => {
    const { jobs } = await discover([review(7, 'bobby', 'CHANGES_REQUESTED')]);
    expect(jobs).toEqual([
      {
        type: 'revise',
        key: 'revise:40@7',
        title: 'Revise #40 PR 40',
        branch: 'agent/issue-7',
        vars: {
          prNumber: '40',
          prTitle: 'PR 40',
          prUrl: 'https://github.com/Hey-Bible/hey-bible-world/pull/40',
          headSha: head,
          reviewers: 'bobby',
          reviewIds: '7',
          reviewUrl: 'https://example.test/review/7',
        },
      },
    ]);
  });

  it('ignores reviewers without write access and bots', async () => {
    const { jobs } = await discover([
      review(7, 'stranger', 'CHANGES_REQUESTED'),
      review(8, 'bobby', 'CHANGES_REQUESTED', { authorIsBot: true }),
      review(9, null, 'CHANGES_REQUESTED'),
    ]);
    expect(jobs).toEqual([]);
  });

  it('names only the trusted reviewers in the job', async () => {
    const { jobs } = await discover([
      review(7, 'bobby', 'CHANGES_REQUESTED'),
      review(8, 'ruth', 'CHANGES_REQUESTED'),
      review(9, 'stranger', 'CHANGES_REQUESTED'),
    ]);
    expect(jobs[0]).toMatchObject({ key: 'revise:40@8', vars: { reviewers: 'bobby, ruth', reviewIds: '7, 8' } });
  });

  it.each(['APPROVED', 'DISMISSED'] as const)('does nothing once the same reviewer moves to %s', async (state) => {
    expect((await discover([review(7, 'bobby', 'CHANGES_REQUESTED'), review(8, 'bobby', state)])).jobs).toEqual([]);
  });

  it('keeps the request when the reviewer only comments afterward', async () => {
    const { jobs } = await discover([review(7, 'bobby', 'CHANGES_REQUESTED'), review(8, 'bobby', 'COMMENTED')]);
    expect(jobs.map((j) => j.key)).toEqual(['revise:40@7']);
  });

  it('does not revise again after a fix is pushed, until changes are requested on the new commit', async () => {
    const onOld = review(7, 'bobby', 'CHANGES_REQUESTED', { commitSha: old });
    expect((await discover([onOld])).jobs).toEqual([]);
    expect((await discover([onOld, review(8, 'bobby', 'CHANGES_REQUESTED')])).jobs.map((j) => j.key)).toEqual(['revise:40@8']);
  });

  it('makes a new job for a second request on the same commit', async () => {
    const { jobs } = await discover([review(7, 'bobby', 'CHANGES_REQUESTED'), review(8, 'bobby', 'CHANGES_REQUESTED')]);
    expect(jobs.map((j) => j.key)).toEqual(['revise:40@8']);
  });

  it("skips forks and people's own branches without reading their reviews", async () => {
    for (const overrides of [{ headRefName: 'bobby/manual-fix' }, { isCrossRepository: true }]) {
      const { jobs, github } = await discover([review(7, 'bobby', 'CHANGES_REQUESTED')], overrides);
      expect(jobs).toEqual([]);
      expect(github.calls).toEqual(['pulls']);
    }
  });

  it('revises every branch when the prefix is empty', async () => {
    const config = await testConfig({ reviseBranchPrefix: '' });
    const github = fakeGitHub({
      pulls: [pr({ number: 43, headRefName: 'bobby/manual-fix', headRefOid: head })],
      reviews: { 43: [review(7, 'ruth', 'CHANGES_REQUESTED')] },
      writers: ['ruth'],
    });
    expect((await reviseJobs({ config, github, pulls: await github.openPullRequests() })).map((j) => j.key)).toEqual(['revise:43@7']);
  });
});

describe('ghGitHub', () => {
  function fakeGh(outputs: Record<string, unknown>): { run: CommandRunner; calls: string[][] } {
    const calls: string[][] = [];
    const run: CommandRunner = async (cmd, args) => {
      calls.push([cmd, ...args]);
      const out = outputs[args[0] === 'api' ? 'api' : `${args[0]}`];
      return out === undefined ? { code: 1, stdout: '', stderr: 'boom' } : { code: 0, stdout: JSON.stringify(out), stderr: '' };
    };
    return { run, calls };
  }

  it('parses gh issue, pr and review output', async () => {
    const { run, calls } = fakeGh({
      issue: [{ number: 3, title: 'Runner', url: 'u3', labels: [{ name: 'agent', color: 'x' }], extra: true }],
      pr: [
        {
          number: 16,
          title: 'Scaffold',
          url: 'u16',
          headRefName: 'feat/scaffold',
          headRefOid: 'abc',
          isCrossRepository: false,
          files: [{ path: 'a.ts', additions: 1, deletions: 0 }],
          closingIssuesReferences: [{ number: 2, url: 'x' }],
        },
      ],
      api: [
        [{ id: 7, user: { login: 'bobby', type: 'User' }, state: 'CHANGES_REQUESTED', commit_id: 'abc', html_url: 'u7', body: 'x' }],
        [{ id: 8, user: null, state: 'COMMENTED', commit_id: null, html_url: 'u8' }],
      ],
    });
    const gh = ghGitHub('Hey-Bible/hey-bible-world', run);
    expect(await gh.openIssuesWithLabel('agent')).toEqual([{ number: 3, title: 'Runner', url: 'u3', labels: ['agent'] }]);
    expect(await gh.openPullRequests()).toEqual([
      { number: 16, title: 'Scaffold', url: 'u16', headRefName: 'feat/scaffold', headRefOid: 'abc', isCrossRepository: false, files: ['a.ts'], closesIssues: [2] },
    ]);
    expect(await gh.reviews(16)).toEqual([
      { id: 7, author: 'bobby', authorIsBot: false, state: 'CHANGES_REQUESTED', commitSha: 'abc', url: 'u7' },
      { id: 8, author: null, authorIsBot: false, state: 'COMMENTED', commitSha: null, url: 'u8' },
    ]);
    expect(calls[0]).toEqual(['gh', 'issue', 'list', '-R', 'Hey-Bible/hey-bible-world', '--state', 'open', '--label', 'agent', '--limit', '200', '--json', 'number,title,url,labels']);
    expect(calls[2]).toEqual(['gh', 'api', '--paginate', '--slurp', 'repos/Hey-Bible/hey-bible-world/pulls/16/reviews?per_page=100']);
  });

  it.each([['admin', true], ['write', true], ['read', false], ['none', false]])('reads %s permission as canWrite=%s', async (permission, expected) => {
    const { run, calls } = fakeGh({ api: { permission } });
    expect(await ghGitHub('o/r', run).canWrite('bobby')).toBe(expected);
    expect(calls[0]).toEqual(['gh', 'api', 'repos/o/r/collaborators/bobby/permission']);
  });

  it('throws with gh stderr when gh fails', async () => {
    const gh = ghGitHub('o/r', fakeGh({}).run);
    await expect(gh.openPullRequests()).rejects.toThrow('boom');
  });
});

describe('ensureLabel', () => {
  it('creates the runner label, or updates it if it exists', async () => {
    const calls: string[][] = [];
    const run: CommandRunner = async (cmd, args) => {
      calls.push([cmd, ...args]);
      return { code: 0, stdout: '', stderr: '' };
    };
    await ensureLabel(run, 'gh', 'Hey-Bible/hey-bible-world', 'agent:runner');
    expect(calls[0]!.slice(0, 7)).toEqual(['gh', 'label', 'create', 'agent:runner', '-R', 'Hey-Bible/hey-bible-world', '--force']);
  });

  it('fails when GitHub refuses', async () => {
    const run: CommandRunner = async () => ({ code: 1, stdout: '', stderr: 'HTTP 403: Resource not accessible by integration' });
    await expect(ensureLabel(run, 'gh', 'o/r', 'agent:runner')).rejects.toThrow('HTTP 403');
  });
});

describe('withEnv', () => {
  it('gives every command the environment unless the call sets its own', async () => {
    const seen: (NodeJS.ProcessEnv | undefined)[] = [];
    const run: CommandRunner = async (_cmd, _args, options) => {
      seen.push(options?.env);
      return { code: 0, stdout: '', stderr: '' };
    };
    const wrapped = withEnv(run, { GH_TOKEN: 't' });
    await wrapped('gh', []);
    await wrapped('gh', [], { env: { OTHER: '1' } });
    expect(seen).toEqual([{ GH_TOKEN: 't' }, { OTHER: '1' }]);
  });
});
