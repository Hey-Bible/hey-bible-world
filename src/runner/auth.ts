import { accessSync, constants } from 'node:fs';
import { chmod, mkdir, readFile, rename, writeFile } from 'node:fs/promises';
import { delimiter, isAbsolute, join, resolve } from 'node:path';
import { ifExists } from '../files.js';
import type { BotIdentity } from './github-app.js';

/**
 * How runs authenticate when `githubApp` is configured. The runner writes a few small
 * scripts into a runner-owned folder and points the agent's environment at them:
 *
 * - `gh`: a shim, first on PATH, that sets GH_TOKEN from the token helper and execs the real gh;
 * - `git-credential-hey-bible-runner`: a git credential helper for https://github.com;
 * - `hooks/commit-msg`: adds the `Runner: <name>` trailer to every commit;
 * - `claude-env.sh`: sourced by Claude Code before each Bash command (CLAUDE_ENV_FILE), so
 *   the shim stays first on PATH even if a shell profile reorders it.
 *
 * The token helper is the runner's own CLI (`runner token`), so tokens refresh during long runs.
 */

/** Tells `runner token` which other repositories this run's token covers: names, comma-separated. */
export const EXTRA_REPOS_VAR = 'HBW_RUNNER_EXTRA_REPOS';

export const extraReposFrom = (env: NodeJS.ProcessEnv): string[] => (env[EXTRA_REPOS_VAR] ?? '').split(',').filter(Boolean);

export interface AuthLayout {
  /** Holds the gh shim and the credential helper. Goes first on the run's PATH. */
  binDir: string;
  hooksDir: string;
  /** An empty gh config dir, so a gh that bypasses the shim has no sign-in to fall back on. */
  ghConfigDir: string;
  envFile: string;
  credentialHelper: string;
}

export function authLayout(stateDir: string): AuthLayout {
  const root = join(stateDir, 'auth');
  const binDir = join(root, 'bin');
  return {
    binDir,
    hooksDir: join(root, 'hooks'),
    ghConfigDir: join(root, 'gh-config'),
    envFile: join(root, 'claude-env.sh'),
    credentialHelper: join(binDir, 'git-credential-hey-bible-runner'),
  };
}

