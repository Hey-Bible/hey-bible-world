import { describe, expect, it } from 'bun:test';
import { addTask, defineQueues, jobId, MERGED, RESEARCH, runAgain, SYNC, TASKS } from '../../src/runner/queue.js';
import type { Job } from '../../src/runner/types.js';
import { testQueue } from './fakes.js';

const task = (key: string, branch = `agent/${key.replace(':', '-')}`, type: Job['type'] = 'issue'): Job => ({ type, key, title: key, branch, vars: {} });

describe('the queue', () => {
  it('adds the same work once, even after it is done', async () => {
    await using queue = await testQueue();
    const { boss } = queue;
    expect(await addTask(boss, task('issue:1'))).toBe(true);
    expect(await addTask(boss, task('issue:1'))).toBe(false);
    const [job] = await boss.fetch(TASKS);
    await boss.complete(TASKS, job!.id);
    expect(await addTask(boss, task('issue:1'))).toBe(false);
  });

  it('takes requested changes first, and one job per branch at a time', async () => {
    await using queue = await testQueue();
    const { boss } = queue;
    await addTask(boss, task('issue:1', 'agent/x'));
    await addTask(boss, task('revise:5@7', 'agent/x', 'revise'));
    await addTask(boss, task('issue:2'));
    const next = async () => (await boss.fetch<Job>(TASKS))[0];
    const first = await next();
    expect(first!.data.key).toBe('revise:5@7');
    expect((await next())!.data.key).toBe('issue:2');
    expect(await next()).toBeUndefined(); // issue:1 shares a branch with the running revision.
    await boss.complete(TASKS, first!.id);
    expect((await next())!.data.key).toBe('issue:1');
  });

  it('keeps finished jobs forever and waiting ones for a year', async () => {
    await using queue = await testQueue();
    for (const name of [TASKS, RESEARCH, MERGED]) {
      expect(await queue.boss.getQueue(name)).toMatchObject({ deleteAfterSeconds: 0, retentionSeconds: 365 * 86400 });
    }
  });

  it('updates queues that already exist', async () => {
    await using queue = await testQueue();
    await defineQueues(queue.boss, 60);
    expect(await queue.boss.getQueue(TASKS)).toMatchObject({ expireInSeconds: 70 * 60, policy: 'singleton' });
  });

  it('holds one waiting look at GitHub, however many events ask for one', async () => {
    await using queue = await testQueue();
    const { boss } = queue;
    expect(await boss.send(SYNC)).not.toBeNull();
    expect(await boss.send(SYNC)).toBeNull();
    await boss.fetch(SYNC);
    // One that is already running may have missed the new event, so another may wait.
    expect(await boss.send(SYNC)).not.toBeNull();
  });
});

describe('runAgain', () => {
  it('retries a failed job and copies a finished one', async () => {
    await using queue = await testQueue();
    const { boss } = queue;
    await boss.send(TASKS, task('issue:1'), { id: jobId('issue:1'), retryLimit: 0 });
    await boss.fetch(TASKS);
    await expect(runAgain(boss, 'issue:1')).rejects.toThrow('already running');
    await boss.fail(TASKS, jobId('issue:1'));
    await runAgain(boss, 'issue:1');
    const [again] = await boss.fetch<Job>(TASKS);
    expect(again!.id).toBe(jobId('issue:1'));

    await boss.complete(TASKS, again!.id);
    await runAgain(boss, 'issue:1');
    const [copy] = await boss.fetch<Job>(TASKS);
    expect(copy!.data).toEqual(again!.data);
    expect(copy!.id).not.toBe(again!.id);
  });

  it('resumes a cancelled job and says so when there is no such job', async () => {
    await using queue = await testQueue();
    const { boss } = queue;
    await addTask(boss, task('issue:1'));
    await boss.cancel(TASKS, jobId('issue:1'));
    await runAgain(boss, 'issue:1');
    expect(await boss.fetch(TASKS)).toHaveLength(1);
    await expect(runAgain(boss, 'issue:9')).rejects.toThrow('No job issue:9');
  });
});
