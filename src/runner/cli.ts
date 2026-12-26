import { readFile } from 'node:fs/promises';
import { resolve } from 'node:path';
import type { PgBoss } from 'pg-boss';
import { authLayout, ownEnv, extraReposFrom, resolveExecutable, runEnv, writeAuthScripts } from './auth.js';
import { backUp, listBackups } from './backup.js';
import { backupsDir, databaseUrl, githubAppDir, loadConfig, type RunnerConfig } from './config.js';
import { runCommand, withEnv, type CommandRunner } from './exec.js';
import { formatRuns } from './format.js';
import { credentialHelperReply, GitHubApp } from './github-app.js';
import { ensureLabel, ghGitHub } from './github.js';
import { claudeExecutor, runJob } from './job.js';
import { AGENT_QUEUES, defineQueues, jobsInState, openQueue, runAgain, SYNC } from './queue.js';
import { RunStore, totals } from './records.js';
import { gitRepo } from './repo.js';
import { markMerged, parseSeed, seedResearch } from './research.js';
import { startService } from './service.js';
import { sync } from './sync.js';
import type { Job } from './types.js';

const USAGE = `Usage: bun run runner <command>

  work             Work the queue until stopped. launchd keeps this running.
  status           Each queue's counts, runs in progress, failed jobs and the last few runs.
  runs [--limit N] [--json]
                   Recorded runs, newest first, with token and cost totals.
  pause            Stop starting agents. Runs in progress finish.
  resume           Start agents again.
  sync             Look at GitHub for new work now, instead of at the next event or hour.
  seed <file>      Add a list of entities to research, such as runner/seeds/nativity.json.
  again <job key>  Run a job again, such as research:person.mary.
  backup           Copy the queue and run history to this Mac now, instead of tonight.
  merged <id>      Let research that waits for an entity start without it being on main.
  token --check    Mint a GitHub App token and show the installation, repo access and expiry (not the token).
  token            (Internal) Print a GitHub App installation token, for the gh shim.
  token git-credential <action>
                   (Internal) The git credential helper for https://github.com.`;

/** How long agents get to stop when the runner is told to. launchd's ExitTimeOut is longer. */
const STOP_TIMEOUT_MS = 5_000;

const log = (message: string) => console.log(`${new Date().toISOString()} ${message}`);

const githubApp = (config: RunnerConfig) => (config.githubApp ? new GitHubApp(config.githubApp, config.repo, githubAppDir(config)) : null);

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

/** Runs the runner's own git and gh commands: with a fresh app token when configured, else the ambient sign-in. */
function signedInRunner(config: RunnerConfig): CommandRunner {
  const app = githubApp(config);
  if (!app) return runCommand;
  return async (...command) => {
    const layout = await prepareAuth(config);
    const { token } = await app.token();
    return withEnv(runCommand, ownEnv(process.env, layout, token))(...command);
  };
}

/** The environment for one agent run, signed in as the app. */
async function agentEnv(config: RunnerConfig, app: GitHubApp, job: Job): Promise<NodeJS.ProcessEnv> {
  const layout = await prepareAuth(config);
  await app.token(job.extraRepos); // Fail before the agent starts if the app cannot sign in.
  return runEnv(process.env, layout, await app.botIdentity(), config.stateDir, job.extraRepos);
}

/** For commands that look or make one change: no maintenance or schedules, and closed afterwards. */
async function withQueue(config: RunnerConfig, use: (boss: PgBoss) => Promise<number>): Promise<number> {
  const boss = await openQueue({ connectionString: await databaseUrl(config), supervise: false, schedule: false });
  try {
    return await use(boss);
  } finally {
    await boss.stop({ graceful: false });
  }
}

