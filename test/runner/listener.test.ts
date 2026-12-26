import { afterEach, beforeEach, describe, expect, it, vi } from 'bun:test';
import { defaultConfig, mergeConfig } from '../../src/runner/config.js';
import { jobFor, Listener, type PassResult } from '../../src/runner/listener.js';

/** Stands in for the global WebSocket. The test plays the relay. */
class FakeSocket {
  static readonly OPEN = 1;
  static all: FakeSocket[] = [];
  readyState = 0;
  sent: string[] = [];
  onopen?: () => void;
  onmessage?: (event: { data: string }) => void;
  onclose?: (event: { code: number; reason: string }) => void;
  constructor(readonly url: string, readonly init: { headers: Record<string, string> }) {
    FakeSocket.all.push(this);
  }
  send(data: string) {
    this.sent.push(data);
  }
  close() {
    this.drop(1000);
  }
  open() {
    this.readyState = 1;
    this.onopen?.();
  }
  drop(code = 1006) {
    this.readyState = 3;
    this.onclose?.({ code, reason: '' });
  }
  event(id: number, ids: Record<string, unknown>, event = 'issues', source = 'github') {
    this.onmessage?.({ data: JSON.stringify({ id, source, event, ids }) });
  }
  acks = () => this.sent.filter((m) => m !== 'ping').map((m) => (JSON.parse(m) as { ack: number }).ack);
}

const sockets = () => FakeSocket.all;
const latest = () => FakeSocket.all.at(-1)!;
/** Lets promises settle without moving the clock. */
async function settle() {
  for (let i = 0; i < 50; i++) await Promise.resolve();
}
/** Moves the clock in small steps, so timers set by promises along the way run too. */
async function advance(ms: number) {
  await settle();
  for (let left = ms; left > 0; left -= 1_000) {
    vi.advanceTimersByTime(Math.min(left, 1_000));
    await settle();
  }
}

const RealWebSocket = globalThis.WebSocket;
let stop: AbortController;
beforeEach(() => {
  vi.useFakeTimers();
  globalThis.WebSocket = FakeSocket as unknown as typeof WebSocket;
  FakeSocket.all = [];
  stop = new AbortController();
});
afterEach(() => {
  stop.abort();
  globalThis.WebSocket = RealWebSocket;
  vi.useRealTimers();
});

/** Starts a listener whose passes the test finishes by hand. */
async function listen() {
  const passes: { only: string[] | null; finish: (result: PassResult) => Promise<unknown> }[] = [];
  const logs: string[] = [];
  let token = 'one';
  void new Listener({
    url: 'wss://relay.example/connect',
    token: async () => token,
    pass: (only) => new Promise((resolve) => passes.push({ only, finish: (result) => (resolve(result), settle()) })),
    log: (m) => logs.push(m),
  }).run(stop.signal);
  await settle();
  return { passes, logs, setToken: (next: string) => (token = next) };
}

/** A listener that is connected and has finished the full pass a new connection gets. `passes` starts empty. */
async function connected() {
  const listener = await listen();
  latest().open();
  await settle();
  const [first] = listener.passes.splice(0);
  expect(first!.only).toBeNull();
  await first!.finish('done');
  return listener;
}

describe('jobFor', () => {
  it.each([
    ['a review to its pull request', { source: 'github', event: 'pull_request_review', ids: { pullRequest: 30, review: 99 } }, 'revise:30'],
    ['a labeled issue to its issue', { source: 'github', event: 'issues', ids: { issue: 12 } }, 'issue:12'],
    ['an Automate It decision to a full pass', { source: 'automate-it', event: 'task.rejected', ids: { workspace: 'w', task: 't' } }, null],
    ['a closed pull request to a full pass', { source: 'github', event: 'pull_request', ids: { pullRequest: 30 } }, null],
    ['a push to main to a full pass', { source: 'github', event: 'push', ids: {} }, null],
    ['an event it does not know to a full pass', { source: 'github', event: 'star', ids: {} }, null],
    ['an id that is not a number to a full pass', { source: 'github', event: 'issues', ids: { issue: '12 --only x' } }, null],
  ] as const)('maps %s', (_name, envelope, job) => {
    expect(jobFor(envelope)).toBe(job);
  });
});

