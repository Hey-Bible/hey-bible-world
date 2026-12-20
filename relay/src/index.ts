import { automateItEventId, fromAutomateIt, fromGitHub, MalformedEvent, type Envelope } from './envelope.js';
import { verifyAutomateIt, verifyBearer, verifyGitHub } from './signatures.js';

export { EventQueue } from './queue.js';

/** Larger than any event we accept. Stops an unsigned request from filling the Worker's memory. */
const MAX_BODY_BYTES = 1024 * 1024;

const reply = (status: number, message: string) => Response.json({ message }, { status });

/** There is one listener, so there is one queue. */
const queue = (env: Env) => env.EVENT_QUEUE.getByName('queue');

async function readBody(request: Request): Promise<Uint8Array | null> {
  const chunks: Uint8Array[] = [];
  let size = 0;
  for await (const chunk of request.body ?? []) {
    size += chunk.length;
    if (size > MAX_BODY_BYTES) return null;
    chunks.push(chunk);
  }
  const body = new Uint8Array(size);
  let offset = 0;
  for (const chunk of chunks) {
    body.set(chunk, offset);
    offset += chunk.length;
  }
  return body;
}

interface Sender {
  source: Envelope['source'];
  signatureHeader: string;
  secret(env: Env): string;
  verify(secret: string, signature: string, body: Uint8Array): Promise<boolean>;
  reduce(request: Request, body: unknown, receivedAt: string): Envelope | null;
  /** Identifies the event, so a repeat is dropped. */
  deliveryKeys(request: Request, signature: string, body: unknown): string[];
}

const SENDERS: Record<string, Sender> = {
  '/hooks/github': {
    source: 'github',
    signatureHeader: 'X-Hub-Signature-256',
    secret: (env) => env.GITHUB_WEBHOOK_SECRET,
    verify: verifyGitHub,
    reduce: (request, body, receivedAt) => fromGitHub(request.headers.get('X-GitHub-Event'), body, receivedAt),
    // GitHub signs neither a timestamp nor the delivery id, so a captured request could come back
    // under a new id. The signature is the same for the same body, so it is a key as well.
    deliveryKeys: (request, signature) => [`delivery:${request.headers.get('X-GitHub-Delivery')}`, `signature:${signature.toLowerCase()}`],
  },
  '/hooks/automate-it': {
    source: 'automate-it',
    signatureHeader: 'Automate-It-Signature',
    secret: (env) => env.AUTOMATE_IT_WEBHOOK_SECRET,
    verify: (secret, signature, body) => verifyAutomateIt(secret, signature, body, Date.now()),
    reduce: (_request, body, receivedAt) => fromAutomateIt(body, receivedAt),
    // The Automate-It-Delivery header is not signed. The event id in the body is.
    deliveryKeys: (_request, _signature, body) => [`event:${automateItEventId(body)}`],
  },
};

async function receive(request: Request, env: Env, sender: Sender): Promise<Response> {
  const log = (outcome: string, extra: object = {}) => console.log(JSON.stringify({ message: `webhook ${outcome}`, source: sender.source, ...extra }));
  const secret = sender.secret(env);
  if (!secret) {
    console.error(JSON.stringify({ message: 'webhook secret is not set', source: sender.source }));
    return reply(500, 'not configured');
  }
  const signature = request.headers.get(sender.signatureHeader);
  if (!signature) {
    log('rejected', { reason: 'unsigned' });
    return reply(401, 'bad signature');
  }
  const bytes = await readBody(request);
  if (!bytes) return reply(413, 'too large');
  if (!(await sender.verify(secret, signature, bytes))) {
    log('rejected', { reason: 'bad or old signature' });
    return reply(401, 'bad signature');
  }

  let envelope: Envelope | null;
  let keys: string[];
  try {
    const body: unknown = JSON.parse(new TextDecoder().decode(bytes));
    envelope = sender.reduce(request, body, new Date().toISOString());
    // A 2xx, so the sender does not retry an event we will never want.
    if (!envelope) return reply(200, 'ignored');
    keys = sender.deliveryKeys(request, signature, body).map((key) => `${sender.source}:${key}`);
  } catch (error) {
    if (!(error instanceof SyntaxError || error instanceof MalformedEvent)) throw error;
    log('malformed', { reason: error.message });
    return reply(400, 'malformed event');
  }

  if (!(await queue(env).enqueue(keys, envelope))) {
    log('duplicate', { event: envelope.event });
    return reply(200, 'duplicate');
  }
  log('queued', { event: envelope.event, ids: envelope.ids });
  return reply(202, 'queued');
}

async function connect(request: Request, env: Env): Promise<Response> {
  if (!env.LISTENER_TOKEN) {
    console.error(JSON.stringify({ message: 'LISTENER_TOKEN is not set' }));
    return reply(500, 'not configured');
  }
  if (!(await verifyBearer(env.LISTENER_TOKEN, request.headers.get('Authorization')))) return reply(401, 'bad token');
  if (request.headers.get('Upgrade')?.toLowerCase() !== 'websocket') return reply(426, 'expected a WebSocket');
  return queue(env).fetch(request);
}

export default {
  async fetch(request, env): Promise<Response> {
    const { pathname } = new URL(request.url);
    if (pathname === '/connect' && request.method === 'GET') return connect(request, env);
    const sender = SENDERS[pathname];
    if (!sender) return reply(404, 'not found');
    if (request.method !== 'POST') return reply(405, 'use POST');
    return receive(request, env, sender);
  },
} satisfies ExportedHandler<Env>;