/** Quotes a string for POSIX sh. */
export function shellQuote(value: string): string {
  return `'${value.replace(/'/g, `'\\''`)}'`;
}

/**
 * Finds an executable on PATH, skipping `excludeDirs` (the shim's own folder, so the shim
 * never execs itself). A name with a slash is returned as an absolute path.
 */
export function resolveExecutable(name: string, pathEnv: string | undefined, excludeDirs: string[] = [], isExecutable = canExecute): string | null {
  if (name.includes('/')) return isAbsolute(name) ? name : resolve(name);
  const excluded = new Set(excludeDirs.map((d) => resolve(d)));
  for (const dir of (pathEnv ?? '').split(delimiter)) {
    if (!dir || excluded.has(resolve(dir))) continue;
    const candidate = join(dir, name);
    if (isExecutable(candidate)) return candidate;
  }
  return null;
}

function canExecute(path: string): boolean {
  try {
    accessSync(path, constants.X_OK);
    return true;
  } catch (error) {
    // Missing, not executable, or a PATH entry that is not a folder.
    if (['ENOENT', 'EACCES', 'ENOTDIR'].includes((error as NodeJS.ErrnoException).code ?? '')) return false;
    throw error;
  }
}

export interface ScriptOptions {
  layout: AuthLayout;
  /** The command that runs the runner CLI, e.g. [bun, /path/to/cli.ts]. `token` and its arguments are appended. */
  selfCommand: string[];
  /**
   * The folder the scripts run `selfCommand` in. Bun loads `.env` and runs the preloads in
   * `bunfig.toml` from the folder it starts in, and git and gh run inside whatever repository
   * the agent checked out. Starting there would let a pull request run code in the sign-in process.
   */
  selfDir: string;
  stateDir: string;
  /** The real gh, resolved when the scripts are written. */
  realGh: string;
  /** The value of the `Runner:` commit trailer. */
  runnerName: string;
}

/** The scripts' contents, by path. Pure, so tests can check them without writing files. */
export function authScripts(options: ScriptOptions): Record<string, string> {
  const { layout, selfCommand, selfDir, stateDir, realGh, runnerName } = options;
  const cd = `cd ${shellQuote(selfDir)}`;
  const self = `${selfCommand.map(shellQuote).join(' ')} token`;
  const stateLine = `HBW_RUNNER_STATE_DIR=${shellQuote(stateDir)}; export HBW_RUNNER_STATE_DIR`;
  const gh = [
    '#!/bin/sh',
    '# Written by the Hey Bible World runner. Gives gh a fresh GitHub App installation token on every call.',
    stateLine,
    `GH_TOKEN="$(${cd} && ${self})" || { echo "gh shim: could not get a GitHub App token" >&2; exit 1; }`,
    'export GH_TOKEN',
    'unset GITHUB_TOKEN',
    `exec ${shellQuote(realGh)} "$@"`,
    '',
  ].join('\n');
  const credential = [
    '#!/bin/sh',
    '# Written by the Hey Bible World runner. A git credential helper for https://github.com.',
    stateLine,
    `${cd} && exec ${self} git-credential "$@"`,
    '',
  ].join('\n');
  const commitMsg = [
    '#!/bin/sh',
    '# Written by the Hey Bible World runner. Adds the runner trailer to every commit.',
    `git interpret-trailers --in-place --if-exists addIfDifferent --trailer ${shellQuote(`Runner: ${runnerName}`)} "$1"`,
    '',
  ].join('\n');
  const bin = shellQuote(layout.binDir);
  const envFile = [
    '# Written by the Hey Bible World runner. Claude Code sources this before each Bash command.',
    `case "$PATH" in ${bin}:*) ;; *) PATH=${bin}:"$PATH"; export PATH ;; esac`,
    '',
  ].join('\n');
  return {
    [join(layout.binDir, 'gh')]: gh,
    [layout.credentialHelper]: credential,
    [join(layout.hooksDir, 'commit-msg')]: commitMsg,
    [layout.envFile]: envFile,
  };
}

export async function writeAuthScripts(options: ScriptOptions): Promise<void> {
  const { layout } = options;
  for (const dir of [layout.binDir, layout.hooksDir, layout.ghConfigDir]) await mkdir(dir, { recursive: true, mode: 0o700 });
  for (const [path, contents] of Object.entries(authScripts(options))) {
    if ((await ifExists(readFile(path, 'utf8'))) === contents) continue;
    // Write and rename, so a run calling the script while another rewrites it never sees half a file.
    const tmp = `${path}.${process.pid}.tmp`;
    await writeFile(tmp, contents, { mode: 0o700 });
    await chmod(tmp, 0o700);
    await rename(tmp, path);
  }
}

/** GIT_CONFIG_* entries: our helper replaces any other github.com helper (an empty value resets the list, so the keychain is never asked). */
export function gitConfigEnv(entries: [string, string][]): Record<string, string> {
  const env: Record<string, string> = { GIT_CONFIG_COUNT: String(entries.length) };
  entries.forEach(([key, value], i) => {
    env[`GIT_CONFIG_KEY_${i}`] = key;
    env[`GIT_CONFIG_VALUE_${i}`] = value;
  });
  return env;
}

/** Environment for git and gh calls made by the dispatcher itself. */
export function dispatcherEnv(base: NodeJS.ProcessEnv, layout: AuthLayout, token: string): NodeJS.ProcessEnv {
  const env: NodeJS.ProcessEnv = {
    ...base,
    ...gitConfigEnv([
      ['credential.https://github.com.helper', ''],
      ['credential.https://github.com.helper', `!${shellQuote(layout.credentialHelper)}`],
    ]),
    GIT_TERMINAL_PROMPT: '0',
    GH_TOKEN: token,
    GH_CONFIG_DIR: layout.ghConfigDir,
    GH_PROMPT_DISABLED: '1',
  };
  delete env.GITHUB_TOKEN;
  return env;
}

/** Environment for one agent run: shim first on PATH, the credential helper and commit hook, and the bot as author and committer. */
export function runEnv(base: NodeJS.ProcessEnv, layout: AuthLayout, bot: BotIdentity, stateDir: string, extraRepos: string[] = []): NodeJS.ProcessEnv {
  const env: NodeJS.ProcessEnv = {
    ...base,
    PATH: [layout.binDir, base.PATH].filter(Boolean).join(delimiter),
    ...gitConfigEnv([
      ['credential.https://github.com.helper', ''],
      ['credential.https://github.com.helper', `!${shellQuote(layout.credentialHelper)}`],
      ['core.hooksPath', layout.hooksDir],
      ['url.https://github.com/.insteadOf', 'git@github.com:'],
    ]),
    GIT_TERMINAL_PROMPT: '0',
    GIT_AUTHOR_NAME: bot.name,
    GIT_AUTHOR_EMAIL: bot.email,
    GIT_COMMITTER_NAME: bot.name,
    GIT_COMMITTER_EMAIL: bot.email,
    GH_CONFIG_DIR: layout.ghConfigDir,
    GH_PROMPT_DISABLED: '1',
    CLAUDE_ENV_FILE: layout.envFile,
    HBW_RUNNER_STATE_DIR: stateDir,
    // Always set, so a value in the runner's own environment never widens a run.
    [EXTRA_REPOS_VAR]: extraRepos.join(','),
  };
  // The shim sets GH_TOKEN per call; a static one would expire mid-run.
  delete env.GH_TOKEN;
  delete env.GITHUB_TOKEN;
  return env;
}
