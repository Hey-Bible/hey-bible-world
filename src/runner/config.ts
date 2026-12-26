import { readFile } from 'node:fs/promises';
import { homedir } from 'node:os';
import { join, resolve } from 'node:path';
import { ifExists } from '../files.js';
import { DEFAULT_PRIVATE_KEY_PATH, type GitHubAppConfig } from './github-app.js';

export interface RunnerConfig {
  /** GitHub repository, `owner/name`. */
  repo: string;
  /** A clone of the repository. Run worktrees are created from it; the runner never edits its working tree. */
  repoDir: string;
  /** Where each run's git worktree is created. */
  worktreesDir: string;
  /** Holds config.json, worktrees and the GitHub sign-in scripts. */
  stateDir: string;
  /** Holds one transcript and one stderr log per run, plus the runner's own log. */
  logDir: string;
  /** Prompt templates, one `<job type>.md` per agent job type. */
  promptsDir: string;
  /** A file holding the Postgres connection string for the queue. Readable only by the runner's user. */
  databaseUrlPath: string;
  /** A run killed after this long is recorded as timed out. */
  runTimeoutMinutes: number;
  /** At most this many research pull requests are open at once. Applied when research is added to the queue. */
  maxOpenResearchPullRequests: number;
  /** Only pull requests whose branch starts with this are revised. Empty string means every branch in the repo. */
  reviseBranchPrefix: string;
  /** The label that marks issues for the runner. */
  issueLabel: string;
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
  /** Must be at least as new as the database's Postgres. */
  pgDumpBin: string;
  gitBin: string;
  /**
   * Sign in to GitHub as this GitHub App. When null, runs use the ambient `gh` and `git`
   * sign-in of the user the runner runs as.
   */
  githubApp: GitHubAppConfig | null;
  /** Added to every runner commit as a `Runner: <name>` trailer (GitHub App mode adds it with a hook; prompts ask for it too). */
  runnerName: string;
  /** Every pull request the runner opens gets this label. The runner creates it if it is missing. */
  runnerLabel: string;
}

export const DEFAULT_STATE_DIR = join(homedir(), 'Library', 'Application Support', 'hey-bible-world-runner');
export const DEFAULT_LOG_DIR = join(homedir(), 'Library', 'Logs', 'hey-bible-world-runner');

export function defaultConfig(stateDir = DEFAULT_STATE_DIR): RunnerConfig {
  return {
    repo: 'Hey-Bible/hey-bible-world',
    repoDir: process.cwd(),
    worktreesDir: join(stateDir, 'worktrees'),
    stateDir,
    logDir: DEFAULT_LOG_DIR,
    promptsDir: resolve(import.meta.dirname, '..', '..', 'runner', 'prompts'),
    databaseUrlPath: join(homedir(), '.config', 'hey-bible-world-runner', 'database-url'),
    runTimeoutMinutes: 120,
    maxOpenResearchPullRequests: 3,
    reviseBranchPrefix: 'agent/',
    issueLabel: 'agent',
    keepFailedWorktrees: true,
    claude: {
      bin: 'claude',
      model: null,
      permissionMode: 'auto',
      extraArgs: ['--permission-prompts', 'none'],
    },
    ghBin: 'gh',
    pgDumpBin: 'pg_dump',
    gitBin: 'git',
    githubApp: null,
    runnerName: 'self-hosted-mac',
    runnerLabel: 'agent:runner',
  };
}

type Overrides = Partial<Omit<RunnerConfig, 'claude' | 'githubApp'>> & {
  claude?: Partial<RunnerConfig['claude']>;
  githubApp?: Partial<GitHubAppConfig> | null;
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
    stateDir: base.stateDir,
  };
  if (overrides.stateDir && overrides.stateDir !== base.stateDir) {
    throw new Error('Set the state dir with HBW_RUNNER_STATE_DIR, not in config.json (config.json lives inside it).');
  }
  for (const name of ['runTimeoutMinutes', 'maxOpenResearchPullRequests'] as const) {
    if (!Number.isInteger(config[name]) || config[name] < 1) throw new Error(`${name} must be a positive integer, got ${String(config[name])}`);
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

/** The queue's connection string. Agents never get it in their environment. */
export async function databaseUrl({ databaseUrlPath }: RunnerConfig): Promise<string> {
  const text = await ifExists(readFile(databaseUrlPath, 'utf8'));
  if (!text?.trim()) throw new Error(`Put the queue's Postgres connection string in ${databaseUrlPath} (see runner/README.md).`);
  return text.trim();
}

export const backupsDir = (config: RunnerConfig) => join(config.stateDir, 'backups');

export const githubAppDir = (config: RunnerConfig) => join(config.stateDir, 'github-app');
