import { createHash, createSign } from 'node:crypto';
import { chmod, mkdir, readFile, rename, writeFile } from 'node:fs/promises';
import { homedir } from 'node:os';
import { join } from 'node:path';
import { ifExists } from '../files.js';

/** `githubApp` in config.json. When it is absent the runner uses the ambient `gh` and `git` sign-in. */
export interface GitHubAppConfig {
  /** The app's numeric App ID (or its client ID). */
  appId: number | string;
  /** Looked up from the repository owner's installation when not set. */
  installationId?: number;
  /** The app's private key (PEM). */
  privateKeyPath: string;
}

export const DEFAULT_PRIVATE_KEY_PATH = join(homedir(), '.config', 'hey-bible-world-runner', 'app.pem');

/** A token is reused until fewer than this many milliseconds remain. Runs last up to 2 hours, so every git and gh call asks again. */
export const REFRESH_MARGIN_MS = 10 * 60_000;

/** A GitHub repository name, without the owner. */
export const REPO_NAME = /^(?!\.{1,2}$)[A-Za-z0-9._-]{1,100}$/;

const API = 'https://api.github.com';

export interface InstallationToken {
  token: string;
  /** ISO time. */
  expiresAt: string;
  installationId: number;
  permissions: Record<string, string>;
  /** The repositories the token can reach, by name, sorted. */
  repositories: string[];
}

/** The app's bot user: commits by the runner are authored as this account. */
export interface BotIdentity {
  slug: string;
  login: string;
  id: number;
  name: string;
  email: string;
}

export interface AppDeps {
  fetch?: typeof fetch;
  /** Milliseconds since the epoch. */
  now?: () => number;
  sleep?: (ms: number) => Promise<void>;
  readKey?: (path: string) => Promise<string>;
}

const b64url = (data: string | Buffer) => Buffer.from(data).toString('base64url');

/** An RS256 app JWT: issued a minute in the past to allow for clock drift, valid for 9 minutes (GitHub allows 10). */
export function appJwt(appId: number | string, privateKeyPem: string, nowSeconds: number): string {
  const header = b64url(JSON.stringify({ alg: 'RS256', typ: 'JWT' }));
  const iss = typeof appId === 'number' || /^\d+$/.test(appId) ? Number(appId) : appId;
  const payload = b64url(JSON.stringify({ iat: nowSeconds - 60, exp: nowSeconds + 9 * 60, iss }));
  const signature = createSign('RSA-SHA256').update(`${header}.${payload}`).sign(privateKeyPem);
  return `${header}.${payload}.${b64url(signature)}`;
}

/** Writes a file only its owner can read, atomically, so concurrent readers never see half a file. */
async function writePrivate(path: string, data: string): Promise<void> {
  const tmp = `${path}.${process.pid}.${Math.random().toString(36).slice(2)}.tmp`;
  await writeFile(tmp, data, { mode: 0o600 });
  await chmod(tmp, 0o600);
  await rename(tmp, path);
}

/** Reads a cache file. A damaged one counts as missing, since everything cached here can be looked up again. */
async function readCache<T>(path: string): Promise<T | null> {
  const text = await ifExists(readFile(path, 'utf8'));
  if (text === undefined) return null;
  try {
    return JSON.parse(text) as T;
  } catch (error) {
    if (!(error instanceof SyntaxError)) throw error;
    // Not the error's message: it can quote the file, which may hold a token.
    console.error(`${path} is not valid JSON; looking its contents up again.`);
    return null;
  }
}

/** GitHub's message from an error response, or `fallback` when the body is not GitHub's JSON (a proxy's error page, say). */
function errorMessage(body: string, fallback: string): string {
  try {
    return (JSON.parse(body) as { message?: string } | null)?.message ?? fallback;
  } catch (error) {
    if (!(error instanceof SyntaxError)) throw error;
    return fallback;
  }
}

export class GitHubApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
  }
}

/**
 * Mints and caches installation tokens for the runner's GitHub App. The token, the
 * installation id and the bot identity are cached in `cacheDir` with mode 0600. Nothing
 * here logs the token or the key; errors carry only GitHub's status and message.
 */
