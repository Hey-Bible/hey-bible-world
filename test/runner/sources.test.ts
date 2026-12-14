import { readFile } from 'node:fs/promises';
import { describe, expect, it } from 'vitest';
import type { CommandRunner } from '../../src/runner/exec.js';
import { withEnv } from '../../src/runner/exec.js';
import { ensureLabel, ghGitHub } from '../../src/runner/github.js';
import { issueSource } from '../../src/runner/sources/issues.js';
import { renderSource } from '../../src/runner/sources/renders.js';
import { dataPath, parseQueue, researchSource } from '../../src/runner/sources/research.js';
import { reviewSource } from '../../src/runner/sources/review.js';
import { cachedGitHub } from '../../src/runner/sources/source.js';
import { fakeGitHub, fakeRepo, pr, testConfig } from './fakes.js';

const issue = (number: number, title = `Issue ${number}`) => ({ number, title, url: `https://github.com/Hey-Bible/hey-bible-world/issues/${number}` });

describe('issue source', () => {
  it('returns open agent issues in number order, skipping ones an open pull request handles', async () => {
    const config = await testConfig();
    const github = fakeGitHub({
      issues: [issue(9), issue(3), issue(4), issue(5)],
      pulls: [pr({ number: 20, closesIssues: [4] }), pr({ number: 21, headRefName: 'agent/issue-5' })],
    });
    const jobs = await issueSource.discover({ config, github, repo: fakeRepo() });
    expect(github.calls).toContain('issues:agent');
    expect(jobs).toEqual([
      {
        type: 'issue',
        key: 'issue:3',
        title: '#3 Issue 3',
        branch: 'agent/issue-3',
        vars: { issueNumber: '3', issueTitle: 'Issue 3', issueUrl: 'https://github.com/Hey-Bible/hey-bible-world/issues/3' },
      },
      expect.objectContaining({ key: 'issue:9', branch: 'agent/issue-9' }),
    ]);
  });
});

describe('research source', () => {
  const queue = `
- id: place.nazareth
  name: Nazareth
- id: person.mary
  name: Mary
  notes: Mother of Jesus.
- id: person.joseph
  name: Joseph
- id: event.visitation
  name: The visitation
`;

  it('returns queue entries with no data file and no open pull request, in queue order', async () => {
    const config = await testConfig();
    const repo = fakeRepo({ 'research/queue.yaml': queue, 'data/places/nazareth.yaml': 'id: place.nazareth' });
    const github = fakeGitHub({ pulls: [pr({ number: 30, files: ['data/people/joseph.yaml'] })] });
    const jobs = await researchSource.discover({ config, github, repo });
    expect(jobs.map((j) => j.key)).toEqual(['research:person.mary', 'research:event.visitation']);
    expect(jobs[0]).toEqual({
      type: 'research',
      key: 'research:person.mary',
      title: 'Research Mary (person.mary)',
      branch: 'agent/research-person-mary',
      vars: { entityId: 'person.mary', entityName: 'Mary', entityPath: 'data/people/mary.yaml', entityNotes: 'Mother of Jesus.' },
    });
    expect(jobs[1]!.vars.entityNotes).toBe('None.');
  });

  it('skips an entity whose research branch already has an open pull request', async () => {
    const config = await testConfig();
    const repo = fakeRepo({ 'research/queue.yaml': queue });
    const github = fakeGitHub({ pulls: [pr({ number: 31, headRefName: 'agent/research-place-nazareth' })] });
    const jobs = await researchSource.discover({ config, github, repo });
    expect(jobs[0]?.key).toBe('research:person.mary');
  });

  it('stops at the open research pull request limit', async () => {
    const config = await testConfig({ maxOpenResearchPullRequests: 3 });
    const repo = fakeRepo({ 'research/queue.yaml': queue });
    const open = (n: number) => pr({ number: n, headRefName: `agent/research-x-${n}` });
    expect(await researchSource.discover({ config, github: fakeGitHub({ pulls: [open(1), open(2), open(3)] }), repo })).toEqual([]);
    const jobs = await researchSource.discover({ config, github: fakeGitHub({ pulls: [open(1)] }), repo });
    expect(jobs.map((j) => j.key)).toEqual(['research:place.nazareth', 'research:person.mary']);
  });

  it('returns nothing when the default branch has no queue yet', async () => {
    const config = await testConfig();
    expect(await researchSource.discover({ config, github: fakeGitHub(), repo: fakeRepo() })).toEqual([]);
  });

  it('maps ids to data paths and rejects a malformed queue', () => {
    expect(dataPath('person.herod-the-great')).toBe('data/people/herod-the-great.yaml');
    expect(dataPath('period.reign-of-herod')).toBe('data/periods/reign-of-herod.yaml');
    expect(() => parseQueue('id: person.mary')).toThrow('must be a YAML list');
    expect(() => parseQueue('- { id: Mary, name: Mary }')).toThrow('needs an id');
    expect(() => parseQueue('- { id: person.mary }')).toThrow('needs a name');
    expect(() => parseQueue('- { id: person.mary, name: Mary }\n- { id: person.mary, name: Mary }')).toThrow('twice');
  });

  it('accepts the real research queue, which seeds the Nativity entities from #8', async () => {
    const entries = parseQueue(await readFile(new URL('../../research/queue.yaml', import.meta.url), 'utf8'));
    const ids = entries.map((e) => e.id);
    expect(ids).toContain('person.mary');
    expect(ids).toContain('place.bethlehem-judah');
    expect(ids).toContain('event.massacre-of-the-innocents');
    // Events refer to people and places, so they come last.
    const firstEvent = ids.findIndex((id) => id.startsWith('event.'));
    expect(ids.slice(firstEvent).every((id) => id.startsWith('event.'))).toBe(true);
  });
});

