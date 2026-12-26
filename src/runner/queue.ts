import { PgBoss, type ConstructorOptions, type JobWithMetadata, type Queue } from 'pg-boss';
import type { Job } from './types.js';

/**
 * The runner's queues, kept by pg-boss (https://pgboss.io) in Postgres.
 *
 * - `tasks`: issues to resolve and pull requests to revise.
 * - `research`: entities to research, one pull request each.
 * - `merged`: no worker. One job per research entity, completed once its data file is on main.
 *   Research that needs the entity depends on it, so pg-boss holds that research back until then.
 * - `sync`: asks the runner to look at GitHub for new work.
 * - `backup`: copies the database to this Mac.
 */
export const TASKS = 'tasks';
export const RESEARCH = 'research';
export const MERGED = 'merged';
export const SYNC = 'sync';
export const BACKUP = 'backup';
/** The queues whose jobs start an agent. `pause` stops these. */
export const AGENT_QUEUES = [TASKS, RESEARCH] as const;

const YEAR_SECONDS = 365 * 24 * 60 * 60;
/** pg-boss deletes a job that has waited this long. An event can wait months for its people and places. */
const KEEP_WAITING = { retentionSeconds: YEAR_SECONDS };
/** 0 keeps finished jobs forever. They are the history, and they stop the same work being added twice. */
const KEEP_FINISHED = { deleteAfterSeconds: 0 };

/** How often a worker reports that it is alive. A cancelled job's agent is stopped at the next report. */
export const HEARTBEAT_REFRESH_SECONDS = 30;

function agentQueue(runTimeoutMinutes: number): Omit<Queue, 'name'> {
  return {
    // One active job per singletonKey, which is the job's branch.
    policy: 'singleton',
    notify: true,
    // The runner stops a long run itself. This is the backstop if it does not.
    expireInSeconds: (runTimeoutMinutes + 10) * 60,
    heartbeatSeconds: 300,
    retryLimit: 1,
    // Long enough for a stopped agent to be gone before the retry starts on its branch.
    retryDelay: 120,
    ...KEEP_WAITING,
    ...KEEP_FINISHED,
  };
}

/** Connects to the queue. The caller stops it. */
export async function openQueue(options: ConstructorOptions): Promise<PgBoss> {
  const boss = new PgBoss({ application_name: 'hey-bible-world-runner', ...options });
  boss.on('error', (error) => console.error(`${new Date().toISOString()} Queue error: ${error.message}`));
  boss.on('warning', ({ message, data }) => console.error(`${new Date().toISOString()} Queue warning: ${message} ${JSON.stringify(data)}`));
  await boss.start();
  return boss;
}

/** Creates the queues, or brings existing ones up to date. */
export async function defineQueues(boss: PgBoss, runTimeoutMinutes: number): Promise<void> {
  const queues: Record<string, Omit<Queue, 'name'>> = {
    [TASKS]: agentQueue(runTimeoutMinutes),
    [RESEARCH]: agentQueue(runTimeoutMinutes),
    [MERGED]: { ...KEEP_WAITING, ...KEEP_FINISHED },
    // At most one waiting: a burst of events needs one look at GitHub.
    [SYNC]: { policy: 'short', notify: true, retryLimit: 3, retryBackoff: true, expireInSeconds: 600 },
    [BACKUP]: { policy: 'short', retryLimit: 5, retryBackoff: true, expireInSeconds: 1800 },
  };
  for (const [name, options] of Object.entries(queues)) {
    await boss.createQueue(name, options);
    const { policy: _, ...changeable } = options;
    await boss.updateQueue(name, changeable);
  }
}

const NAMESPACE = 'b2f7c3a0-52d4-4c0b-9d55-5e0d2c6f4a11';

/** A job's id, made from its key. Adding the same work twice gives the same id, and pg-boss keeps only the first. */
export const jobId = (key: string): string => Bun.randomUUIDv5(key, NAMESPACE);

/** Adds a task unless it was ever added before. True if it is new. */
export async function addTask(boss: PgBoss, job: Job): Promise<boolean> {
  // A requested change goes ahead of new work.
  const priority = job.type === 'revise' ? 10 : 0;
  return (await boss.send(TASKS, job, { id: jobId(job.key), singletonKey: job.branch, priority })) !== null;
}

const queueOf = (key: string) => (key.startsWith('research:') ? RESEARCH : TASKS);

/** Runs a job again: a failed or cancelled one gets another attempt, and a finished one gets a new copy. */
export async function runAgain(boss: PgBoss, key: string): Promise<void> {
  const queue = queueOf(key);
  const jobs = await boss.findJobs<Job>(queue, { where: { data: { key } } });
  const [latest] = jobs.sort((a, b) => b.createdOn.getTime() - a.createdOn.getTime());
  if (!latest) throw new Error(`No job ${key} in the ${queue} queue.`);
  if (latest.state === 'failed') {
    await boss.retry(queue, latest.id);
    return;
  }
  if (latest.state === 'cancelled') {
    await boss.resume(queue, latest.id);
    return;
  }
  if (latest.state !== 'completed') throw new Error(`${key} is already ${latest.blocked ? 'waiting for other work to merge' : latest.state === 'active' ? 'running' : 'queued'}.`);
  await boss.send(queue, latest.data, { singletonKey: latest.data.branch });
}

export const jobsInState = (boss: PgBoss, queue: string, state: JobWithMetadata['state']) =>
  boss.findJobs<Job>(queue, { where: { state }, orderBy: { createdOn: 'asc' } });
