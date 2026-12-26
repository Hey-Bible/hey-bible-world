import { readFile } from 'node:fs/promises';
import { homedir } from 'node:os';
import { join, resolve } from 'node:path';
import { ifExists } from '../files.js';
import { DEFAULT_PRIVATE_KEY_PATH, type GitHubAppConfig } from './github-app.js';
import type { JobType } from './types.js';

export interface RunnerConfig {
  /** GitHub repository, `owner/name`. */
  repo: string;
  /** A clone of the repository. Run worktrees are created from it; the runner never edits its working tree. */
  repoDir: string;
  /** Where each run's git worktree is created. */
  worktreesDir: string;
  /** Holds runs.jsonl, locks, job files and the pause file. */
  stateDir: string;
  /** Holds one transcript and one stderr log per run, plus tick.log. */
  logDir: string;
  /** Prompt templates, one `<job type>.md` per agent job type. */
  promptsDir: string;
  /** How many runs may be in progress at once. */
  concurrency: number;
  /** A run killed after this long is recorded as timed out. */
  runTimeoutMinutes: number;
  /** A job lock older than this is stale even if its process still seems alive. Keep it above runTimeoutMinutes. */
  lockTtlMinutes: number;
  /** A job key is not tried again after this many unsuccessful runs (until `runner reset <key>`). */
  maxAttempts: number;
  /** Which sources the tick checks, in priority order. */
  sources: JobType[];
  /** Research jobs stop starting while this many research pull requests are open. */
  maxOpenResearchPullRequests: number;
  /** Only pull requests whose branch starts with this are revised. Empty string means every branch in the repo. */
  reviseBranchPrefix: string;
  /** The label that marks issues for the runner. */
  issueLabel: string;
  /** The research queue file, relative to the repository root. */
  researchQueuePath: string;
  /** Keep a failed run's worktree for inspection. Successful runs' worktrees are always removed. */
  keepFailedWorktrees: boolean;
  claude: {
    bin: string;
    /** Passed as --model when set; otherwise the CLI's default model is used. */
    model: string | null;
    /** Passed as --permission-mode. */
    permissionMode: string;
    /** Extra arguments added to every `claude` invocation. */
    extraArgs: string[];
  };
  ghBin: string;
  gitBin: string;
  /**
   * Sign in to GitHub as this GitHub App. When null, runs use the ambient `gh` and `git`
   * sign-in of the user the runner runs as.
   */
  githubApp: GitHubAppConfig | null;
  /** Added to every runner commit as a `Runner: <name>` trailer (GitHub App mode adds it with a hook; prompts ask for it too). */
  runnerName: string;
  /** Every pull request the runner opens gets this label. The tick creates it if it is missing. */
  runnerLabel: string;
  /** The wake relay `runner listen` connects to. Null when the listener is not installed. */
  relay: RelayConfig | null;
}

export interface RelayConfig {
  /** The relay's connect address, `wss://<worker>/connect`. */
  url: string;
  /** A file holding the relay's LISTENER_TOKEN. Keep it mode 0600. */
  tokenPath: string;
}

export const DEFAULT_STATE_DIR = join(homedir(), 'Library', 'Application Support', 'hey-bible-world-runner');
export const DEFAULT_RELAY_TOKEN_PATH = join(homedir(), '.config', 'hey-bible-world-runner', 'relay-token');
export const DEFAULT_LOG_DIR = join(homedir(), 'Library', 'Logs', 'hey-bible-world-runner');

export function defaultConfig(stateDir = DEFAULT_STATE_DIR): RunnerConfig {
  return {
    repo: 'Hey-Bible/hey-bible-world',
    repoDir: process.cwd(),
    worktreesDir: join(stateDir, 'worktrees'),
    stateDir,
    logDir: DEFAULT_LOG_DIR,
    promptsDir: resolve(import.meta.dirname, '..', '..', 'runner', 'prompts'),
    concurrency: 2,
    runTimeoutMinutes: 120,
    lockTtlMinutes: 180,
    maxAttempts: 2,
    sources: ['revise', 'issue', 'research', 'render'],
    maxOpenResearchPullRequests: 3,
    reviseBranchPrefix: 'agent/',
    issueLabel: 'agent',
    researchQueuePath: 'research/queue.yaml',
    keepFailedWorktrees: true,
    claude: {
      bin: 'claude',
      model: null,
      permissionMode: 'auto',
      extraArgs: ['--permission-prompts', 'none'],
    },
    ghBin: 'gh',
    gitBin: 'git',
    githubApp: null,
    runnerName: 'self-hosted-mac',
    runnerLabel: 'agent:runner',
    relay: null,
  };
}

