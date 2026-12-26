import type { PgBoss } from 'pg-boss';
import type { Claim } from './job.js';
import { AGENT_QUEUES, BACKUP, HEARTBEAT_REFRESH_SECONDS, SYNC } from './queue.js';
import type { SyncResult } from './sync.js';
import type { Job, RunFinished } from './types.js';

export interface ServiceDeps {
  boss: PgBoss;
  run(job: Job, claim: Claim): Promise<RunFinished>;
  sync(): Promise<SyncResult>;
  /** Copies the database to a file and returns its path. */
  backUp(): Promise<string>;
  log(message: string): void;
}

/**
 * Starts working the queues. `tasks` and `research` get one agent each, so research never holds
 * up a fix and at most two agents run at once.
 */
export async function startService({ boss, run, sync, backUp, log }: ServiceDeps): Promise<void> {
  for (const queue of AGENT_QUEUES) {
    await boss.work<Job, unknown, { includeMetadata: true; heartbeatRefreshSeconds: number }>(
      queue,
      { includeMetadata: true, heartbeatRefreshSeconds: HEARTBEAT_REFRESH_SECONDS },
      async ([job]) => {
        const { id, data, retryCount, signal } = job!;
        log(`Starting ${data.key} on ${data.branch}`);
        const { runId, status, costUsd, pullRequestUrl, error } = await run(data, { jobId: id, attempt: retryCount + 1, signal });
        log(`${data.key}: ${status}, $${(costUsd ?? 0).toFixed(4)}${error ? `, ${error}` : ''}`);
        // Throwing is how a pg-boss job fails, which gives it its retry.
        if (status !== 'succeeded') throw new Error(`${status}: ${error} (run ${runId})`);
        return { runId, costUsd, pullRequestUrl };
      },
    );
  }

  await boss.work(SYNC, async () => {
    const { added, merged } = await sync();
    if (merged.length) log(`Now on main: ${merged.join(', ')}`);
    if (added.length) log(`Added: ${added.join('; ')}`);
  });
  // In case an event from GitHub was missed.
  await boss.schedule(SYNC, '0 * * * *');
  await boss.send(SYNC);

  await boss.work(BACKUP, async () => log(`Backed up the queue to ${await backUp()}`));
  // `once`: if the Mac was off at the time, back up when it is on again.
  await boss.schedule(BACKUP, '30 3 * * *', null, { missed: 'once' });
}
