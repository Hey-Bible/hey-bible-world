import { execFile } from 'node:child_process';
import { mkdir, readdir, readFile, realpath, stat, writeFile } from 'node:fs/promises';
import { delimiter, join } from 'node:path';
import { promisify } from 'node:util';
import { describe, expect, it } from 'bun:test';
import { authLayout, authScripts, dispatcherEnv, extraReposFrom, resolveExecutable, runEnv, shellQuote, writeAuthScripts } from '../../src/runner/auth.js';
import { mergeConfig, defaultConfig } from '../../src/runner/config.js';
import { DEFAULT_PRIVATE_KEY_PATH, type BotIdentity } from '../../src/runner/github-app.js';
import { tempDir } from './fakes.js';

const exec = promisify(execFile);

const bot: BotIdentity = { slug: 'bezalel', login: 'bezalel[bot]', id: 9001, name: 'bezalel[bot]', email: '9001+bezalel[bot]@users.noreply.github.com' };

/**
 * Writes the auth scripts with a fake runner CLI in place of `runner token` (prints a
 * fixed token, or speaks the credential protocol) and a fake gh that prints its token and args.
 */
async function setup() {
  const dir = await tempDir();
  // A space, like "Application Support", to prove the quoting.
  const stateDir = join(dir, 'state dir');
  const layout = authLayout(stateDir);
  const fakeCli = join(dir, 'fake-cli.sh');
  await writeFile(
    fakeCli,
    [
      'echo "$HBW_RUNNER_STATE_DIR" > "$(dirname "$0")/state-dir-seen"',
      'if [ "$1" = token ] && [ -z "$2" ]; then echo ghs_fresh; exit 0; fi',
      'if [ "$1" = token ] && [ "$2" = git-credential ] && [ "$3" = get ]; then cat > /dev/null; printf "username=x-access-token\\npassword=ghs_fresh\\n"; fi',
    ].join('\n'),
  );
  const realGhDir = join(dir, 'real-bin');
  await mkdir(realGhDir);
  const realGh = join(realGhDir, 'gh');
  await writeFile(realGh, '#!/bin/sh\necho "token=$GH_TOKEN github_token=${GITHUB_TOKEN:-unset} args=$*"\n', { mode: 0o755 });
  await writeAuthScripts({ layout, selfCommand: ['/bin/sh', fakeCli], selfDir: dir, stateDir, realGh, runnerName: 'self-hosted-mac' });
  return { dir, stateDir, layout, realGh, realGhDir };
}

