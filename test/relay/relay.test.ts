import { spawn, type ChildProcess } from 'node:child_process';
import { chmod, mkdir, readFile, writeFile } from 'node:fs/promises';
import { join, resolve } from 'node:path';
import { afterAll, afterEach, beforeAll, describe, expect, it } from 'bun:test';
import type { QueuedEnvelope } from '../../relay/src/envelope.js';
import { ifExists } from '../../src/files.js';
import { tempDir } from '../runner/fakes.js';
import { automateItEvent, automateItWebhook, gitHubWebhook, labeledEvent, reviewEvent, SECRETS, type Webhook } from './webhooks.js';

/** Repeats a check until it passes, then gives its last error. */
async function waitFor(check: () => unknown, { timeout = 1_000, interval = 50 } = {}): Promise<void> {
  const deadline = Date.now() + timeout;
  for (;;) {
    try {
      await check();
      return;
    } catch (error) {
      if (Date.now() >= deadline) throw error;
      await Bun.sleep(interval);
    }
  }
}

// The real Worker in the local Workers runtime (workerd), reached over real HTTP and WebSockets.
const worker = { configPath: resolve(import.meta.dirname, '../../relay/wrangler.jsonc'), secrets: SECRETS };
let server: ChildProcess;
let base: URL;
let calls = 0;

/** Calls one of the functions in server.mjs. */
function callServer(call: string, ...args: unknown[]): Promise<unknown> {
  const id = ++calls;
  return new Promise((done, fail) => {
    const onMessage = (message: { id: number; result?: unknown; error?: string }) => {
      if (message.id !== id) return;
      server.off('message', onMessage);
      if (message.error) fail(new Error(message.error));
      else done(message.result);
    };
    server.on('message', onMessage);
    server.send({ id, call, args });
  });
}

const start = async () => {
  base = new URL(String(await callServer('listen')));
};
beforeAll(async () => {
  server = spawn('node', [join(import.meta.dirname, 'server.mjs'), JSON.stringify({ workers: [worker], className: 'EventQueue' })], {
    env: { ...process.env, WRANGLER_SEND_METRICS: 'false' },
    stdio: ['ignore', 'inherit', 'inherit', 'ipc'],
    serialization: 'json',
  });
  await start();
}, 60_000);
afterEach(async () => {
  await callServer('reset');
  await start();
}, 60_000);
afterAll(async () => {
  await callServer('close');
  server.disconnect();
});

const post = ({ path, headers, body }: Webhook) => fetch(new URL(path, base), { method: 'POST', headers, body });
const status = async (webhook: Webhook) => (await post(webhook)).status;
const connectUrl = () => new URL('/connect', base).href.replace('http', 'ws');

/** A bare WebSocket client that records what the relay sends. */
async function connect(token = SECRETS.LISTENER_TOKEN) {
  const socket = new WebSocket(connectUrl(), { headers: { Authorization: `Bearer ${token}` } } as unknown as string[]);
  const messages: string[] = [];
  socket.onmessage = ({ data }) => messages.push(String(data));
  const closed = new Promise<number>((done) => (socket.onclose = ({ code }) => done(code)));
  await new Promise<void>((done, fail) => {
    socket.onopen = () => done();
    socket.onerror = () => fail(new Error('refused'));
  });
  return {
    socket,
    messages,
    closed,
    events: () => messages.filter((m) => m !== 'pong').map((m) => JSON.parse(m) as QueuedEnvelope),
    ack: (id: number) => socket.send(JSON.stringify({ ack: id })),
    /** Waits for a ping's answer, so everything sent earlier on this socket has arrived. */
    async settle() {
      const before = messages.filter((m) => m === 'pong').length;
      socket.send('ping');
      await waitFor(() => expect(messages.filter((m) => m === 'pong').length).toBeGreaterThan(before));
    },
  };
}

