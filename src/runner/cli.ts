import { spawn } from 'node:child_process';
import { appendFileSync, mkdirSync, openSync } from 'node:fs';
import { mkdir, readFile, rm, writeFile } from 'node:fs/promises';
import { dirname, join } from 'node:path';
import { loadConfig, paths, type RunnerConfig } from './config.js';
import { tick } from './dispatcher.js';
import { runCommand } from './exec.js';
import { ghGitHub } from './github.js';
import { claudeExecutor, makeRunId, runJob } from './job.js';
import { LockDir, type Lock } from './locks.js';
import { formatRuns } from './format.js';
import { resetEvent, RunLog, totals } from './records.js';
import { gitRepo } from './repo.js';
import { SOURCES } from './sources/index.js';
import type { Job } from './types.js';

const USAGE = `Usage: npm run runner -- <command>

  tick             One dispatcher pass: start runs for new jobs, up to the concurrency limit.
  status           Paused or not, runs in progress, and the last few runs.
  runs [--limit N] [--json]
                   Recorded runs, newest first, with token and cost totals.
  pause [reason]   Stop starting new runs. Runs in progress finish.
  resume           Start runs again.
  reset <job key>  Let a job that succeeded or used up its attempts run again.
  run-job <file>   (Internal) Run one claimed job. The tick starts this.`;

interface JobFile {
  job: Job;
  runId: string;
  lockKey: string;
  lockToken: string;
}

const lockDirs = (config: RunnerConfig) => ({
  locks: new LockDir(join(paths(config).locks, 'jobs'), { ttlMs: config.lockTtlMinutes * 60_000 }),
  tickLocks: new LockDir(join(paths(config).locks, 'tick'), { ttlMs: 10 * 60_000 }),
});

function tickLogger(config: RunnerConfig) {
  const file = paths(config).tickLog;
  mkdirSync(dirname(file), { recursive: true });
  return (message: string) => {
    const line = `${new Date().toISOString()} ${message}`;
    console.log(line);
    appendFileSync(file, `${line}\n`);
  };
}

async function isPaused(config: RunnerConfig): Promise<string | null> {
  try {
    return (await readFile(paths(config).pause, 'utf8')).trim() || 'paused';
  } catch {
    return null;
  }
}

/** Starts `run-job` as a detached process with the same Node flags (tsx's loader), so the tick can exit. */
function workerStarter(config: RunnerConfig) {
  return async (job: Job, lock: Lock): Promise<void> => {
    const runId = makeRunId(job, new Date());
    const jobsDir = paths(config).jobs;
    await mkdir(jobsDir, { recursive: true });
    await mkdir(config.logDir, { recursive: true });
    const jobFile = join(jobsDir, `${runId}.json`);
    const contents: JobFile = { job, runId, lockKey: lock.info.key, lockToken: lock.info.token };
    await writeFile(jobFile, JSON.stringify(contents, null, 2));
    const out = openSync(join(config.logDir, 'worker.log'), 'a');
    const child = spawn(process.execPath, [...process.execArgv, process.argv[1]!, 'run-job', jobFile], {
      detached: true,
      stdio: ['ignore', out, out],
      env: process.env,
    });
    if (child.pid === undefined) throw new Error('the worker process did not start');
    await lock.handOff(child.pid, `${runId} ${job.key}`);
    child.unref();
  };
}

async function cmdTick(config: RunnerConfig): Promise<number> {
  const log = tickLogger(config);
  const { locks, tickLocks } = lockDirs(config);
  const result = await tick({
    config,
    github: ghGitHub(config.repo, runCommand, config.ghBin),
    repo: gitRepo(config.repoDir, runCommand, 'main', config.gitBin),
    locks,
    tickLocks,
    runLog: new RunLog(paths(config).runs),
    sources: config.sources.map((type) => SOURCES[type]),
    isPaused: async () => (await isPaused(config)) !== null,
    startWorker: workerStarter(config),
    log,
  });
  if (result.skipped) {
    log(`Tick: ${result.skipped} (${result.active} running).`);
  } else {
    log(`Tick: started ${result.started.length}, ${result.active} running, ${result.errors.length} error(s).`);
  }
  return result.errors.length > 0 ? 1 : 0;
}