describe('review source', () => {
  const sha = (n: number) => `${n}`.padStart(40, 'f');
  const rejected = { context: 'automate-it/review', state: 'failure' as const, description: 'Rejected: cite Luke 2:2', targetUrl: 'https://example.test/review/1' };

  it('returns agent pull requests whose head commit the reviewer rejected, keyed by head SHA', async () => {
    const config = await testConfig();
    const github = fakeGitHub({
      pulls: [
        pr({ number: 40, headRefName: 'agent/research-person-quirinius', headRefOid: sha(40) }),
        pr({ number: 41, headRefName: 'agent/issue-7', headRefOid: sha(41) }),
        pr({ number: 42, headRefName: 'agent/issue-8', headRefOid: sha(42) }),
        pr({ number: 43, headRefName: 'bobby/manual-fix', headRefOid: sha(43) }),
        pr({ number: 44, headRefName: 'agent/issue-9', headRefOid: sha(44), isCrossRepository: true }),
      ],
      statuses: {
        [sha(40)]: [{ context: 'ci', state: 'success', description: null, targetUrl: null }, rejected],
        [sha(41)]: [{ ...rejected, state: 'success' }],
        [sha(43)]: [rejected],
        [sha(44)]: [rejected],
      },
    });
    const jobs = await reviewSource.discover({ config, github, repo: fakeRepo() });
    expect(jobs).toEqual([
      {
        type: 'revise',
        key: `revise:40@${sha(40)}`,
        title: 'Revise #40 PR 40',
        branch: 'agent/research-person-quirinius',
        vars: {
          prNumber: '40',
          prTitle: 'PR 40',
          prUrl: 'https://github.com/Hey-Bible/hey-bible-world/pull/40',
          headSha: sha(40),
          reviewContext: 'automate-it/review',
          reviewDescription: 'Rejected: cite Luke 2:2',
          reviewUrl: 'https://example.test/review/1',
        },
      },
    ]);
    // Statuses are only fetched for same-repo pull requests on agent branches.
    expect(github.calls.filter((c) => c.startsWith('status:'))).toEqual([`status:${sha(40)}`, `status:${sha(41)}`, `status:${sha(42)}`]);
  });

  it('revises every branch when the prefix is empty', async () => {
    const config = await testConfig({ reviseBranchPrefix: '' });
    const github = fakeGitHub({ pulls: [pr({ number: 43, headRefName: 'bobby/manual-fix', headRefOid: sha(43) })], statuses: { [sha(43)]: [rejected] } });
    expect((await reviewSource.discover({ config, github, repo: fakeRepo() })).map((j) => j.key)).toEqual([`revise:43@${sha(43)}`]);
  });
});

