import type { Envelope, QueuedEnvelope } from '../../relay/src/envelope.js';

/** What a pass reports back: `done`, or `retry` when work may be left (it failed, every slot was busy, or another pass was running). */
export type PassResult = 'done' | 'retry';

export interface ListenerTimings {
  /** How often to ping the relay, and how long without hearing from it before the connection counts as dead. */
  pingMs: number;
  deadMs: number;
  /** The wait before reconnecting doubles from the first to the second. It starts over once a connection has lasted `stableMs`. */
  reconnectMs: [number, number];
  stableMs: number;
  /** The wait before another pass when one returned `retry`. A new event ends it early. */
  retryMs: [number, number];
}

export const DEFAULT_TIMINGS: ListenerTimings = {
  pingMs: 30_000,
  deadMs: 75_000,
  reconnectMs: [1_000, 60_000],
  stableMs: 60_000,
  retryMs: [5_000, 5 * 60_000],
};

export interface ListenerDeps {
  /** The relay's `wss://.../connect` address. */
  url: string;
  /** Read before each connection, so a new token needs no restart. */
  token(): Promise<string>;
  /** Runs one dispatcher pass: for these jobs only, or a full one when `only` is null. */
  pass(only: string[] | null): Promise<PassResult>;
  log(message: string): void;
  timings?: Partial<ListenerTimings>;
}

const backoff = ([first, max]: [number, number], failures: number) => Math.min(first * 2 ** Math.min(failures, 20), max);

/**
 * Which job an event is about, as a `tick --only` selector, or null for a full pass.
 * An event is only a hint: the pass re-reads GitHub and decides for itself. Nothing from
 * the event but a whole number gets further than this function.
 */
export function jobFor({ source, event, ids }: Pick<Envelope, 'source' | 'event' | 'ids'>): string | null {
  const selector = (type: string, id: unknown) => (Number.isSafeInteger(id) && (id as number) > 0 ? `${type}:${id as number}` : null);
  switch (`${source}:${event}`) {
    case 'github:pull_request_review':
      return selector('revise', ids?.pullRequest);
    case 'github:issues':
      return selector('issue', ids?.issue);
    // TODO(#9): map Automate It's task events to that source's jobs (ids.task). Until the runner
    // has an Automate It source, they fall through to a full pass.
    default:
      return null;
  }
}

/**
 * Keeps a WebSocket open to the relay and turns each event into a dispatcher pass.
 * An event is acknowledged only after a pass that started after it arrived has finished,
 * so an event that lands during a pass gets another one, and a crash loses nothing.
 */
export class Listener {
  private readonly timings: ListenerTimings;
  /** Events not yet acknowledged, oldest first, with the job each one is about. */
  private readonly pending = new Map<number, string | null>();
  private socket: WebSocket | null = null;
  private arrived = false;
  private wake: () => void = () => undefined;

  constructor(private readonly deps: ListenerDeps) {
    this.timings = { ...DEFAULT_TIMINGS, ...deps.timings };
  }

  /** Runs until the signal aborts. */
  async run(signal: AbortSignal): Promise<void> {
    signal.addEventListener('abort', () => {
      this.wake();
      this.socket?.close();
    });
    await Promise.all([this.keepConnected(signal), this.runPasses(signal)]);
  }

  private async keepConnected(signal: AbortSignal): Promise<void> {
    let failures = 0;
    while (!signal.aborted) {
      const { reason, openMs } = await this.connection(signal).catch((error: Error) => ({ reason: error.message, openMs: 0 }));
      if (signal.aborted) return;
      if (openMs >= this.timings.stableMs) failures = 0;
      const wait = backoff(this.timings.reconnectMs, failures++);
      this.deps.log(`Listener: ${openMs > 0 ? 'disconnected' : 'could not connect'} (${reason}); reconnecting in ${wait / 1000}s.`);
      await sleep(wait, signal);
    }
  }

