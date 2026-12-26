import { appendFile, mkdir, readFile } from 'node:fs/promises';
import { dirname } from 'node:path';
import { ifExists } from '../files.js';
import { parseJsonLines } from './jsonl.js';
import type { JobReset, JobType, RunEvent, RunFinished, RunStarted, TokenUsage } from './types.js';

/**
 * The run history: one JSON object per line, appended and never rewritten.
 * Each line is a single small append, so concurrent workers do not interleave,
 * and any text tool can read it.
 */
export class RunLog {
  /** Damaged lines already reported, so reading the file again does not repeat them. */
  private readonly reported = new Set<number>();

  constructor(readonly path: string) {}

  async append(event: RunEvent): Promise<void> {
    await mkdir(dirname(this.path), { recursive: true });
    await appendFile(this.path, `${JSON.stringify(event)}\n`);
  }

  async events(): Promise<RunEvent[]> {
    const text = (await ifExists(readFile(this.path, 'utf8'))) ?? '';
    return parseJsonLines<RunEvent>(text, (line) => {
      if (this.reported.has(line)) return;
      this.reported.add(line);
      console.error(`${this.path}:${line} is not complete JSON, probably cut short by a crash; skipped it.`);
    });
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
      continue;
    }
    if (event.event !== 'finished') continue;
    const run = byId.get(event.runId);
    if (run) run.finished = event;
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
      continue;
    }
    if (event.event === 'started') started.push(event);
    else finished.set(event.runId, event);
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