export class GitHubApp {
  private readonly fetch: typeof fetch;
  private readonly now: () => number;
  private readonly sleep: (ms: number) => Promise<void>;
  private readonly readKey: (path: string) => Promise<string>;
  private readonly owner: string;

  constructor(
    readonly app: GitHubAppConfig,
    readonly repo: string,
    readonly cacheDir: string,
    deps: AppDeps = {},
  ) {
    this.fetch = deps.fetch ?? globalThis.fetch;
    this.now = deps.now ?? Date.now;
    this.sleep = deps.sleep ?? ((ms) => new Promise((resolve) => setTimeout(resolve, ms)));
    this.readKey = deps.readKey ?? ((path) => readFile(path, 'utf8'));
    const owner = repo.split('/')[0];
    if (!owner) throw new Error(`repo must be owner/name, got ${repo}`);
    this.owner = owner;
  }

  private file(name: string) {
    return join(this.cacheDir, name);
  }

  async jwt(): Promise<string> {
    let key: string;
    try {
      key = await this.readKey(this.app.privateKeyPath);
    } catch (error) {
      throw new Error(`Could not read the GitHub App private key at ${this.app.privateKeyPath}: ${(error as NodeJS.ErrnoException).code ?? 'error'}`);
    }
    return appJwt(this.app.appId, key, Math.floor(this.now() / 1000));
  }

  /** Calls the API, retrying network errors and 5xx responses with backoff. */
  private async request<T>(method: string, path: string, auth: string, body?: unknown): Promise<T> {
    const attempts = 4;
    for (let attempt = 1; ; attempt++) {
      let response: Response;
      try {
        response = await this.fetch(`${API}${path}`, {
          method,
          headers: {
            Accept: 'application/vnd.github+json',
            Authorization: auth,
            'User-Agent': 'hey-bible-world-runner',
            'X-GitHub-Api-Version': '2022-11-28',
            ...(body === undefined ? {} : { 'Content-Type': 'application/json' }),
          },
          ...(body === undefined ? {} : { body: JSON.stringify(body) }),
        });
      } catch (error) {
        if (attempt >= attempts) throw new Error(`${method} ${path} failed: ${(error as Error).message}`);
        await this.sleep(1000 * 2 ** (attempt - 1));
        continue;
      }
      if (response.ok) return (await response.json()) as T;
      if (response.status >= 500 && attempt < attempts) {
        await this.sleep(1000 * 2 ** (attempt - 1));
        continue;
      }
      throw new GitHubApiError(response.status, `${method} ${path} returned ${response.status}: ${errorMessage(await response.text(), response.statusText)}`);
    }
  }

  private async ensureDir() {
    await mkdir(this.cacheDir, { recursive: true, mode: 0o700 });
  }

  /** The configured installation id, else the one cached for this app and owner, else GET /orgs/{owner}/installation. */
  async installationId(): Promise<number> {
    if (this.app.installationId) return this.app.installationId;
    type Cached = { appId: string; owner: string; installationId: number };
    const cached = await readCache<Cached>(this.file('installation.json'));
    if (cached && cached.appId === String(this.app.appId) && cached.owner === this.owner) return cached.installationId;
    const found = await this.request<{ id: number }>('GET', `/orgs/${encodeURIComponent(this.owner)}/installation`, `Bearer ${await this.jwt()}`);
    await this.ensureDir();
    await writePrivate(this.file('installation.json'), JSON.stringify({ appId: String(this.app.appId), owner: this.owner, installationId: found.id }));
    return found.id;
  }