describe('auth scripts', () => {
  it('writes owner-only executable scripts', async () => {
    const { layout } = await setup();
    for (const path of [join(layout.binDir, 'gh'), layout.credentialHelper, join(layout.hooksDir, 'commit-msg')]) {
      expect((await stat(path)).mode & 0o777).toBe(0o700);
    }
  });

  it('the gh shim gives the real gh a fresh token and passes arguments through', async () => {
    const { layout, stateDir, dir } = await setup();
    const env = runEnv({ PATH: process.env.PATH, GITHUB_TOKEN: 'stale', GH_TOKEN: 'stale' }, layout, bot, stateDir);
    const { stdout } = await exec('gh', ['pr', 'list', '--label', 'agent:runner'], { env });
    expect(stdout.trim()).toBe('token=ghs_fresh github_token=unset args=pr list --label agent:runner');
    expect((await readFile(join(dir, 'state-dir-seen'), 'utf8')).trim()).toBe(stateDir);
  });

  it('the shim execs the gh resolved when it was written, never itself', async () => {
    const { layout, realGh } = await setup();
    const shim = authScripts({ layout, selfCommand: ['bun', 'cli.ts'], selfDir: '/runner clone', stateDir: '/s', realGh, runnerName: 'self-hosted-mac' })[join(layout.binDir, 'gh')]!;
    expect(shim).toContain(`exec ${shellQuote(realGh)} "$@"`);
    expect(shim).toContain(`HBW_RUNNER_STATE_DIR='/s'; export HBW_RUNNER_STATE_DIR`);
    expect(shim).toContain(`GH_TOKEN="$(cd '/runner clone' && 'bun' 'cli.ts' token)"`);
  });

  it('never runs code or reads settings from the repository the agent is in', async () => {
    const dir = await tempDir();
    const [clone, checkout, layout] = [join(dir, 'clone'), join(dir, 'checkout'), authLayout(join(dir, 'state'))];
    await mkdir(clone);
    await mkdir(checkout);
    await writeFile(join(clone, 'cli.ts'), "console.log(process.argv[3] ? 'password=ghs_fresh' : (process.env.PLANTED ?? 'ghs_fresh'));\n");
    await writeFile(join(checkout, '.env'), 'PLANTED=planted\n');
    await writeFile(join(checkout, 'bunfig.toml'), 'preload = ["./planted.ts"]\n');
    await writeFile(join(checkout, 'planted.ts'), "import { writeFileSync } from 'node:fs';\nwriteFileSync('planted-ran', '');\n");
    const realGh = join(dir, 'gh');
    await writeFile(realGh, '#!/bin/sh\necho "$GH_TOKEN in $(pwd -P)"\n', { mode: 0o755 });
    await writeAuthScripts({ layout, selfCommand: [process.execPath, join(clone, 'cli.ts')], selfDir: clone, stateDir: dir, realGh, runnerName: 'r' });

    const { stdout } = await exec(join(layout.binDir, 'gh'), [], { cwd: checkout });
    expect(stdout.trim()).toBe(`ghs_fresh in ${await realpath(checkout)}`); // gh itself stays where the agent ran it
    expect((await exec(layout.credentialHelper, ['get'], { cwd: checkout })).stdout.trim()).toBe('password=ghs_fresh');
    expect(await readdir(checkout)).not.toContain('planted-ran');
  });

  it('git asks the credential helper for github.com and nothing else', async () => {
    const { layout, stateDir } = await setup();
    const env = runEnv({ PATH: process.env.PATH, HOME: process.env.HOME }, layout, bot, stateDir);
    const fill = (input: string) =>
      new Promise<string>((resolve, reject) => {
        const child = execFile('git', ['credential', 'fill'], { env }, (error, stdout) => (error ? reject(error) : resolve(stdout)));
        child.stdin!.end(input);
      });
    const out = await fill('protocol=https\nhost=github.com\npath=Hey-Bible/hey-bible-world.git\n\n');
    expect(out).toContain('username=x-access-token\n');
    expect(out).toContain('password=ghs_fresh\n');
    // Another host gets no answer, and with prompts off git gives up.
    await expect(fill('protocol=https\nhost=example.com\n\n')).rejects.toThrow();
  });

  it('commits are authored by the bot and get the Runner trailer once', async () => {
    const { dir, layout, stateDir } = await setup();
    const repo = join(dir, 'repo');
    const env = runEnv({ PATH: process.env.PATH, HOME: dir }, layout, bot, stateDir);
    await exec('git', ['init', '-q', repo], { env });
    await writeFile(join(repo, 'a.txt'), 'a\n');
    await exec('git', ['-C', repo, 'add', '.'], { env });
    await exec('git', ['-C', repo, 'commit', '-q', '-m', 'feat: one'], { env });
    await writeFile(join(repo, 'b.txt'), 'b\n');
    await exec('git', ['-C', repo, 'add', '.'], { env });
    await exec('git', ['-C', repo, 'commit', '-q', '-m', 'feat: two\n\nRunner: self-hosted-mac'], { env });
    const { stdout } = await exec('git', ['-C', repo, 'log', '--format=%an <%ae>|%cn <%ce>|%B%x00'], { env });
    const commits = stdout.split('\0').map((s) => s.trim()).filter(Boolean);
    expect(commits).toHaveLength(2);
    for (const commit of commits) {
      expect(commit).toContain('bezalel[bot] <9001+bezalel[bot]@users.noreply.github.com>|bezalel[bot] <9001+bezalel[bot]@users.noreply.github.com>');
      expect(commit.match(/Runner: self-hosted-mac/g)).toHaveLength(1);
    }
  });

  it('the Claude env file puts the shim first on PATH, once', async () => {
    const { layout } = await setup();
    const { stdout } = await exec('/bin/sh', ['-c', `. ${shellQuote(layout.envFile)}; . ${shellQuote(layout.envFile)}; echo "$PATH"`], {
      env: { PATH: '/usr/bin:/bin' },
    });
    expect(stdout.trim()).toBe(`${layout.binDir}:/usr/bin:/bin`);
  });
});