async function cmdWork(config: RunnerConfig): Promise<number> {
  const run = signedInRunner(config);
  const app = githubApp(config);
  const repo = gitRepo(config.repoDir, run, 'main', config.gitBin);
  const github = ghGitHub(config.repo, run, config.ghBin);
  const boss = await openQueue({ connectionString: await databaseUrl(config), useListenNotify: true, persistQueueStats: true });
  const stopped = new Promise<string>((stop) => {
    for (const signal of ['SIGTERM', 'SIGINT'] as const) process.once(signal, () => stop(signal));
  });
  try {
    await defineQueues(boss, config.runTimeoutMinutes);
    await ensureLabel(run, config.ghBin, config.repo, config.runnerLabel);
    const deps = { config, repo, runs: new RunStore(boss.getDb()), executor: claudeExecutor(config), ...(app ? { runEnv: (job: Job) => agentEnv(config, app, job) } : {}) };
    await startService({ boss, log, run: (job, claim) => runJob(deps, job, claim), sync: () => sync({ config, boss, github, repo }), backUp: async () => backUp(runCommand, config.pgDumpBin, await databaseUrl(config), backupsDir(config), new Date()) });
    log(`Working the queue for ${config.repo}.`);
    log(`Stopping: ${await stopped}.`);
    return 0;
  } finally {
    await boss.stop({ timeout: STOP_TIMEOUT_MS });
  }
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
  const limit = limitAt >= 0 ? Number(args[limitAt + 1]) : null;
  if (limit !== null && !(Number.isInteger(limit) && limit > 0)) {
    console.error('--limit needs a positive number.');
    return 2;
  }
  return withQueue(config, async (boss) => {
    const runs = await new RunStore(boss.getDb()).list(limit);
    if (args.includes('--json')) console.log(JSON.stringify({ runs, totals: totals(runs) }, null, 2));
    else console.log(runs.length ? formatRuns(runs) : 'No runs recorded yet.');
    return 0;
  });
}

async function cmdStatus(config: RunnerConfig, boss: PgBoss): Promise<number> {
  for (const name of AGENT_QUEUES) {
    const queue = await boss.getQueue(name);
    if (!queue) throw new Error('The queues do not exist yet. Start the runner once with `runner work`.');
    const [active, created, retry, failed] = await Promise.all((['active', 'created', 'retry', 'failed'] as const).map((state) => jobsInState(boss, name, state)));
    const blocked = created!.filter((job) => job.blocked);
    const ready = created!.length - blocked.length + retry!.length;
    console.log(`${name}: ${queue.paused ? 'PAUSED, ' : ''}${active!.length} running, ${ready} ready, ${blocked.length} waiting for a merge, ${failed!.length} failed`);
    for (const job of active!) console.log(`  running  ${job.data.key}  since ${job.startedOn.toISOString()}`);
    for (const job of failed!) console.log(`  failed   ${job.data.key}  ${(job.output as { message?: string } | null)?.message ?? ''}`);
  }
  console.log(`Last backup: ${(await listBackups(backupsDir(config))).at(-1) ?? 'none yet'}`);
  const runs = await new RunStore(boss.getDb()).list(5);
  if (runs.length) console.log(`\nLast runs:\n${formatRuns(runs)}`);
  return 0;
}

async function cmdSeed(config: RunnerConfig, file: string): Promise<number> {
  const entries = parseSeed(await readFile(file, 'utf8'));
  const repo = gitRepo(config.repoDir, signedInRunner(config), 'main', config.gitBin);
  await repo.fetch();
  return withQueue(config, async (boss) => {
    const added = await seedResearch(boss, entries, config.maxOpenResearchPullRequests, (path) => repo.fileExists(path));
    console.log(`Added ${added.length} of ${entries.length}; the rest are already on main.`);
    return 0;
  });
}

async function main([command, ...args]: string[]): Promise<number> {
  const config = await loadConfig();
  const [target] = args;
  switch (command) {
    case 'work':
      return cmdWork(config);
    case 'runs':
      return cmdRuns(config, args);
    case 'status':
      return withQueue(config, (boss) => cmdStatus(config, boss));
    case 'token':
      return cmdToken(config, args);
    case 'pause':
    case 'resume':
      return withQueue(config, async (boss) => {
        for (const queue of AGENT_QUEUES) await (command === 'pause' ? boss.pauseQueue(queue) : boss.resumeQueue(queue));
        console.log(command === 'pause' ? 'Paused. Runs in progress will finish.' : 'Resumed.');
        return 0;
      });
    case 'sync':
      return withQueue(config, async (boss) => {
        await boss.send(SYNC);
        console.log('The runner will look at GitHub now.');
        return 0;
      });
    case 'backup':
      console.log(await backUp(runCommand, config.pgDumpBin, await databaseUrl(config), backupsDir(config), new Date()));
      return 0;
    case 'seed':
      if (!target) break;
      return cmdSeed(config, target);
    case 'again':
      if (!target) break;
      return withQueue(config, async (boss) => {
        await runAgain(boss, target);
        console.log(`${target} will run again.`);
        return 0;
      });
    case 'merged':
      if (!target) break;
      return withQueue(config, async (boss) => {
        await markMerged(boss, target);
        console.log(`Research waiting for ${target} may start.`);
        return 0;
      });
  }
  console.error(USAGE);
  return 2;
}

process.exitCode = await main(process.argv.slice(2)).catch((error: Error) => {
  console.error(error.message);
  return 1;
});
