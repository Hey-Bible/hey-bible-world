import { spawn } from 'node:child_process';
import { createWriteStream } from 'node:fs';
import { mkdir, readFile } from 'node:fs/promises';
import { join } from 'node:path';
import { ifExists } from '../files.js';
import type { RunnerConfig } from './config.js';
import { loadPromptTemplate, renderPrompt } from './prompts.js';
import type { RunStore } from './records.js';
import type { Repo } from './repo.js';
import type { Job, RunFinished, RunStatus } from './types.js';
import { summarizeTranscript, type TranscriptSummary } from './usage.js';

export interface AgentRequest {
  cwd: string;
  prompt: string;
  /** Where the stream-json transcript (stdout) goes. */
  transcriptPath: string;
  stderrPath: string;
  timeoutMs: number;
  /** Aborted when the job is cancelled or the runner is shutting down. Stops the agent. */
  signal: AbortSignal;
  /** The agent's environment. Unset means the runner's own (ambient sign-in). */
  env?: NodeJS.ProcessEnv;
}

export interface AgentResult {
  exitCode: number | null;
  signal: string | null;
  timedOut: boolean;
}

/** Runs one agent session to completion. Injected so tests never start `claude`. */
export type AgentExecutor = (request: AgentRequest) => Promise<AgentResult>;

/** The arguments for one non-interactive run. The prompt goes in on stdin. */
export function claudeArgs(config: RunnerConfig): string[] {
  return [
    '-p',
    '--output-format',
    'stream-json',
    // stream-json in print mode requires --verbose.
    '--verbose',
    '--permission-mode',
    config.claude.permissionMode,
    ...(config.claude.model ? ['--model', config.claude.model] : []),
    ...config.claude.extraArgs,
  ];
}

const KILL_GRACE_MS = 30_000;

export function claudeExecutor(config: RunnerConfig): AgentExecutor {
  return (request) =>
    new Promise((resolve, reject) => {
      const stdout = createWriteStream(request.transcriptPath, { flags: 'a' });
      const stderr = createWriteStream(request.stderrPath, { flags: 'a' });
      const child = spawn(config.claude.bin, claudeArgs(config), { cwd: request.cwd, env: request.env ?? process.env, stdio: ['pipe', 'pipe', 'pipe'] });
      let timedOut = false;
      const stop = () => {
        child.kill('SIGTERM');
        setTimeout(() => child.kill('SIGKILL'), KILL_GRACE_MS).unref();
      };
      const timer = setTimeout(() => {
        timedOut = true;
        stop();
      }, request.timeoutMs);
      if (request.signal.aborted) stop();
      request.signal.addEventListener('abort', stop, { once: true });
      const settle = () => {
        clearTimeout(timer);
        request.signal.removeEventListener('abort', stop);
      };
      child.stdout.pipe(stdout);
      child.stderr.pipe(stderr);
      child.on('error', (error) => {
        settle();
        reject(new Error(`Could not start ${config.claude.bin}: ${error.message}`));
      });
      child.on('close', (code, signal) => {
        settle();
        let open = 2;
        const done = () => {
          if (--open === 0) resolve({ exitCode: code, signal, timedOut });
        };
        stdout.end(done);
        stderr.end(done);
      });
      // An agent that exits before reading its prompt breaks the pipe. `close` still reports how it ended.
      // Goes to the runner's log, since this can arrive after the run's own logs are closed.
      child.stdin.on('error', (error) => console.error(`Could not send ${config.claude.bin} its prompt: ${error.message}`));
      child.stdin.end(request.prompt);
    });
}

export interface RunJobDeps {
  config: RunnerConfig;
  repo: Repo;
  runs: RunStore;
  executor: AgentExecutor;
  /** Builds the agent's environment (GitHub App credentials and bot identity). Omitted: the runner's own environment. */
  runEnv?: (job: Job) => Promise<NodeJS.ProcessEnv>;
  now?: () => Date;
}

/** A sortable, readable run id, such as `20261213T031500Z-research-person-mary`. */
export function makeRunId(job: Job, at: Date): string {
  const stamp = at.toISOString().replace(/[-:]/g, '').replace(/\.\d+Z$/, 'Z');
  const slug = job.key
    .replace(/@([0-9a-f]{7})[0-9a-f]*$/, '-$1')
    .replace(/[^A-Za-z0-9]+/g, '-')
    .replace(/^-|-$/g, '')
    .toLowerCase();
  return `${stamp}-${slug}`;
}