  /**
   * A cached installation token with at least 10 minutes left, or a new one. The app is
   * installed on every repository, so each token is limited to this runner's repository
   * plus `extraRepos` (names in the same organization). Each set of repositories has its own cache file.
   */
  async token(extraRepos: string[] = []): Promise<InstallationToken> {
    const repositories = [...new Set([this.repo.split('/')[1]!, ...extraRepos])].sort();
    const bad = repositories.find((name) => !REPO_NAME.test(name));
    if (bad !== undefined) throw new Error(`Not a repository name: ${JSON.stringify(bad)}`);
    const file = this.file(`token-${createHash('sha256').update(repositories.join(',')).digest('hex').slice(0, 16)}.json`);
    const installationId = await this.installationId();
    type Cached = InstallationToken & { appId: string };
    const cached = await readCache<Cached>(file);
    if (
      cached &&
      cached.appId === String(this.app.appId) &&
      cached.installationId === installationId &&
      cached.repositories.join() === repositories.join() &&
      Date.parse(cached.expiresAt) - this.now() >= REFRESH_MARGIN_MS
    ) {
      const { appId: _, ...token } = cached;
      return token;
    }
    type Raw = { token: string; expires_at: string; permissions?: Record<string, string> };
    const raw = await this.request<Raw>('POST', `/app/installations/${installationId}/access_tokens`, `Bearer ${await this.jwt()}`, { repositories });
    const token: InstallationToken = {
      token: raw.token,
      expiresAt: raw.expires_at,
      installationId,
      permissions: raw.permissions ?? {},
      repositories,
    };
    await this.ensureDir();
    await writePrivate(file, JSON.stringify({ ...token, appId: String(this.app.appId) }));
    return token;
  }

  /** The app's bot user, from GET /app (its slug) and GET /users/<slug>[bot] (its id). Looked up once, then cached. */
  async botIdentity(): Promise<BotIdentity> {
    type Cached = BotIdentity & { appId: string };
    const cached = await readCache<Cached>(this.file('bot.json'));
    if (cached && cached.appId === String(this.app.appId)) {
      const { appId: _, ...bot } = cached;
      return bot;
    }
    const app = await this.request<{ slug: string }>('GET', '/app', `Bearer ${await this.jwt()}`);
    const login = `${app.slug}[bot]`;
    const { token } = await this.token();
    const user = await this.request<{ id: number }>('GET', `/users/${encodeURIComponent(login)}`, `token ${token}`);
    const bot: BotIdentity = { slug: app.slug, login, id: user.id, name: login, email: `${user.id}+${login}@users.noreply.github.com` };
    await this.ensureDir();
    await writePrivate(this.file('bot.json'), JSON.stringify({ ...bot, appId: String(this.app.appId) }));
    return bot;
  }

  /** For `runner token --check`: mints a token and reports what it can reach, never the token itself. */
  async check(extraRepos: string[] = []): Promise<string> {
    const token = await this.token(extraRepos);
    const bot = await this.botIdentity();
    const auth = `token ${token.token}`;
    const repos = await this.request<{ repositories: { full_name: string }[] }>('GET', '/installation/repositories?per_page=100', auth);
    let repoAccess: string;
    try {
      const repo = await this.request<{ full_name: string; permissions?: Record<string, boolean> }>('GET', `/repos/${this.repo}`, auth);
      repoAccess = `yes (${repo.full_name})`;
    } catch (error) {
      if (!(error instanceof GitHubApiError)) throw error;
      repoAccess = `NO: ${error.message}`;
    }
    const minutes = Math.round((Date.parse(token.expiresAt) - this.now()) / 60_000);
    const permissions = Object.entries(token.permissions)
      .map(([name, level]) => `${name}:${level}`)
      .sort()
      .join(', ');
    return [
      `App:           ${this.app.appId} (${bot.slug})`,
      `Installation:  ${token.installationId} on ${this.owner}`,
      `Token reaches: ${repos.repositories.map((r) => r.full_name).join(', ') || '(nothing)'}`,
      `Permissions:   ${permissions || '(none reported)'}`,
      `Repo ${this.repo}: ${repoAccess}`,
      `Commits as:    ${bot.name} <${bot.email}>`,
      `Token expires: ${token.expiresAt} (in ${minutes} minutes)`,
    ].join('\n');
  }
}

/**
 * Answers one git credential helper request. Only `get` for https://github.com gets an
 * answer; anything else (other hosts, `store`, `erase`) gets an empty reply, so git moves on.
 */
export async function credentialHelperReply(action: string, input: string, getToken: () => Promise<string>): Promise<string> {
  if (action !== 'get') return '';
  const fields = new Map<string, string>();
  for (const line of input.split('\n')) {
    const at = line.indexOf('=');
    if (at > 0) fields.set(line.slice(0, at), line.slice(at + 1).trim());
  }
  if (fields.get('protocol') !== 'https' || fields.get('host') !== 'github.com') return '';
  return `username=x-access-token\npassword=${await getToken()}\n`;
}