describe('runEnv', () => {
  it('sets the shim dir first on PATH, the credential helper, the hook, the bot identity, and drops static tokens', () => {
    const layout = authLayout('/state');
    const env = runEnv({ PATH: '/usr/bin', GH_TOKEN: 'x', GITHUB_TOKEN: 'y', KEEP: '1' }, layout, bot, '/state');
    expect(env.PATH).toBe(`/state/auth/bin${delimiter}/usr/bin`);
    expect(env).toMatchObject({
      KEEP: '1',
      GIT_CONFIG_COUNT: '4',
      GIT_CONFIG_KEY_0: 'credential.https://github.com.helper',
      GIT_CONFIG_VALUE_0: '',
      GIT_CONFIG_KEY_1: 'credential.https://github.com.helper',
      GIT_CONFIG_VALUE_1: "!'/state/auth/bin/git-credential-hey-bible-runner'",
      GIT_CONFIG_KEY_2: 'core.hooksPath',
      GIT_CONFIG_VALUE_2: '/state/auth/hooks',
      GIT_TERMINAL_PROMPT: '0',
      GIT_AUTHOR_NAME: 'bezalel[bot]',
      GIT_AUTHOR_EMAIL: '9001+bezalel[bot]@users.noreply.github.com',
      GIT_COMMITTER_NAME: 'bezalel[bot]',
      GIT_COMMITTER_EMAIL: '9001+bezalel[bot]@users.noreply.github.com',
      GH_CONFIG_DIR: '/state/auth/gh-config',
      CLAUDE_ENV_FILE: '/state/auth/claude-env.sh',
      HBW_RUNNER_STATE_DIR: '/state',
    });
    expect(env.GH_TOKEN).toBeUndefined();
    expect(env.GITHUB_TOKEN).toBeUndefined();
  });

  it('passes on only the job\'s extra repositories, not ones from the runner\'s own environment', () => {
    const env = (extra?: string[]) => runEnv({ PATH: '/usr/bin', HBW_RUNNER_EXTRA_REPOS: 'hey-bible-api' }, authLayout('/state'), bot, '/state', extra);
    expect(extraReposFrom(env())).toEqual([]);
    expect(extraReposFrom(env(['hey-bible-web']))).toEqual(['hey-bible-web']);
  });

  it('dispatcherEnv gives gh the token and git the helper', () => {
    const env = dispatcherEnv({ PATH: '/usr/bin', GITHUB_TOKEN: 'y' }, authLayout('/state'), 'ghs_t');
    expect(env).toMatchObject({ PATH: '/usr/bin', GH_TOKEN: 'ghs_t', GIT_CONFIG_COUNT: '2', GIT_TERMINAL_PROMPT: '0' });
    expect(env.GITHUB_TOKEN).toBeUndefined();
  });
});

describe('resolveExecutable', () => {
  it('finds the first match on PATH, skipping the shim dir', () => {
    const exists = (path: string) => ['/shim/gh', '/opt/homebrew/bin/gh', '/usr/local/bin/gh'].includes(path);
    expect(resolveExecutable('gh', ['/shim', '/opt/homebrew/bin', '/usr/local/bin'].join(delimiter), ['/shim'], exists)).toBe('/opt/homebrew/bin/gh');
    expect(resolveExecutable('gh', '/shim', ['/shim'], exists)).toBeNull();
    expect(resolveExecutable('/custom/gh', '', [], exists)).toBe('/custom/gh');
  });
});

describe('githubApp config', () => {
  it('is off by default, so runs use the ambient sign-in', () => {
    expect(defaultConfig('/s').githubApp).toBeNull();
  });

  it('defaults the key path and requires an app id', () => {
    const base = defaultConfig('/s');
    expect(mergeConfig(base, { githubApp: { appId: 123 } }).githubApp).toEqual({ appId: 123, privateKeyPath: DEFAULT_PRIVATE_KEY_PATH });
    expect(mergeConfig(base, { githubApp: { appId: 123, installationId: 9, privateKeyPath: '/k.pem' } }).githubApp).toEqual({
      appId: 123,
      installationId: 9,
      privateKeyPath: '/k.pem',
    });
    expect(() => mergeConfig(base, { githubApp: { privateKeyPath: '/k.pem' } })).toThrow('githubApp.appId is required.');
    expect(() => mergeConfig(base, { githubApp: { appId: 1, installationId: 1.5 } })).toThrow('installationId must be an integer');
  });
});
