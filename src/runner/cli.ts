import { spawn } from 'node:child_process';
import { appendFileSync, mkdirSync, openSync } from 'node:fs';
import { mkdir, readFile, rm, stat, writeFile } from 'node:fs/promises';
import { dirname, join, resolve } from 'node:path';
import { ifExists } from '../files.js';
import { authLayout, dispatcherEnv, extraReposFrom, resolveExecutable, runEnv, writeAuthScripts } from './auth.js';
import { loadConfig, paths, type RunnerConfig } from './config.js';
import { tick } from './dispatcher.js';
import { runCommand, withEnv, type CommandRunner } from './exec.js';
import { credentialHelperReply, GitHubApp } from './github-app.js';
import { ensureLabel, ghGitHub } from './github.js';
import { claudeExecutor, makeRunId, runJob } from './job.js';
import { Listener, type PassResult } from './listener.js';
import { LockDir, type Lock } from './locks.js';
import { formatRuns } from './format.js';
import { resetEvent, RunLog, totals } from './records.js';
import { gitRepo } from './repo.js';
import { SOURCES } from './sources/index.js';
import { JOB_TYPES, type Job } from './types.js';

const USAGE = `Usage: bun run runner <command>

  tick [--only <job>]...
                   One dispatcher pass: start runs for new jobs, up to the concurrency limit.
                   --only looks at one job, such as issue:12 or revise:34. Exits with 75 when
                   work may be left, because a slot, a branch or another pass was in the way.
  listen           Stay connected to the wake relay and make a pass for each event (needs relay in config.json).
  status           Paused or not, runs in progress, and the last few runs.
  runs [--limit N] [--json]
                   Recorded runs, newest first, with token and cost totals.
  pause [reason]   Stop starting new runs. Runs in progress finish.
  resume           Start runs again, beginning with a pass now.
  reset <job key>  Let a job that succeeded or used up its attempts run again.
  token --check    Mint a GitHub App token and show the installation, repo access and expiry (not the token).
  token            (Internal) Print a GitHub App installation token, for the gh shim.
  token git-credential <action>
                   (Internal) The git credential helper for https://github.com.
  run-job <file>   (Internal) Run one claimed job. The tick starts this.`;

/** `tick`'s exit code when work may be left (sysexits' EX_TEMPFAIL). The listener makes another pass later. */
const WORK_LEFT = 75;

/** A pass started by the listener or a finished run is stopped after this long. Runs it already started carry on. */
const PASS_TIMEOUT_MS = 10 * 60_000;

/** How long a finished run waits before trying its follow-up pass once more. */
const RETRY_PASS_MS = 5_000;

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

function fileLogger(file: string) {
  mkdirSync(dirname(file), { recursive: true });
  return (message: string) => {
    const line = `${new Date().toISOString()} ${message}`;
    console.log(line);
    appendFileSync(file, `${line}\n`);
  };
}

async function isPaused(config: RunnerConfig): Promise<string | null> {
  const reason = await ifExists(readFile(paths(config).pause, 'utf8'));
  return reason === undefined ? null : reason.trim() || 'paused';
}

const githubApp = (config: RunnerConfig) => (config.githubApp ? new GitHubApp(config.githubApp, config.repo, paths(config).githubApp) : null);

/** How to start this CLI again: the same Bun, the same entry file. */
const SELF_COMMAND = [process.execPath, import.meta.filename];
/** The runner's own clone. */
const SELF_DIR = resolve(import.meta.dirname, '..', '..');

/** Writes the gh shim, credential helper and commit hook for GitHub App mode. */
async function prepareAuth(config: RunnerConfig) {
  const layout = authLayout(config.stateDir);
  const realGh = resolveExecutable(config.ghBin, process.env.PATH, [layout.binDir]);
  if (!realGh) throw new Error(`Could not find ${config.ghBin} on PATH.`);
  await writeAuthScripts({ layout, selfCommand: SELF_COMMAND, selfDir: SELF_DIR, stateDir: config.stateDir, realGh, runnerName: config.runnerName });
  return layout;
}