describe('Listener', () => {
  it('makes a pass for the event and acknowledges it only when the pass is done', async () => {
    const { passes } = await connected();
    expect(latest().init.headers.Authorization).toBe('Bearer one');
    latest().event(1, { issue: 12 });
    await settle();
    expect(passes.map((p) => p.only)).toEqual([['issue:12']]);
    expect(latest().acks()).toEqual([]);
    await passes[0]!.finish('done');
    expect(latest().acks()).toEqual([1]);
  });

  it('makes one more pass for everything that arrives during a pass', async () => {
    const { passes } = await connected();
    latest().event(1, { issue: 12 });
    await settle();
    latest().event(2, { issue: 12 });
    latest().event(3, { pullRequest: 30 }, 'pull_request_review');
    latest().event(4, { issue: 12 });
    await passes[0]!.finish('done');
    expect(latest().acks()).toEqual([1]);
    expect(passes.map((p) => p.only)).toEqual([['issue:12'], ['issue:12', 'revise:30']]);
    await passes[1]!.finish('done');
    expect(latest().acks()).toEqual([1, 2, 3, 4]);
    expect(passes).toHaveLength(2);
  });

  it('looks for work no event announced each time it connects, and tries again if that pass left some', async () => {
    const { passes } = await listen();
    expect(passes).toHaveLength(0);
    latest().open();
    await settle();
    expect(passes.map((p) => p.only)).toEqual([null]);
    await passes[0]!.finish('retry');
    await advance(5_000);
    expect(passes.map((p) => p.only)).toEqual([null, null]);
    await passes[1]!.finish('done');
    latest().drop();
    await advance(1_000);
    latest().open();
    await settle();
    expect(passes).toHaveLength(3);
  });

  it('ignores messages that are not events', async () => {
    const { passes, logs } = await connected();
    for (const data of ['{', 'null', '{"id":"1"}']) latest().onmessage?.({ data });
    await settle();
    expect(passes).toHaveLength(0);
    expect(logs.filter((m) => m.includes('not an event'))).toHaveLength(3);
  });

  it('makes a full pass when any event needs one', async () => {
    const { passes } = await connected();
    latest().event(1, { issue: 12 });
    latest().event(2, { task: 't' }, 'task.rejected', 'automate-it');
    await settle();
    expect(passes.map((p) => p.only)).toEqual([null]);
  });

  it('keeps an event whose pass could not finish the work, and tries again with growing waits', async () => {
    const { passes } = await connected();
    latest().event(1, { issue: 12 });
    await settle();
    await passes[0]!.finish('retry');
    await advance(4_999);
    expect(passes).toHaveLength(1);
    await advance(1);
    await passes[1]!.finish('retry');
    await advance(9_999);
    expect(passes).toHaveLength(2);
    // A new event does not wait for the timer.
    latest().event(2, { issue: 13 });
    await settle();
    expect(passes[2]!.only).toEqual(['issue:12', 'issue:13']);
    expect(latest().acks()).toEqual([]);
    await passes[2]!.finish('done');
    expect(latest().acks()).toEqual([1, 2]);
  });

  it('reconnects with backoff, reads the token again, and starts over after a connection that lasted', async () => {
    const { logs, setToken } = await listen();
    setToken('two');
    latest().drop();
    for (const [wait, count] of [[1_000, 2], [2_000, 3], [4_000, 4]] as const) {
      await advance(wait - 1);
      expect(sockets()).toHaveLength(count - 1);
      await advance(1);
      expect(sockets()).toHaveLength(count);
      if (count < 4) latest().drop();
    }
    expect(latest().init.headers.Authorization).toBe('Bearer two');
    latest().open();
    for (let i = 0; i < 4; i++) {
      await advance(30_000);
      latest().onmessage?.({ data: 'pong' });
    }
    latest().drop();
    await advance(1_000);
    expect(sockets()).toHaveLength(5);
    expect(logs[0]).toBe('Listener: could not connect (check the relay URL, the token and the network); reconnecting in 1s.');
    expect(logs.at(-1)).toBe('Listener: disconnected (code 1006); reconnecting in 1s.');
  });

  it('gives up on a connection that went silent', async () => {
    await listen();
    latest().open();
    await advance(60_000);
    expect(latest().sent).toEqual(['ping', 'ping']);
    await advance(31_000);
    expect(sockets()).toHaveLength(2);
  });

  it('does not repeat work for an event the relay sends again after a reconnect', async () => {
    const { passes } = await connected();
    latest().event(1, { issue: 12 });
    await settle();
    latest().drop();
    await advance(1_000);
    latest().open();
    latest().event(1, { issue: 12 });
    await passes[0]!.finish('done');
    expect(latest().acks()).toEqual([1]);
    expect(passes.map((p) => p.only)).toEqual([['issue:12'], null]); // Only the new connection's own pass follows.
  });
});

describe('relay config', () => {
  it('needs an encrypted address, except on this machine', () => {
    const base = defaultConfig('/state');
    expect(base.relay).toBeNull();
    expect(mergeConfig(base, { relay: { url: 'wss://r.example/connect' } }).relay).toMatchObject({ url: 'wss://r.example/connect', tokenPath: expect.stringMatching(/relay-token$/) });
    expect(mergeConfig(base, { relay: { url: 'ws://127.0.0.1:8787/connect' } }).relay?.url).toBe('ws://127.0.0.1:8787/connect');
    expect(() => mergeConfig(base, { relay: { url: 'ws://r.example/connect' } })).toThrow('wss://');
    expect(() => mergeConfig(base, { relay: {} })).toThrow('wss://');
  });
});