  /** Opens one connection and resolves when it ends. */
  private async connection(signal: AbortSignal): Promise<{ reason: string; openMs: number }> {
    const token = await this.deps.token();
    if (signal.aborted) return { reason: 'stopping', openMs: 0 };
    return new Promise((resolve) => {
      // Node's WebSocket takes headers; the DOM type that wins here does not know that.
      const socket = new WebSocket(this.deps.url, { headers: { Authorization: `Bearer ${token}` } } as unknown as string[]);
      this.socket = socket;
      let openedAt = 0;
      let heardAt = Date.now();
      const end = (reason: string) => {
        clearInterval(timer);
        if (this.socket === socket) this.socket = null;
        resolve({ reason, openMs: openedAt ? Math.max(1, Date.now() - openedAt) : 0 });
      };
      const timer = setInterval(() => {
        if (Date.now() - heardAt > this.timings.deadMs) {
          socket.close();
          end('the relay stopped answering'); // A dead connection may never finish closing, so do not wait for it.
        } else if (socket.readyState === WebSocket.OPEN) {
          socket.send('ping');
        }
      }, this.timings.pingMs);
      socket.onopen = () => {
        openedAt = heardAt = Date.now();
        this.deps.log('Listener: connected.');
      };
      socket.onmessage = ({ data }) => {
        heardAt = Date.now();
        if (data !== 'pong') this.receive(String(data));
      };
      // The browser-style API hides the HTTP status of a refused connection.
      socket.onclose = ({ code, reason }) => end(openedAt ? `code ${code}${reason ? `, ${reason}` : ''}` : 'check the relay URL, the token and the network');
    });
  }

  private receive(data: string): void {
    let envelope: QueuedEnvelope;
    try {
      envelope = JSON.parse(data) as QueuedEnvelope;
      if (!Number.isSafeInteger(envelope.id)) throw new Error('no id');
    } catch {
      this.deps.log('Listener: ignored a message that is not an event.');
      return;
    }
    if (this.pending.has(envelope.id)) return; // Sent again after a reconnect; its pass is still to come.
    const job = jobFor(envelope);
    this.deps.log(`Listener: event ${envelope.id} ${JSON.stringify([envelope.source, envelope.event, envelope.ids])} -> ${job ?? 'full pass'}`);
    this.pending.set(envelope.id, job);
    this.arrived = true;
    this.wake();
  }

  private async runPasses(signal: AbortSignal): Promise<void> {
    let failures = 0;
    while (!signal.aborted) {
      if (this.pending.size === 0) {
        await this.nextEvent();
        continue;
      }
      this.arrived = false;
      const batch = [...this.pending];
      const jobs = new Set(batch.map(([, job]) => job));
      const result = await this.deps.pass(jobs.has(null) ? null : ([...jobs] as string[])).catch((error: Error): PassResult => {
        this.deps.log(`Listener: the pass failed: ${error.message}`);
        return 'retry';
      });
      if (result === 'done') {
        failures = 0;
        for (const [id] of batch) this.acknowledge(id);
        this.deps.log(`Listener: pass done for event(s) ${batch.map(([id]) => id).join(', ')}.`);
      } else if (!this.arrived) {
        const wait = backoff(this.timings.retryMs, failures++);
        this.deps.log(`Listener: work may be left for ${batch.length} event(s); another pass in ${wait / 1000}s.`);
        await this.nextEvent(wait);
      }
    }
  }

  private acknowledge(id: number): void {
    this.pending.delete(id);
    // If the connection is down the relay sends the event again, and the extra pass finds nothing to do.
    if (this.socket?.readyState === WebSocket.OPEN) this.socket.send(JSON.stringify({ ack: id }));
  }

  /** Resolves when an event arrives, the listener stops, or after `ms`. */
  private nextEvent(ms?: number): Promise<void> {
    return new Promise((resolve) => {
      const timer = ms === undefined ? undefined : setTimeout(resolve, ms);
      this.wake = () => {
        clearTimeout(timer);
        resolve();
      };
    });
  }
}

function sleep(ms: number, signal: AbortSignal): Promise<void> {
  return new Promise((resolve) => {
    const timer = setTimeout(resolve, ms);
    signal.addEventListener('abort', () => {
      clearTimeout(timer);
      resolve();
    }, { once: true });
  });
}