type Overrides = Partial<Omit<RunnerConfig, 'claude' | 'githubApp' | 'relay'>> & {
  claude?: Partial<RunnerConfig['claude']>;
  githubApp?: Partial<GitHubAppConfig> | null;
  relay?: Partial<RelayConfig> | null;
};

/**
 * Loads `<stateDir>/config.json` over the defaults. The state dir is
 * `$HBW_RUNNER_STATE_DIR`, or ~/Library/Application Support/hey-bible-world-runner.
 */
export async function loadConfig(env: NodeJS.ProcessEnv = process.env): Promise<RunnerConfig> {
  const stateDir = env.HBW_RUNNER_STATE_DIR || DEFAULT_STATE_DIR;
  const base = defaultConfig(stateDir);
  const file = join(stateDir, 'config.json');
  const text = await ifExists(readFile(file, 'utf8'));
  return text === undefined ? base : mergeConfig(base, parseOverrides(text, file));
}

function parseOverrides(text: string, file: string): Overrides {
  try {
    return JSON.parse(text) as Overrides;
  } catch (error) {
    throw new Error(`${file} is not valid JSON: ${(error as Error).message}`);
  }
}

export function mergeConfig(base: RunnerConfig, overrides: Overrides): RunnerConfig {
  const config: RunnerConfig = {
    ...base,
    ...overrides,
    claude: { ...base.claude, ...overrides.claude },
    githubApp: overrides.githubApp ? githubAppConfig(overrides.githubApp) : base.githubApp,
    relay: overrides.relay ? relayConfig(overrides.relay) : base.relay,
    stateDir: base.stateDir,
  };
  if (overrides.stateDir && overrides.stateDir !== base.stateDir) {
    throw new Error('Set the state dir with HBW_RUNNER_STATE_DIR, not in config.json (config.json lives inside it).');
  }
  if (!Number.isInteger(config.concurrency) || config.concurrency < 1) {
    throw new Error(`concurrency must be a positive integer, got ${String(config.concurrency)}`);
  }
  if (config.lockTtlMinutes <= config.runTimeoutMinutes) {
    throw new Error('lockTtlMinutes must be greater than runTimeoutMinutes, or a live run could lose its lock.');
  }
  return config;
}

function githubAppConfig(raw: Partial<GitHubAppConfig>): GitHubAppConfig {
  if (raw.appId === undefined || raw.appId === '') throw new Error('githubApp.appId is required.');
  if (raw.installationId !== undefined && !Number.isInteger(raw.installationId)) {
    throw new Error(`githubApp.installationId must be an integer, got ${String(raw.installationId)}`);
  }
  return {
    appId: raw.appId,
    ...(raw.installationId !== undefined ? { installationId: raw.installationId } : {}),
    privateKeyPath: raw.privateKeyPath ?? DEFAULT_PRIVATE_KEY_PATH,
  };
}

function relayConfig(raw: Partial<RelayConfig>): RelayConfig {
  const url = URL.parse(raw.url ?? '');
  const local = url?.protocol === 'ws:' && ['localhost', '127.0.0.1'].includes(url.hostname);
  if (!url || (url.protocol !== 'wss:' && !local)) {
    throw new Error(`relay.url must be a wss:// address, got ${String(raw.url)}. The token would travel unencrypted otherwise.`);
  }
  return { url: url.href, tokenPath: raw.tokenPath ?? DEFAULT_RELAY_TOKEN_PATH };
}

export const paths = (config: RunnerConfig) => ({
  runs: join(config.stateDir, 'runs.jsonl'),
  locks: join(config.stateDir, 'locks'),
  jobs: join(config.stateDir, 'jobs'),
  pause: join(config.stateDir, 'paused'),
  githubApp: join(config.stateDir, 'github-app'),
  tickLog: join(config.logDir, 'tick.log'),
  listenLog: join(config.logDir, 'listen.log'),
});
