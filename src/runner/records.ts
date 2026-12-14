import { appendFile, mkdir, readFile } from 'node:fs/promises';
import { dirname } from 'node:path';
import type { JobReset, JobType, RunEvent, RunFinished, RunStarted, TokenUsage } from './types.js';

/**
 * The run history: one JSON object per line, appended and never rewritten.
 *
 * JSON Lines rather than node:sqlite because node:sqlite needs a flag on
 * Node 22.12 (the oldest version package.json allows) and prints an
 * experimental warning on later 22.x releases. Each line is a single small
 * append, so concurrent workers do not interleave.
 */
export class RunLog {
  constructor(readonly path: string) {}

  async append(event: RunEvent): Promise<void> {
    await mkdir(dirname(this.path), { recursive: true });
    await appendFile(this.path, `${JSON.stringify(event)}\n`);
  }

  async events(): Promise<RunEvent[]> {
    let text: string;
    try {
      text = await readFile(this.path, 'utf8');
    } catch (error) {
      if ((error as NodeJS.ErrnoException).code === 'ENOENT') return [];
      throw error;
    }
    const events: RunEvent[] = [];
    for (const line of text.split('\n')) {
      if (!line.trim()) continue;
      try {
        events.push(JSON.parse(line) as RunEvent);
      } catch {
        // A line cut short by a crash. Skip it rather than lose the rest of the history.
      }
    }
    return events;
  }

  /** Every run, newest first, with its start and (if it ended) its finish. */
  async runs(): Promise<RunSummary[]> {
    return summarizeRuns(await this.events());
  }

  /** What the dispatcher needs to decide whether to try a job again. */
  async history(key: string): Promise<JobHistory> {
    return jobHistory(await this.events(), key);
  }
}

export interface RunSummary {
  runId: string;
  jobType: JobType;
  jobKey: string;
  title: string;
  startedAt: string;
  logPath: string;
  finished: RunFinished | null;
}

export function summarizeRuns(events: RunEvent[]): RunSummary[] {
  const byId = new Map<string, RunSummary>();
  for (const event of events) {
    if (event.event === 'started') {
      byId.set(event.runId, {
        runId: event.runId,
        jobType: event.jobType,
        jobKey: event.jobKey,
        title: event.title,
        startedAt: event.startedAt,
        logPath: event.logPath,
        finished: null,
      });
    } else if (event.event === 'finished') {
      const run = byId.get(event.runId);
      if (run) run.finished = event;
    }
  }
  return [...byId.values()].sort((a, b) => b.startedAt.localeCompare(a.startedAt));
}

export interface JobHistory {
  /** Runs since the last reset that did not succeed, including runs that never recorded a finish. */
  unsuccessful: number;
  succeeded: boolean;
}

export function jobHistory(events: RunEvent[], key: string): JobHistory {
  let started: RunStarted[] = [];
  const finished = new Map<string, RunFinished>();
  for (const event of events) {
    if (event.jobKey !== key) continue;
    if (event.event === 'reset') {
      started = [];
      finished.clear();
    } else if (event.event === 'started') {
      started.push(event);
    } else {
      finished.set(event.runId, event);
    }
  }
  const succeeded = started.some((s) => finished.get(s.runId)?.status === 'succeeded');
  const unsuccessful = started.filter((s) => finished.get(s.runId)?.status !== 'succeeded').length;
  return { succeeded, unsuccessful };
}

export interface Totals {
  runs: number;
  finished: number;
  succeeded: number;
  costUsd: number;
  tokens: TokenUsage;
}

export function totals(runs: RunSummary[]): Totals {
  const t: Totals = { runs: runs.length, finished: 0, succeeded: 0, costUsd: 0, tokens: { input: 0, output: 0, cacheCreation: 0, cacheRead: 0 } };
  for (const run of runs) {
    const f = run.finished;
    if (!f) continue;
    t.finished++;
    if (f.status === 'succeeded') t.succeeded++;
    t.costUsd += f.costUsd ?? 0;
    t.tokens.input += f.tokens.input;
    t.tokens.output += f.tokens.output;
    t.tokens.cacheCreation += f.tokens.cacheCreation;
    t.tokens.cacheRead += f.tokens.cacheRead;
  }
  return t;
}

export function resetEvent(jobKey: string, at: Date): JobReset {
  return { event: 'reset', jobKey, at: at.toISOString() };
}
