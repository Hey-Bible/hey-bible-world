import { copyFile, writeFile } from 'node:fs/promises';
import { describe, expect, it } from 'bun:test';
import { runJob, type AgentExecutor } from '../../src/runner/job.js';
import { formatRuns } from '../../src/runner/format.js';
import { addTask, BACKUP, jobId, RESEARCH, SYNC, TASKS } from '../../src/runner/queue.js';
import { RunStore, totals } from '../../src/runner/records.js';
import { seedResearch } from '../../src/runner/research.js';
import { startService } from '../../src/runner/service.js';
import { sync } from '../../src/runner/sync.js';
import { fakeGitHub, fakeRepo, testConfig, testQueue, type TestQueue } from './fakes.js';

const FIXTURE = new URL('./fixtures/claude-stream.jsonl', import.meta.url);

/** The whole runner with the real queue. Only GitHub, git and the agent are stand-ins. */
async function start({ boss }: TestQueue, executor: AgentExecutor, github = fakeGitHub()) {
  const config = await testConfig();
  const repo = fakeRepo();
  const runs = new RunStore(boss.getDb());
  const log: string[] = [];
  await startService({
    boss,
    log: (message) => log.push(message),
    run: (job, claim) => runJob({ config, repo, runs, executor }, job, claim),
    sync: () => sync({ config, boss, github, repo }),
    backUp: async () => '/backups/today.dump',
  });
  return { repo, runs, log };
}

const succeed: AgentExecutor = async (request) => {
  await copyFile(FIXTURE, request.transcriptPath);
  return { exitCode: 0, signal: null, timedOut: false };
};

const issue = { number: 3, title: 'Fix the map', url: 'https://example.test/3', labels: ['agent'] };

describe('the runner', () => {
  it('finds a labeled issue when it starts, runs an agent for it and records the cost', async () => {
    await using queue = await testQueue();
    const { boss, until } = queue;
    const { runs, log } = await start(queue, succeed, fakeGitHub({ issues: [issue] }));
    const job = await until('the job to finish', async () => {
      const found = await boss.getJobById(TASKS, jobId('issue:3'));
      return found?.state === 'completed' ? found : null;
    });
    const [run] = await runs.list();
    expect(job.output).toEqual({ runId: run!.id, costUsd: 1.8734215, pullRequestUrl: 'https://github.com/Hey-Bible/hey-bible-world/pull/42' });
    expect(run).toMatchObject({ jobKey: 'issue:3', jobType: 'issue', attempt: 1, status: 'succeeded', model: 'claude-opus-5-5', tokens: { input: 10324, output: 15575, cacheCreation: 84211, cacheRead: 1650320 }, error: null });
    expect(run!.costUsd).toBeCloseTo(1.873422, 6);
    expect(run!.endedAt).toBeInstanceOf(Date);
    expect(totals([run!])).toMatchObject({ runs: 1, succeeded: 1 });
    expect(formatRuns([run!])).toContain('in 10.3k out 15.6k');
    expect(log).toContain('Added: #3 Fix the map');
  }, 20_000);

  it('gives a failed job its retry, with the reason on the job', async () => {
    await using queue = await testQueue();
    const { boss, until } = queue;
    const { runs } = await start(queue, async (request) => {
      await writeFile(request.transcriptPath, '');
      return { exitCode: 1, signal: null, timedOut: false };
    });
    await addTask(boss, { type: 'issue', key: 'issue:3', title: 't', branch: 'agent/issue-3', vars: { issueNumber: '3', issueTitle: 't', issueUrl: 'u', extraRepos: 'none' } });
    const job = await until('the first failure', async () => {
      const found = await boss.getJobById(TASKS, jobId('issue:3'));
      return found?.state === 'retry' ? found : null;
    });
    expect((job.output as { message: string }).message).toContain('failed: The transcript has no result message.');
    // Later, so the first agent is gone before the retry uses its branch.
    expect(job.startAfter.getTime()).toBeGreaterThan(Date.now() + 100_000);
    expect(await runs.list()).toMatchObject([{ status: 'failed', attempt: 1 }]);
  }, 20_000);

  it('starts no agent while paused, and picks up where it was on resume', async () => {
    await using queue = await testQueue();
    const { boss, until } = queue;
    await boss.pauseQueue(RESEARCH);
    const { runs } = await start(queue, succeed);
    await seedResearch(boss, [{ id: 'person.mary', name: 'Mary' }], 3, async () => false);
    await Bun.sleep(500);
    expect(await runs.list()).toEqual([]);
    await boss.resumeQueue(RESEARCH);
    expect(await until('the run', async () => (await runs.list())[0])).toMatchObject({ jobKey: 'research:person.mary' });
  }, 20_000);

  it('looks at GitHub every hour in case an event was missed', async () => {
    await using queue = await testQueue();
    await start(queue, succeed);
    expect(await queue.boss.getSchedule(SYNC)).toMatchObject({ cron: '0 * * * *' });
  });

  it('backs up every night', async () => {
    await using queue = await testQueue();
    const { log } = await start(queue, succeed);
    expect(await queue.boss.getSchedule(BACKUP)).toMatchObject({ cron: '30 3 * * *' });
    await queue.boss.send(BACKUP);
    await queue.until('the backup', async () => log.find((line) => line.includes('/backups/today.dump')));
  });
});