describe('render source', () => {
  it('has no jobs until scene specs exist (#13)', async () => {
    expect(await renderSource.discover({ config: await testConfig(), github: fakeGitHub(), repo: fakeRepo() })).toEqual([]);
  });
});

describe('cachedGitHub', () => {
  it('lists open pull requests once per tick', async () => {
    const github = fakeGitHub();
    const cached = cachedGitHub(github);
    await Promise.all([cached.openPullRequests(), cached.openPullRequests()]);
    expect(github.calls).toEqual(['pulls']);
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

  it('parses gh issue, pr and status output', async () => {
    const { run, calls } = fakeGh({
      issue: [{ number: 3, title: 'Runner', url: 'u3', extra: true }],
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
      api: { state: 'failure', statuses: [{ context: 'automate-it/review', state: 'failure', description: 'no', target_url: 't' }] },
    });
    const gh = ghGitHub('Hey-Bible/hey-bible-world', run);
    expect(await gh.openIssuesWithLabel('agent')).toEqual([{ number: 3, title: 'Runner', url: 'u3' }]);
    expect(await gh.openPullRequests()).toEqual([
      { number: 16, title: 'Scaffold', url: 'u16', headRefName: 'feat/scaffold', headRefOid: 'abc', isCrossRepository: false, files: ['a.ts'], closesIssues: [2] },
    ]);
    expect(await gh.commitStatuses('abc')).toEqual([{ context: 'automate-it/review', state: 'failure', description: 'no', targetUrl: 't' }]);
    expect(calls[0]).toEqual(['gh', 'issue', 'list', '-R', 'Hey-Bible/hey-bible-world', '--state', 'open', '--label', 'agent', '--limit', '200', '--json', 'number,title,url']);
    expect(calls[2]).toEqual(['gh', 'api', 'repos/Hey-Bible/hey-bible-world/commits/abc/status']);
  });

  it('throws with gh stderr when gh fails', async () => {
    const gh = ghGitHub('o/r', fakeGh({}).run);
    await expect(gh.openPullRequests()).rejects.toThrow('boom');
  });
});

describe('ensureLabel', () => {
  it('creates the runner label once, then trusts the marker', async () => {
    const calls: string[][] = [];
    const run: CommandRunner = async (cmd, args) => {
      calls.push([cmd, ...args]);
      return { code: 0, stdout: '', stderr: '' };
    };
    let marked = false;
    const marker = { has: async () => marked, set: async () => void (marked = true) };
    expect(await ensureLabel(run, 'gh', 'Hey-Bible/hey-bible-world', 'agent:runner', marker)).toBe(true);
    expect(await ensureLabel(run, 'gh', 'Hey-Bible/hey-bible-world', 'agent:runner', marker)).toBe(false);
    expect(calls).toHaveLength(1);
    expect(calls[0]!.slice(0, 6)).toEqual(['gh', 'label', 'create', 'agent:runner', '-R', 'Hey-Bible/hey-bible-world']);
    expect(calls[0]).toContain('--force');
  });

  it('does not set the marker when creating fails', async () => {
    const run: CommandRunner = async () => ({ code: 1, stdout: '', stderr: 'HTTP 403: Resource not accessible by integration' });
    let marked = false;
    const marker = { has: async () => marked, set: async () => void (marked = true) };
    await expect(ensureLabel(run, 'gh', 'o/r', 'agent:runner', marker)).rejects.toThrow('HTTP 403');
    expect(marked).toBe(false);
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