describe('the hooks', () => {
  it('turns unsigned, wrongly signed, altered and stale requests away with 401 and queues nothing', async () => {
    const review = gitHubWebhook('pull_request_review', reviewEvent(30, 1));
    const rejected = automateItWebhook(automateItEvent('task.rejected'));
    const without = (webhook: Webhook, header: string) => ({ ...webhook, headers: { ...webhook.headers, [header]: '' } });

    expect(await status(without(review, 'X-Hub-Signature-256'))).toBe(401);
    expect(await status(without(rejected, 'Automate-It-Signature'))).toBe(401);
    expect(await status(gitHubWebhook('issues', labeledEvent(1), { secret: 'wrong' }))).toBe(401);
    expect(await status(automateItWebhook(automateItEvent('task.rejected'), { secret: 'wrong' }))).toBe(401);
    expect(await status({ ...review, body: review.body.replace('30', '31') })).toBe(401);
    expect(await status({ ...rejected, body: rejected.body.replace('task-1', 'task-2') })).toBe(401);
    // Captured and replayed later, or with the timestamp moved forward to look fresh.
    const old = automateItWebhook(automateItEvent('task.rejected'), { ageSeconds: 301 });
    expect(await status(old)).toBe(401);
    const now = Math.floor(Date.now() / 1000);
    expect(await status({ ...old, headers: { ...old.headers, 'Automate-It-Signature': old.headers['Automate-It-Signature']!.replace(/t=\d+/, `t=${now}`) } })).toBe(401);
    expect(await status(automateItWebhook(automateItEvent('task.rejected'), { ageSeconds: -301 }))).toBe(401);

    const listener = await connect();
    await listener.settle();
    expect(listener.events()).toEqual([]);
  });

  it('accepts a signed event once, and drops a replay even under a new delivery id', async () => {
    const review = gitHubWebhook('pull_request_review', reviewEvent(30, 1));
    expect(await status(review)).toBe(202);
    expect(await status(review)).toBe(200);
    expect(await status({ ...review, headers: { ...review.headers, 'X-GitHub-Delivery': 'another' } })).toBe(200);

    const payload = automateItEvent('task.rejected');
    const rejected = automateItWebhook(payload);
    expect(await status(rejected)).toBe(202);
    expect(await status({ ...rejected, headers: { ...rejected.headers, 'Automate-It-Delivery': 'another' } })).toBe(200);
    // Automate It signs each retry again with a new timestamp.
    expect(await status(automateItWebhook(payload, { ageSeconds: 60 }))).toBe(200);

    const listener = await connect();
    await listener.settle();
    expect(listener.events().map((e) => e.event)).toEqual(['pull_request_review', 'task.rejected']);
    expect(listener.messages.join()).not.toContain('SECRET-TEXT');
  });

  it('answers 200 to signed events the runner does not use, so the sender does not retry them', async () => {
    expect(await status(automateItWebhook(automateItEvent('task.unapproved')))).toBe(200);
    expect(await status(gitHubWebhook('ping', { zen: 'Keep it logically awesome.' }))).toBe(200);
    expect(await status(gitHubWebhook('issues', { action: 'labeled', label: { name: 'agent' } }))).toBe(400);
    expect(await status(gitHubWebhook('issues', 'x'.repeat(1024 * 1024)))).toBe(413);
    expect((await fetch(new URL('/hooks/github', base))).status).toBe(405);
    expect((await fetch(base)).status).toBe(404);
  });
});

describe('the queue', () => {
  it('lets nobody connect without the token', async () => {
    const connectStatus = async (headers: Record<string, string>) => (await fetch(new URL('/connect', base), { headers })).status;
    expect(await connectStatus({})).toBe(401);
    expect(await connectStatus({ Authorization: 'Bearer wrong' })).toBe(401);
    expect(await connectStatus({ Authorization: 'Bearer undefined' })).toBe(401);
    expect(await connectStatus({ Authorization: `Bearer ${SECRETS.LISTENER_TOKEN}` })).toBe(426);
    await expect(connect('wrong')).rejects.toThrow('refused');
  });

  it('keeps each envelope until it is acknowledged, and sends the rest again in order', async () => {
    const first = await connect();
    for (const n of [1, 2, 3]) expect(await status(gitHubWebhook('issues', labeledEvent(n)))).toBe(202);
    await waitFor(() => expect(first.events().map((e) => e.ids.issue)).toEqual([1, 2, 3]));
    first.ack(first.events()[1]!.id);
    await first.settle();

    const second = await connect();
    expect(await first.closed).toBe(4001); // One listener at a time.
    await second.settle();
    expect(second.events().map((e) => e.ids.issue)).toEqual([1, 3]);
  });

  it('keeps the connection, the queue and the replay record when the object is evicted from memory', async () => {
    const listener = await connect();
    const early = gitHubWebhook('issues', labeledEvent(1));
    await post(early);
    await callServer('evict');

    expect(await status(early)).toBe(200);
    expect(await status(gitHubWebhook('issues', labeledEvent(2)))).toBe(202);
    await waitFor(() => expect(listener.events().map((e) => e.ids.issue)).toEqual([1, 2]));
    expect(listener.socket.readyState).toBe(WebSocket.OPEN);
  });

  it('deletes envelopes nobody collects', async () => {
    await callServer('update', { EVENT_TTL_SECONDS: 1 });
    await start();
    const event = gitHubWebhook('issues', labeledEvent(1));
    expect(await status(event)).toBe(202);
    // The alarm also forgets the delivery, so the same event is new again.
    await waitFor(async () => expect(await status(event)).toBe(202), { timeout: 8_000, interval: 500 });
    await new Promise((done) => setTimeout(done, 1_100));
    const listener = await connect();
    await listener.settle();
    expect(listener.events()).toEqual([]);
    await callServer('update');
  }, 20_000);
});

