import { DurableObject } from 'cloudflare:workers';
import type { Envelope, QueuedEnvelope } from './envelope.js';

/** Close code sent to a listener when another one connects. */
const REPLACED = 4001;

/**
 * The one queue between the webhooks and the runner. Envelopes stay in SQLite until the
 * listener acknowledges them. Uses the WebSocket hibernation API, so an idle connection
 * does not keep the object in memory.
 */
export class EventQueue extends DurableObject<Env> {
  constructor(ctx: DurableObjectState, env: Env) {
    super(ctx, env);
    ctx.storage.sql.exec(`
      CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY AUTOINCREMENT, envelope TEXT NOT NULL, at INTEGER NOT NULL);
      CREATE TABLE IF NOT EXISTS seen (key TEXT PRIMARY KEY, at INTEGER NOT NULL);
    `);
    // Answers the listener's keepalive without waking the object.
    ctx.setWebSocketAutoResponse(new WebSocketRequestResponsePair('ping', 'pong'));
  }

  /** Stores an envelope and sends it if a listener is connected. Returns false if any of its delivery keys was seen before. */
  async enqueue(deliveryKeys: string[], envelope: Envelope): Promise<boolean> {
    const { sql } = this.ctx.storage;
    const now = Date.now();
    if (deliveryKeys.some((key) => sql.exec('SELECT 1 FROM seen WHERE key = ?', key).toArray().length > 0)) return false;
    for (const key of deliveryKeys) sql.exec('INSERT INTO seen (key, at) VALUES (?, ?)', key, now);
    const { id } = sql.exec<{ id: number }>('INSERT INTO events (envelope, at) VALUES (?, ?) RETURNING id', JSON.stringify(envelope), now).one();
    for (const ws of this.ctx.getWebSockets()) send(ws, { id, ...envelope });
    if ((await this.ctx.storage.getAlarm()) === null) await this.ctx.storage.setAlarm(now + this.ttlMs());
    return true;
  }

  /** The listener's connection, already authenticated by the Worker. Sends everything still queued, oldest first. */
  override async fetch(): Promise<Response> {
    this.expire();
    for (const old of this.ctx.getWebSockets()) old.close(REPLACED, 'another listener connected');
    const { 0: client, 1: server } = new WebSocketPair();
    this.ctx.acceptWebSocket(server);
    const rows = this.ctx.storage.sql.exec<{ id: number; envelope: string }>('SELECT id, envelope FROM events ORDER BY id').toArray();
    for (const { id, envelope } of rows) send(server, { id, ...(JSON.parse(envelope) as Envelope) });
    console.log(JSON.stringify({ message: 'listener connected', queued: rows.length }));
    return new Response(null, { status: 101, webSocket: client });
  }

  override webSocketMessage(_ws: WebSocket, message: string | ArrayBuffer): void {
    let ack: unknown;
    try {
      ack = (JSON.parse(String(message)) as { ack?: unknown } | null)?.ack;
    } catch (error) {
      if (!(error instanceof SyntaxError)) throw error; // Not JSON falls through to the warning.
    }
    if (!Number.isSafeInteger(ack)) {
      console.warn(JSON.stringify({ message: 'unexpected message from the listener' }));
      return;
    }
    this.ctx.storage.sql.exec('DELETE FROM events WHERE id = ?', ack as number);
  }

  override webSocketClose(_ws: WebSocket, code: number): void {
    console.log(JSON.stringify({ message: 'listener disconnected', code }));
  }

  override async alarm(): Promise<void> {
    this.expire();
    const { next } = this.ctx.storage.sql
      .exec<{ next: number | null }>('SELECT MIN(at) AS next FROM (SELECT at FROM events UNION ALL SELECT at FROM seen)')
      .one();
    if (next !== null) await this.ctx.storage.setAlarm(next + this.ttlMs());
  }

  private ttlMs(): number {
    return this.env.EVENT_TTL_SECONDS * 1000;
  }

  private expire(): void {
    const cutoff = Date.now() - this.ttlMs();
    const { rowsWritten } = this.ctx.storage.sql.exec('DELETE FROM events WHERE at <= ?', cutoff);
    this.ctx.storage.sql.exec('DELETE FROM seen WHERE at <= ?', cutoff);
    if (rowsWritten > 0) console.warn(JSON.stringify({ message: 'deleted envelopes nobody collected' }));
  }
}

function send(ws: WebSocket, envelope: QueuedEnvelope): void {
  try {
    ws.send(JSON.stringify(envelope));
  } catch (error) {
    // The socket is closing. The envelope stays queued for the next connection.
    console.warn(JSON.stringify({ message: 'could not send an envelope', id: envelope.id, reason: (error as Error).message }));
  }
}
