import { createVerify, generateKeyPairSync } from 'node:crypto';
import { readdir, readFile, stat, writeFile } from 'node:fs/promises';
import { join } from 'node:path';
import { describe, expect, it } from 'bun:test';
import { appJwt, credentialHelperReply, GitHubApp, REFRESH_MARGIN_MS } from '../../src/runner/github-app.js';
import { tempDir } from './fakes.js';

const { privateKey, publicKey } = generateKeyPairSync('rsa', {
  modulusLength: 2048,
  privateKeyEncoding: { type: 'pkcs8', format: 'pem' },
  publicKeyEncoding: { type: 'spki', format: 'pem' },
});

const decode = (part: string) => JSON.parse(Buffer.from(part, 'base64url').toString('utf8'));

describe('appJwt', () => {
  it('is an RS256 JWT with iat a minute back, exp 9 minutes ahead and the app id as issuer, signed by the key', () => {
    const jwt = appJwt('12345', privateKey, 1_800_000_000);
    const [header, payload, signature] = jwt.split('.');
    expect(decode(header!)).toEqual({ alg: 'RS256', typ: 'JWT' });
    expect(decode(payload!)).toEqual({ iat: 1_800_000_000 - 60, exp: 1_800_000_000 + 540, iss: 12345 });
    const ok = createVerify('RSA-SHA256').update(`${header}.${payload}`).verify(publicKey, Buffer.from(signature!, 'base64url'));
    expect(ok).toBe(true);
    // Tampering breaks the signature.
    const forged = Buffer.from(JSON.stringify({ iat: 0, exp: 9e9, iss: 12345 })).toString('base64url');
    expect(createVerify('RSA-SHA256').update(`${header}.${forged}`).verify(publicKey, Buffer.from(signature!, 'base64url'))).toBe(false);
  });

  it('keeps a client id issuer as a string', () => {
    expect(decode(appJwt('Iv23liAbc', privateKey, 100).split('.')[1]!).iss).toBe('Iv23liAbc');
  });
});

interface Call {
  method: string;
  url: string;
  auth: string;
  body: unknown;
}

/** A fake GitHub API. Each handler returns [status, body]. */
function fakeApi(handlers: Record<string, (call: Call) => [number, unknown]>) {
  const calls: Call[] = [];
  const fetch = (async (url: string, init: RequestInit) => {
    const headers = init.headers as Record<string, string>;
    const call = { method: init.method ?? 'GET', url: url.replace('https://api.github.com', ''), auth: headers.Authorization ?? '', body: init.body ? JSON.parse(String(init.body)) : undefined };
    calls.push(call);
    const handler = handlers[`${call.method} ${call.url}`];
    const [status, body] = handler ? handler(call) : [404, { message: 'Not Found' }];
    return new Response(JSON.stringify(body), { status, headers: { 'content-type': 'application/json' } });
  }) as unknown as typeof globalThis.fetch;
  return { fetch, calls };
}

let minted = 0;
const tokenHandler = (clock: { now: number }) => (): [number, unknown] => {
  minted++;
  return [201, { token: `ghs_token${minted}`, expires_at: new Date(clock.now + 60 * 60_000).toISOString(), permissions: { contents: 'write', metadata: 'read' } }];
};

async function setup(handlers: Record<string, (call: Call) => [number, unknown]> = {}, appExtra: { installationId?: number } = {}) {
  const dir = await tempDir();
  const keyPath = join(dir, 'app.pem');
  await writeFile(keyPath, privateKey);
  const clock = { now: Date.parse('2026-12-14T12:00:00Z') };
  const api = fakeApi({
    'GET /orgs/Hey-Bible/installation': () => [200, { id: 777 }],
    'POST /app/installations/777/access_tokens': tokenHandler(clock),
    'POST /app/installations/42/access_tokens': tokenHandler(clock),
    'GET /app': () => [200, { slug: 'bezalel' }],
    'GET /users/bezalel%5Bbot%5D': () => [200, { id: 9001, login: 'bezalel[bot]' }],
    ...handlers,
  });
  const sleeps: number[] = [];
  const cacheDir = join(dir, 'state', 'github-app');
  const app = new GitHubApp({ appId: 12345, privateKeyPath: keyPath, ...appExtra }, 'Hey-Bible/hey-bible-world', cacheDir, {
    fetch: api.fetch,
    now: () => clock.now,
    sleep: async (ms) => {
      sleeps.push(ms);
    },
  });
  return { app, api, clock, cacheDir, sleeps };
}