/** The pg-boss side of a run: which job, which attempt, and when to stop. */
export interface Claim {
  jobId: string;
  attempt: number;
  signal: AbortSignal;
}

/** Everything about how a run ended except when. */
type Outcome = Omit<RunFinished, 'runId' | 'endedAt'>;

/**
 * Runs one job: records the start, runs the agent in a fresh worktree with its transcript
 * going to the log dir, then records tokens, cost and exit status and cleans up. A run that
 * goes wrong is recorded and returned, not thrown. Only a failure to record it throws.
 */
export async function runJob(deps: RunJobDeps, job: Job, claim: Claim): Promise<RunFinished> {
  const { config, repo, runs } = deps;
  const now = deps.now ?? (() => new Date());
  const startedAt = now();
  const runId = makeRunId(job, startedAt);
  const runsDir = join(config.logDir, 'runs');
  const logPath = join(runsDir, `${runId}.jsonl`);
  const worktree = join(config.worktreesDir, runId);
  await runs.start({ runId, jobId: claim.jobId, attempt: claim.attempt, job, startedAt, logPath });

  let worktreeCreated = false;
  const work = async (): Promise<Outcome> => {
    await mkdir(runsDir, { recursive: true });
    await mkdir(config.worktreesDir, { recursive: true });
    const prompt = renderPrompt(await loadPromptTemplate(config.promptsDir, job.type), {
      repo: config.repo,
      branch: job.branch,
      jobKey: job.key,
      runId,
      runnerName: config.runnerName,
      runnerLabel: config.runnerLabel,
      ...job.vars,
    });
    const env = await deps.runEnv?.(job);
    await repo.fetch();
    await repo.addWorktree(worktree, job.branch);
    worktreeCreated = true;
    const result = await deps.executor({
      cwd: worktree,
      prompt,
      transcriptPath: logPath,
      stderrPath: join(runsDir, `${runId}.stderr.log`),
      timeoutMs: config.runTimeoutMinutes * 60_000,
      signal: claim.signal,
      ...(env ? { env } : {}),
    });
    const summary = summarizeTranscript((await ifExists(readFile(logPath, 'utf8'))) ?? '');
    return { ...usageOf(summary), exitCode: result.exitCode, signal: result.signal, ...verdict(result, summary, claim.signal, config.runTimeoutMinutes) };
  };

  const outcome = await work().catch((error: Error): Outcome => ({
    ...usageOf(summarizeTranscript('')),
    exitCode: null,
    signal: null,
    status: 'error',
    error: error.message,
  }));
  const finish: RunFinished = { runId, endedAt: now(), ...outcome };
  // Logged first, so the cost is on record even if the database cannot be reached.
  console.log(JSON.stringify({ jobKey: job.key, ...finish }));
  try {
    await runs.finish(finish);
  } finally {
    if (worktreeCreated) await cleanUp(repo, worktree, finish.status !== 'succeeded' && config.keepFailedWorktrees);
  }
  return finish;
}

function usageOf({ model, models, sessionId, numTurns, tokens, costUsd, pullRequestUrl }: TranscriptSummary) {
  return { model, models, sessionId, numTurns, tokens, costUsd, pullRequestUrl };
}

function verdict(result: AgentResult, summary: TranscriptSummary, signal: AbortSignal, timeoutMinutes: number): { status: RunStatus; error: string | null } {
  if (result.timedOut) return { status: 'timed-out', error: `Stopped after ${timeoutMinutes} minutes.` };
  if (result.exitCode === 0 && summary.hasResult && !summary.isError) return { status: 'succeeded', error: null };
  if (signal.aborted) return { status: 'stopped', error: 'The job was cancelled or the runner shut down.' };
  return { status: 'failed', error: summary.hasResult ? `Agent ended with ${summary.subtype ?? 'an error'}.` : 'The transcript has no result message.' };
}

/** Removes a run's worktree, or keeps it for inspection with its branch freed for a retry. A failure here does not change how the run went. */
async function cleanUp(repo: Repo, worktree: string, keep: boolean): Promise<void> {
  try {
    await (keep ? repo.detachWorktree(worktree) : repo.removeWorktree(worktree));
  } catch (error) {
    console.error(`Could not ${keep ? 'detach' : 'remove'} worktree ${worktree}: ${(error as Error).message}`);
  }
}
