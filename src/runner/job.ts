import { spawn } from 'node:child_process';
import { createWriteStream } from 'node:fs';
import { mkdir, readFile } from 'node:fs/promises';
import { join } from 'node:path';
import { ifExists } from '../files.js';
import type { RunnerConfig } from './config.js';
import type { Lock } from './locks.js';
import { loadPromptTemplate, renderPrompt } from './prompts.js';
import type { RunLog } from './records.js';
import type { Repo } from './repo.js';
import type { Job, RunFinished, RunStarted, RunStatus } from './types.js';
import { summarizeTranscript } from './usage.js';

export interface AgentRequest {
  cwd: string;
  prompt: string;
  /** Where the stream-json transcript (stdout) goes. */
  transcriptPath: string;
  stderrPath: string;
  timeoutMs: number;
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
      const timer = setTimeout(() => {
        timedOut = true;
        child.kill('SIGTERM');
        setTimeout(() => child.kill('SIGKILL'), KILL_GRACE_MS).unref();
      }, request.timeoutMs);
      child.stdout.pipe(stdout);
      child.stderr.pipe(stderr);
      child.on('error', (error) => {
        clearTimeout(timer);
        reject(new Error(`Could not start ${config.claude.bin}: ${error.message}`));
      });
      child.on('close', (code, signal) => {
        clearTimeout(timer);
        let open = 2;
        const done = () => {
          if (--open === 0) resolve({ exitCode: code, signal, timedOut });
        };
        stdout.end(done);
        stderr.end(done);
      });
      // An agent that exits before reading its prompt breaks the pipe. `close` still reports how it ended.
      // Goes to the worker's log, since this can arrive after the run's own logs are closed.
      child.stdin.on('error', (error) => console.error(`Could not send ${config.claude.bin} its prompt: ${error.message}`));
      child.stdin.end(request.prompt);
    });
}

export interface RunJobDeps {
  config: RunnerConfig;
  repo: Repo;
  runLog: RunLog;
  executor: AgentExecutor;
  /** Builds the agent's environment (GitHub App credentials and bot identity). Omitted: the runner's own environment. */
  runEnv?: () => Promise<NodeJS.ProcessEnv>;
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

/**
 * Runs one job: records the start, creates the job's worktree, fills in the prompt,
 * runs the agent with its transcript going to the log dir, then records tokens, cost,
 * exit status and log paths, cleans up and releases the lock. Always records a finish,
 * even when setup fails.
 */
export async function runJob(deps: RunJobDeps, job: Job, runId: string, lock: Lock): Promise<RunFinished> {
  const { config, repo, runLog } = deps;
  const now = deps.now ?? (() => new Date());
  const runsDir = join(config.logDir, 'runs');
  const logPath = join(runsDir, `${runId}.jsonl`);
  const stderrPath = join(runsDir, `${runId}.stderr.log`);
  const worktree = join(config.worktreesDir, runId);
  const started = now();

  const start: RunStarted = {
    event: 'started',
    runId,
    jobType: job.type,
    jobKey: job.key,
    title: job.title,
    branch: job.branch,
    startedAt: started.toISOString(),
    logPath,
    worktree,
  };
  await runLog.append(start);

  let status: RunStatus = 'error';
  let exitCode: number | null = null;
  let signal: string | null = null;
  let error: string | null = null;
  let worktreeCreated = false;
  let summary = summarizeTranscript('');

  try {
    if (job.type === 'render') throw new Error('Render jobs are not implemented yet (#13).');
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
    const env = deps.runEnv ? await deps.runEnv() : undefined;
    await repo.addWorktree(worktree, job.branch);
    worktreeCreated = true;
    const result = await deps.executor({
      cwd: worktree,
      prompt,
      transcriptPath: logPath,
      stderrPath,
      timeoutMs: config.runTimeoutMinutes * 60_000,
      ...(env ? { env } : {}),
    });
    exitCode = result.exitCode;
    signal = result.signal;
    summary = summarizeTranscript((await ifExists(readFile(logPath, 'utf8'))) ?? '');
    if (result.timedOut) {
      status = 'timed-out';
      error = `Stopped after ${config.runTimeoutMinutes} minutes.`;
    } else if (exitCode === 0 && summary.hasResult && !summary.isError) {
      status = 'succeeded';
    } else {
      status = 'failed';
      error = summary.hasResult ? `Agent ended with ${summary.subtype ?? 'an error'}.` : 'The transcript has no result message.';
    }
  } catch (caught) {
    status = 'error';
    error = (caught as Error).message;
  }

  const ended = now();
  const finish: RunFinished = {
    event: 'finished',
    runId,
    jobType: job.type,
    jobKey: job.key,
    startedAt: start.startedAt,
    endedAt: ended.toISOString(),
    durationMs: ended.getTime() - started.getTime(),
    status,
    exitCode,
    signal,
    model: summary.model,
    models: summary.models,
    sessionId: summary.sessionId,
    numTurns: summary.numTurns,
    tokens: summary.tokens,
    costUsd: summary.costUsd,
    logPath,
    stderrPath,
    pullRequestUrl: summary.pullRequestUrl,
    error,
  };

  try {
    await runLog.append(finish);
    if (worktreeCreated) {
      const keep = status !== 'succeeded' && config.keepFailedWorktrees;
      await (keep ? repo.detachWorktree(worktree) : repo.removeWorktree(worktree)).catch((e: Error) => {
        console.error(`Could not ${keep ? 'detach' : 'remove'} worktree ${worktree}: ${e.message}`);
      });
    }
  } finally {
    await lock.release();
  }
  return finish;
}