describe('GitHubApp', () => {
  it('looks up the installation from the repo owner, mints a token with the app JWT and caches both with mode 0600', async () => {
    const { app, api, cacheDir } = await setup();
    const token = await app.token();
    expect(token).toMatchObject({ installationId: 777, repositories: ['hey-bible-world'], permissions: { contents: 'write' } });
    expect(token.token).toMatch(/^ghs_token\d+$/);
    expect(api.calls[1]!.body).toEqual({ repositories: ['hey-bible-world'] });
    expect(api.calls.map((c) => `${c.method} ${c.url}`)).toEqual(['GET /orgs/Hey-Bible/installation', 'POST /app/installations/777/access_tokens']);
    for (const call of api.calls) {
      expect(call.auth).toMatch(/^Bearer [\w-]+\.[\w-]+\.[\w-]+$/);
      expect(decode(call.auth.slice(7).split('.')[1]!).iss).toBe(12345);
    }
    const files = await readdir(cacheDir);
    expect(files).toHaveLength(2);
    for (const file of files) {
      expect((await stat(join(cacheDir, file))).mode & 0o777).toBe(0o600);
    }
    expect((await stat(cacheDir)).mode & 0o777).toBe(0o700);
  });

  it('uses a configured installation id without looking it up', async () => {
    const { app, api } = await setup({}, { installationId: 42 });
    expect((await app.token()).installationId).toBe(42);
    expect(api.calls.map((c) => c.url)).toEqual(['/app/installations/42/access_tokens']);
  });

  it('reuses the cached token until fewer than 10 minutes remain, then mints a new one', async () => {
    const { app, api, clock } = await setup();
    const first = await app.token();
    clock.now += 49 * 60_000; // 11 minutes left
    expect((await app.token()).token).toBe(first.token);
    clock.now += 2 * 60_000; // 9 minutes left
    const second = await app.token();
    expect(second.token).not.toBe(first.token);
    expect(Date.parse(second.expiresAt) - clock.now).toBeGreaterThan(REFRESH_MARGIN_MS);
    expect(api.calls.filter((c) => c.method === 'POST')).toHaveLength(2);
    // The installation lookup happened once.
    expect(api.calls.filter((c) => c.url.startsWith('/orgs/'))).toHaveLength(1);
  });

  it('shares its cache across instances (one per git or gh call)', async () => {
    const { app, api, cacheDir, clock } = await setup();
    const first = await app.token();
    const again = new GitHubApp(app.app, app.repo, cacheDir, { fetch: api.fetch, now: () => clock.now });
    expect((await again.token()).token).toBe(first.token);
    expect(api.calls.filter((c) => c.method === 'POST')).toHaveLength(1);
  });

  it('ignores a cached token from another app', async () => {
    const { app, cacheDir } = await setup();
    await app.token();
    const file = join(cacheDir, (await readdir(cacheDir)).find((name) => name.startsWith('token-'))!);
    const cached = JSON.parse(await readFile(file, 'utf8'));
    await writeFile(file, JSON.stringify({ ...cached, appId: '999', token: 'ghs_other' }));
    expect((await app.token()).token).not.toBe('ghs_other');
  });

  it('replaces a damaged cache file instead of failing on it forever', async () => {
    const { app, cacheDir } = await setup();
    await app.token();
    const file = join(cacheDir, (await readdir(cacheDir)).find((name) => name.startsWith('token-'))!);
    await writeFile(file, '{"token":"ghs_cut');
    const { token } = await app.token();
    expect(JSON.parse(await readFile(file, 'utf8')).token).toBe(token);
  });

  it('reports the status when an error response is not JSON', async () => {
    const { app } = await setup();
    const fetch = (async () => new Response('<html>blocked</html>', { status: 403, statusText: 'Forbidden' })) as unknown as typeof globalThis.fetch;
    const behindProxy = new GitHubApp(app.app, app.repo, join(await tempDir(), 'cache'), { fetch });
    await expect(behindProxy.token()).rejects.toThrow('returned 403: Forbidden');
  });

  it('limits a token to this repo plus the extra ones, and never reuses a wider token for a narrower request', async () => {
    const { app, api } = await setup();
    const wide = await app.token(['hey-bible-web']);
    expect(wide.repositories).toEqual(['hey-bible-web', 'hey-bible-world']);
    const narrow = await app.token();
    expect(narrow.token).not.toBe(wide.token);
    expect(narrow.repositories).toEqual(['hey-bible-world']);
    expect((await app.token(['hey-bible-web', 'hey-bible-world'])).token).toBe(wide.token);
    expect(api.calls.filter((c) => c.method === 'POST').map((c) => c.body)).toEqual([
      { repositories: ['hey-bible-web', 'hey-bible-world'] },
      { repositories: ['hey-bible-world'] },
    ]);
    await expect(app.token(['../other'])).rejects.toThrow('Not a repository name');
  });

  it('retries 5xx responses with backoff, and reports 4xx without the token or key', async () => {
    let failures = 2;
    const { app, sleeps } = await setup({
      'GET /orgs/Hey-Bible/installation': () => (failures-- > 0 ? [502, { message: 'Bad gateway' }] : [200, { id: 777 }]),
    });
    await app.token();
    expect(sleeps).toEqual([1000, 2000]);

    const denied = await setup({ 'POST /app/installations/777/access_tokens': () => [401, { message: 'A JSON web token could not be decoded' }] });
    const error = await denied.app.token().catch((e: Error) => e);
    expect((error as Error).message).toBe('POST /app/installations/777/access_tokens returned 401: A JSON web token could not be decoded');
    expect((error as Error).message).not.toContain('PRIVATE KEY');
  });

  it('says which key file it could not read, without its contents', async () => {
    const { app, cacheDir, api } = await setup();
    const missing = new GitHubApp({ ...app.app, privateKeyPath: '/nonexistent/app.pem' }, app.repo, cacheDir, { fetch: api.fetch });
    await expect(missing.token()).rejects.toThrow('Could not read the GitHub App private key at /nonexistent/app.pem: ENOENT');
  });

  it('derives the bot identity from the app slug and caches it', async () => {
    const { app, api } = await setup();
    const bot = await app.botIdentity();
    expect(bot).toEqual({ slug: 'bezalel', login: 'bezalel[bot]', id: 9001, name: 'bezalel[bot]', email: '9001+bezalel[bot]@users.noreply.github.com' });
    const userCall = api.calls.find((c) => c.url.startsWith('/users/'))!;
    expect(userCall.auth).toMatch(/^token ghs_token\d+$/);
    const before = api.calls.length;
    expect(await app.botIdentity()).toEqual(bot);
    expect(api.calls.length).toBe(before);
  });

  it('check reports the installation, permissions, repo access and expiry but never the token', async () => {
    const { app } = await setup({
      'GET /installation/repositories?per_page=100': () => [200, { repositories: [{ full_name: 'Hey-Bible/hey-bible-world' }] }],
      'GET /repos/Hey-Bible/hey-bible-world': () => [200, { full_name: 'Hey-Bible/hey-bible-world' }],
    });
    const report = await app.check();
    expect(report).toContain('Installation:  777 on Hey-Bible\nToken reaches: Hey-Bible/hey-bible-world\n');
    expect(report).toContain('contents:write, metadata:read');
    expect(report).toContain('Repo Hey-Bible/hey-bible-world: yes');
    expect(report).toContain('bezalel[bot] <9001+bezalel[bot]@users.noreply.github.com>');
    expect(report).toContain('in 60 minutes');
    expect(report).not.toMatch(/ghs_/);
  });
});

describe('credentialHelperReply', () => {
  const token = async () => 'ghs_secret';

  it('answers get for https://github.com with x-access-token and the token', async () => {
    expect(await credentialHelperReply('get', 'protocol=https\nhost=github.com\npath=Hey-Bible/hey-bible-world.git\n\n', token)).toBe(
      'username=x-access-token\npassword=ghs_secret\n',
    );
  });

  it('says nothing for other hosts, other protocols, store and erase, and does not mint a token for them', async () => {
    let asked = 0;
    const counting = async () => {
      asked++;
      return 'ghs_secret';
    };
    expect(await credentialHelperReply('get', 'protocol=https\nhost=gitlab.com\n', counting)).toBe('');
    expect(await credentialHelperReply('get', 'protocol=http\nhost=github.com\n', counting)).toBe('');
    expect(await credentialHelperReply('store', 'protocol=https\nhost=github.com\nusername=x\npassword=y\n', counting)).toBe('');
    expect(await credentialHelperReply('erase', 'protocol=https\nhost=github.com\n', counting)).toBe('');
    expect(asked).toBe(0);
  });
});