/** The command runner for the dispatcher's own git and gh calls: the app's token when configured, else the ambient sign-in. */
async function dispatcherRunner(config: RunnerConfig): Promise<CommandRunner> {
  const app = githubApp(config);
  if (!app) return runCommand;
  const layout = await prepareAuth(config);
  const { token } = await app.token();
  return withEnv(runCommand, dispatcherEnv(process.env, layout, token));
}

/** Starts `run-job` as a detached process, so the tick can exit. */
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
    const [bun, ...self] = SELF_COMMAND;
    const child = spawn(bun!, [...self, 'run-job', jobFile], {
      detached: true,
      stdio: ['ignore', out, out],
      env: process.env,
    });
    if (child.pid === undefined) throw new Error('the worker process did not start');
    await lock.handOff(child.pid, `${runId} ${job.key}`);
    child.unref();
  };
}

/** Reads `--only <job>` arguments, or returns null if they are not valid. */
function parseOnly(args: string[]): string[] | null {
  const only: string[] = [];
  for (let i = 0; i < args.length; i += 2) {
    const selector = args[i + 1];
    if (args[i] !== '--only' || !selector || !JOB_TYPES.some((type) => selector.startsWith(`${type}:`))) return null;
    only.push(selector);
  }
  return only;
}

async function cmdTick(config: RunnerConfig, args: string[]): Promise<number> {
  const only = parseOnly(args);
  if (!only) {
    console.error(USAGE);
    return 2;
  }
  const log = fileLogger(paths(config).tickLog);
  if (await isPaused(config)) {
    log('Tick: paused.');
    return 0;
  }
  const { locks, tickLocks } = lockDirs(config);
  let run: CommandRunner;
  try {
    run = await dispatcherRunner(config);
  } catch (error) {
    log(`Tick: GitHub App sign-in failed: ${(error as Error).message}`);
    return 1;
  }
  const labelMarker = join(config.stateDir, `label-${config.runnerLabel.replace(/[^A-Za-z0-9]+/g, '-')}.ok`);
  await ensureLabel(run, config.ghBin, config.repo, config.runnerLabel, {
    has: async () => (await ifExists(stat(labelMarker))) !== undefined,
    set: async () => {
      await mkdir(config.stateDir, { recursive: true });
      await writeFile(labelMarker, `${new Date().toISOString()}\n`);
    },
  }).catch((error: Error) => log(`Could not create the ${config.runnerLabel} label: ${error.message}`));
  const result = await tick({
    config,
    github: ghGitHub(config.repo, run, config.ghBin),
    repo: gitRepo(config.repoDir, run, 'main', config.gitBin),
    locks,
    tickLocks,
    runLog: new RunLog(paths(config).runs),
    sources: config.sources.map((type) => SOURCES[type]),
    ...(only.length > 0 ? { only } : {}),
    startWorker: workerStarter(config),
    log,
  });
  if (result.skipped) {
    log(`Tick: ${result.skipped} (${result.active} running).`);
  } else {
    log(`Tick: started ${result.started.length}, ${result.active} running, ${result.errors.length} error(s).`);
  }
  if (result.errors.length > 0) return 1;
  return result.skipped || result.waiting ? WORK_LEFT : 0;
}

/** Runs `tick` as its own process, so a pass uses the code and config on disk and cannot take its caller down. Null makes a full pass. */
function runPass(only: string[] | null): Promise<PassResult> {
  const [bun, ...self] = SELF_COMMAND;
  const flags = (only ?? []).flatMap((job) => ['--only', job]);
  return new Promise((resolve, reject) => {
    // The tick writes its own log (tick.log).
    const child = spawn(bun!, [...self, 'tick', ...flags], { stdio: ['ignore', 'ignore', 'inherit'], timeout: PASS_TIMEOUT_MS });
    child.on('error', reject);
    child.on('exit', (code) => resolve(code === 0 ? 'done' : 'retry'));
  });
}

