/** How far an Automate It timestamp may be from now. */
export const TOLERANCE_SECONDS = 5 * 60;

const encoder = new TextEncoder();

/** Checks a hex HMAC-SHA256 in constant time. */
async function hmacMatches(secret: string, data: Uint8Array, hex: string): Promise<boolean> {
  if (!/^[0-9a-f]{64}$/i.test(hex)) return false;
  const key = await crypto.subtle.importKey('raw', encoder.encode(secret), { name: 'HMAC', hash: 'SHA-256' }, false, ['verify']);
  const signature = Uint8Array.from(hex.match(/../g)!, (byte) => parseInt(byte, 16));
  return crypto.subtle.verify('HMAC', key, signature, data);
}

/** GitHub: `X-Hub-Signature-256: sha256=<hex>` over the raw body. There is no timestamp. */
export async function verifyGitHub(secret: string, header: string | null, body: Uint8Array): Promise<boolean> {
  return header?.startsWith('sha256=') ? hmacMatches(secret, body, header.slice('sha256='.length)) : false;
}

/** Automate It: `Automate-It-Signature: t=<unix seconds>,v1=<hex>` over `<t>.<raw body>`. */
export async function verifyAutomateIt(secret: string, header: string | null, body: Uint8Array, nowMs: number): Promise<boolean> {
  const match = /^t=(\d{1,12}),v1=([0-9a-f]{64})$/i.exec(header ?? '');
  if (!match) return false;
  const [, timestamp, signature] = match as unknown as [string, string, string];
  if (Math.abs(nowMs / 1000 - Number(timestamp)) > TOLERANCE_SECONDS) return false;
  const prefix = encoder.encode(`${timestamp}.`);
  const signed = new Uint8Array(prefix.length + body.length);
  signed.set(prefix);
  signed.set(body, prefix.length);
  return hmacMatches(secret, signed, signature);
}

/** Checks `Authorization: Bearer <token>`. Signing the expected value first keeps the comparison constant-time. */
export async function verifyBearer(token: string, header: string | null): Promise<boolean> {
  const key = await crypto.subtle.importKey('raw', encoder.encode(token), { name: 'HMAC', hash: 'SHA-256' }, false, ['sign', 'verify']);
  const expected = await crypto.subtle.sign('HMAC', key, encoder.encode(`Bearer ${token}`));
  return crypto.subtle.verify('HMAC', key, expected, encoder.encode(header ?? ''));
}
