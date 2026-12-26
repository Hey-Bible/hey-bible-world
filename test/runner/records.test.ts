import { appendFile, readFile } from 'node:fs/promises';
import { join } from 'node:path';
import { describe, expect, it } from 'bun:test';
import { formatRuns } from '../../src/runner/format.js';
import { resetEvent, RunLog, totals } from '../../src/runner/records.js';
import type { RunFinished, RunStarted, RunStatus } from '../../src/runner/types.js';
import { tempDir } from './fakes.js';

const started = (runId: string, jobKey: string, startedAt: string): RunStarted => ({
  event: 'started',
  runId,
  jobType: 'issue',
  jobKey,
  title: jobKey,
  branch: 'agent/x',
  startedAt,
  logPath: `/logs/${runId}.jsonl`,
  worktree: `/wt/${runId}`,
});

const finished = (runId: string, jobKey: string, status: RunStatus, costUsd: number): RunFinished => ({
  event: 'finished',
  runId,
  jobType: 'issue',
  jobKey,
  startedAt: '2026-12-13T03:00:00.000Z',
  endedAt: '2026-12-13T03:10:00.000Z',
  durationMs: 600_000,
  status,
  exitCode: status === 'succeeded' ? 0 : 1,
  signal: null,
  model: 'claude-opus-5-5',
  models: ['claude-opus-5-5'],
  sessionId: 's',
  numTurns: 3,
  tokens: { input: 100, output: 50, cacheCreation: 10, cacheRead: 1000 },
  costUsd,
  logPath: `/logs/${runId}.jsonl`,
  stderrPath: `/logs/${runId}.stderr.log`,
  pullRequestUrl: null,
  error: null,
});

describe('RunLog', () => {
  it('appends one JSON line per event and reads them back as runs, newest first', async () => {
    const log = new RunLog(join(await tempDir(), 'state', 'runs.jsonl'));
    await log.append(started('r1', 'issue:1', '2026-12-13T01:00:00.000Z'));
    await log.append(started('r2', 'issue:2', '2026-12-13T02:00:00.000Z'));
    await log.append(finished('r1', 'issue:1', 'succeeded', 1.25));

    const lines = (await readFile(log.path, 'utf8')).trim().split('\n');
    expect(lines.map((l) => JSON.parse(l).event)).toEqual(['started', 'started', 'finished']);

    const runs = await log.runs();
    expect(runs.map((r) => [r.runId, r.finished?.status ?? null])).toEqual([
      ['r2', null],
      ['r1', 'succeeded'],
    ]);
    expect(totals(runs)).toEqual({
      runs: 2,
      finished: 1,
      succeeded: 1,
      costUsd: 1.25,
      tokens: { input: 100, output: 50, cacheCreation: 10, cacheRead: 1000 },
    });
    expect(formatRuns(runs)).toContain('2 run(s), 1 succeeded, $1.25 total');
  });

  it('skips a line cut short by a crash', async () => {
    const log = new RunLog(join(await tempDir(), 'runs.jsonl'));
    await log.append(started('r1', 'issue:1', '2026-12-13T01:00:00.000Z'));
    await appendFile(log.path, '{"event":"finished","runId":"r1"');
    expect(await log.runs()).toHaveLength(1);
  });

  it('counts unsuccessful attempts per job, and forgets them after a reset', async () => {
    const log = new RunLog(join(await tempDir(), 'runs.jsonl'));
    expect(await log.history('issue:1')).toEqual({ succeeded: false, unsuccessful: 0 });
    await log.append(started('r1', 'issue:1', '2026-12-13T01:00:00.000Z'));
    await log.append(finished('r1', 'issue:1', 'failed', 0.5));
    await log.append(started('r2', 'issue:1', '2026-12-13T02:00:00.000Z')); // never finished: a crash
    await log.append(started('r3', 'issue:2', '2026-12-13T02:00:00.000Z'));
    await log.append(finished('r3', 'issue:2', 'succeeded', 0.5));
    expect(await log.history('issue:1')).toEqual({ succeeded: false, unsuccessful: 2 });
    expect(await log.history('issue:2')).toEqual({ succeeded: true, unsuccessful: 0 });

    await log.append(resetEvent('issue:1', new Date()));
    expect(await log.history('issue:1')).toEqual({ succeeded: false, unsuccessful: 0 });
  });
});