async function cmdListen(config: RunnerConfig): Promise<number> {
  const { relay } = config;
  if (!relay) {
    console.error('relay is not set in config.json. See runner/README.md, "The wake relay".');
    return 1;
  }
  const listener = new Listener({
    url: relay.url,
    token: async () => (await readFile(relay.tokenPath, 'utf8')).trim(),
    pass: runPass,
    log: fileLogger(paths(config).listenLog),
  });
  // Runs until launchd or a person kills it. Nothing needs cleaning up: the relay keeps whatever was not acknowledged.
  await listener.run(new AbortController().signal);
  return 0;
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
  const app = githubApp(config);
  const finish = await runJob(
    {
      config,
      repo: gitRepo(config.repoDir, runCommand, 'main', config.gitBin),
      runLog: new RunLog(paths(config).runs),
      executor: claudeExecutor(config),
      ...(app
        ? {
            runEnv: async () => {
              const layout = await prepareAuth(config);
              await app.token(job.extraRepos); // Fail before the agent starts if the app cannot sign in.
              return runEnv(process.env, layout, await app.botIdentity(), config.stateDir, job.extraRepos);
            },
          }
        : {}),
    },
    job,
    runId,
    lock,
  );
  await rm(file, { force: true });
  console.log(`${finish.endedAt} ${runId}: ${finish.status}, $${(finish.costUsd ?? 0).toFixed(4)}${finish.error ? `, ${finish.error}` : ''}`);
  // A failed run does not start another. If the cause is an outage or an expired sign-in, that
  // would use up the attempts of every job in the queue within minutes.
  if (finish.status !== 'succeeded') return 1;
  if ((await runPass(null)) === 'done') return 0;
  // Another pass may have been counting slots just before this run gave its own back.
  await Bun.sleep(RETRY_PASS_MS);
  await runPass(null);
  return 0;
}

async function readStdin(): Promise<string> {
  const chunks: Buffer[] = [];
  for await (const chunk of process.stdin) chunks.push(chunk as Buffer);
  return Buffer.concat(chunks).toString('utf8');
}

async function cmdToken(config: RunnerConfig, args: string[]): Promise<number> {
  const app = githubApp(config);
  if (!app) {
    console.error('githubApp is not set in config.json; the runner uses the ambient gh and git sign-in.');
    return 1;
  }
  const extraRepos = extraReposFrom(process.env);
  if (args[0] === '--check') {
    console.log(await app.check(extraRepos));
    return 0;
  }
  if (args[0] === 'git-credential') {
    process.stdout.write(await credentialHelperReply(args[1] ?? '', await readStdin(), async () => (await app.token(extraRepos)).token));
    return 0;
  }
  if (args.length > 0) {
    console.error(USAGE);
    return 2;
  }
  process.stdout.write(`${(await app.token(extraRepos)).token}\n`);
  return 0;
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
  console.log(config.githubApp ? `GitHub: app ${config.githubApp.appId} (key ${config.githubApp.privateKeyPath})` : 'GitHub: ambient gh and git sign-in (no githubApp in config.json).');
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
      return cmdTick(config, args);
    case 'listen':
      return cmdListen(config);
    case 'run-job':
      return cmdRunJob(config, args[0]);
    case 'runs':
      return cmdRuns(config, args);
    case 'status':
      return cmdStatus(config);
    case 'token':
      return cmdToken(config, args);
    case 'pause':
      await mkdir(config.stateDir, { recursive: true });
      await writeFile(paths(config).pause, `${args.join(' ') || 'paused'} (${new Date().toISOString()})\n`);
      console.log('Paused. Runs in progress will finish; no new runs start until `runner resume`.');
      return 0;
    case 'resume':
      await rm(paths(config).pause, { force: true });
      console.log('Resumed. Looking for work.');
      await runPass(null); // Events that arrived while paused were acknowledged without starting anything.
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