async function cmdRunJob(config: RunnerConfig, file: string | undefined): Promise<number> {
  if (!file) {
    console.error(USAGE);
    return 2;
  }
  const { job, runId, lockKey, lockToken } = JSON.parse(await readFile(file, 'utf8')) as JobFile;
  const lock = await lockDirs(config).locks.adopt(lockKey, lockToken);
  if (!lock) {
    console.error(`${new Date().toISOString()} ${runId}: the lock for ${lockKey} is no longer ours; not running.`);
    return 1;
  }
  const finish = await runJob(
    {
      config,
      repo: gitRepo(config.repoDir, runCommand, 'main', config.gitBin),
      runLog: new RunLog(paths(config).runs),
      executor: claudeExecutor(config),
    },
    job,
    runId,
    lock,
  );
  await rm(file, { force: true });
  console.log(`${finish.endedAt} ${runId}: ${finish.status}, $${(finish.costUsd ?? 0).toFixed(4)}${finish.error ? `, ${finish.error}` : ''}`);
  return finish.status === 'succeeded' ? 0 : 1;
}

async function cmdRuns(config: RunnerConfig, args: string[]): Promise<number> {
  const limitAt = args.indexOf('--limit');
  const limit = limitAt >= 0 ? Number(args[limitAt + 1]) : Infinity;
  if (!(limit > 0)) {
    console.error('--limit needs a positive number.');
    return 2;
  }
  const runs = (await new RunLog(paths(config).runs).runs()).slice(0, limit);
  if (args.includes('--json')) {
    console.log(JSON.stringify({ runs, totals: totals(runs) }, null, 2));
  } else {
    console.log(runs.length ? formatRuns(runs) : 'No runs recorded yet.');
  }
  return 0;
}

async function cmdStatus(config: RunnerConfig): Promise<number> {
  const paused = await isPaused(config);
  const active = await lockDirs(config).locks.active();
  console.log(paused ? `Paused: ${paused}` : 'Running (not paused).');
  console.log(`Repo ${config.repo} at ${config.repoDir}; concurrency ${config.concurrency}; sources ${config.sources.join(', ')}.`);
  console.log(`State: ${config.stateDir}\nLogs:  ${config.logDir}`);
  console.log(`\n${active.length} run(s) in progress:`);
  for (const lock of active) console.log(`  ${lock.key}  pid ${lock.pid}  since ${lock.acquiredAt}  ${lock.note ?? ''}`);
  const runs = (await new RunLog(paths(config).runs).runs()).slice(0, 5);
  if (runs.length) console.log(`\nLast runs:\n${formatRuns(runs)}`);
  return 0;
}

async function main(argv: string[]): Promise<number> {
  const [command, ...args] = argv;
  const config = await loadConfig();
  switch (command) {
    case 'tick':
      return cmdTick(config);
    case 'run-job':
      return cmdRunJob(config, args[0]);
    case 'runs':
      return cmdRuns(config, args);
    case 'status':
      return cmdStatus(config);
    case 'pause':
      await mkdir(config.stateDir, { recursive: true });
      await writeFile(paths(config).pause, `${args.join(' ') || 'paused'} (${new Date().toISOString()})\n`);
      console.log('Paused. Runs in progress will finish; no new runs start until `runner resume`.');
      return 0;
    case 'resume':
      await rm(paths(config).pause, { force: true });
      console.log('Resumed.');
      return 0;
    case 'reset':
      if (!args[0]) break;
      await new RunLog(paths(config).runs).append(resetEvent(args[0], new Date()));
      console.log(`${args[0]} may run again.`);
      return 0;
  }
  console.error(USAGE);
  return 2;
}

process.exitCode = await main(process.argv.slice(2)).catch((error: Error) => {
  console.error(error.message);
  return 1;
});