describe('end to end', () => {
  let listener: ChildProcess | undefined;
  afterEach(() => void listener?.kill('SIGKILL'));

  it('wakes the runner through the real listener process, and catches up in order after it was stopped', async () => {
    // Real: the Worker, the WebSocket, `runner listen` and the `runner tick` it starts. Fake: gh and git.
    const dir = await tempDir();
    const stateDir = join(dir, 'state');
    await mkdir(stateDir);
    const ghLog = join(dir, 'gh.log');
    const fakeBin = async (name: string, script: string) => {
      await writeFile(join(dir, name), `#!/bin/sh\n${script}\n`);
      await chmod(join(dir, name), 0o755);
      return join(dir, name);
    };
    await writeFile(join(dir, 'token'), `${SECRETS.LISTENER_TOKEN}\n`);
    const config = {
      repoDir: dir,
      logDir: join(dir, 'logs'),
      ghBin: await fakeBin('gh', `echo "$*" >> '${ghLog}'\necho '[]'`),
      gitBin: await fakeBin('git', `echo '[]'`),
      relay: { url: connectUrl(), tokenPath: join(dir, 'token') },
    };
    await writeFile(join(stateDir, 'config.json'), JSON.stringify(config));

    const repo = resolve(import.meta.dirname, '../..');
    const startListener = () => {
      listener = spawn(process.execPath, [join(repo, 'src/runner/cli.ts'), 'listen'], {
        env: { ...process.env, HBW_RUNNER_STATE_DIR: stateDir },
        stdio: 'ignore',
      });
    };
    const log = async (name: string) => (await ifExists(readFile(join(dir, 'logs', name), 'utf8'))) ?? '';
    const connections = async () => (await log('listen.log')).split('Listener: connected.').length - 1;
    const jobs = async () => [...(await log('listen.log')).matchAll(/-> (.+)/g)].map((m) => m[1]);
    const passes = async () => (await log('tick.log')).split('Tick: started 0, 0 running, 0 error(s).').length - 1;

    startListener();
    await waitFor(async () => expect(await connections()).toBe(1), { timeout: 15_000 });
    await waitFor(async () => expect(await passes()).toBe(1), { timeout: 10_000 }); // The new connection's full pass.
    await writeFile(ghLog, '');
    const sentAt = Date.now();
    expect(await status(gitHubWebhook('pull_request_review', reviewEvent(30, 1)))).toBe(202);
    await waitFor(async () => expect(await passes()).toBe(2), { timeout: 10_000 });
    expect(Date.now() - sentAt).toBeLessThan(10_000);
    expect(await jobs()).toEqual(['revise:30']);
    // The pass asked GitHub for pull requests, and not for issues: it looked for revise work only.
    const asked = await readFile(ghLog, 'utf8');
    expect(asked).toContain('pr list');
    expect(asked).not.toContain('issue list');

    const stopped = new Promise((done) => listener!.once('exit', done));
    listener!.kill('SIGTERM');
    await stopped;
    expect(await status(gitHubWebhook('issues', labeledEvent(12)))).toBe(202);
    expect(await status(automateItWebhook(automateItEvent('task.rejected')))).toBe(202);
    expect(await status(gitHubWebhook('issues', labeledEvent(13), { secret: 'wrong' }))).toBe(401);
    expect(await status(automateItWebhook(automateItEvent('task.rejected'), { ageSeconds: 600 }))).toBe(401);

    startListener();
    await waitFor(async () => expect(await passes()).toBeGreaterThanOrEqual(3), { timeout: 15_000 });
    // In order, and the first event is not sent again because it was acknowledged.
    expect(await jobs()).toEqual(['revise:30', 'issue:12', 'full pass']);

    // Everything was acknowledged, so a new connection gets nothing. (It also takes the listener's place, so wait for the passes first.)
    const lastId = async () => /event (\d+) \["automate-it"/.exec(await log('listen.log'))![1];
    await waitFor(async () => expect(await log('listen.log')).toMatch(new RegExp(`pass done for .*\\b${await lastId()}\\.`)), { timeout: 15_000 });
    const probe = await connect();
    await probe.settle();
    expect(probe.events()).toEqual([]);
    expect((await log('listen.log')) + (await log('tick.log'))).not.toContain('SECRET-TEXT');
  }, 60_000);
});
