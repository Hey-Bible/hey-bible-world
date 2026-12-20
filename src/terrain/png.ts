import { crc32, deflateSync, inflateSync } from 'node:zlib';

const SIGNATURE = Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]);

function chunk(type: string, data: Buffer): Buffer {
  const out = Buffer.alloc(12 + data.length);
  out.writeUInt32BE(data.length, 0);
  out.write(type, 4, 'ascii');
  data.copy(out, 8);
  out.writeUInt32BE(crc32(out.subarray(4, 8 + data.length)), 8 + data.length);
  return out;
}

/**
 * Encodes a PNG with no ancillary chunks (no timestamps), filter 0 and fixed deflate settings,
 * so the same pixels always give the same bytes with the same zlib.
 * colorType 0 is greyscale, 6 is RGBA. Samples are big-endian when bitDepth is 16.
 */
function encode(width: number, height: number, bitDepth: 8 | 16, colorType: 0 | 6, pixels: Buffer): Buffer {
  const rowBytes = pixels.length / height;
  const raw = Buffer.alloc((rowBytes + 1) * height);
  for (let y = 0; y < height; y++) pixels.copy(raw, y * (rowBytes + 1) + 1, y * rowBytes, (y + 1) * rowBytes);
  const header = Buffer.alloc(13);
  header.writeUInt32BE(width, 0);
  header.writeUInt32BE(height, 4);
  header.writeUInt8(bitDepth, 8);
  header.writeUInt8(colorType, 9);
  return Buffer.concat([
    SIGNATURE,
    chunk('IHDR', header),
    chunk('IDAT', deflateSync(raw, { level: 9, memLevel: 9, strategy: 0 })),
    chunk('IEND', Buffer.alloc(0)),
  ]);
}

/** A 16-bit greyscale PNG. */
export function encodeGray16(width: number, height: number, values: Uint16Array): Buffer {
  const pixels = Buffer.alloc(width * height * 2);
  for (let i = 0; i < values.length; i++) pixels.writeUInt16BE(values[i]!, i * 2);
  return encode(width, height, 16, 0, pixels);
}

/** An 8-bit RGBA PNG. */
export function encodeRgba8(width: number, height: number, rgba: Uint8Array): Buffer {
  return encode(width, height, 8, 6, Buffer.from(rgba.buffer, rgba.byteOffset, rgba.byteLength));
}

/** Decodes a PNG written by encodeGray16 (16-bit greyscale, filter 0, not interlaced). */
export function decodeGray16(png: Buffer): { width: number; height: number; values: Uint16Array } {
  if (!png.subarray(0, 8).equals(SIGNATURE)) throw new Error('Not a PNG file.');
  const idat: Buffer[] = [];
  let width = 0;
  let height = 0;
  for (let at = 8; at < png.length; ) {
    const length = png.readUInt32BE(at);
    const type = png.toString('ascii', at + 4, at + 8);
    const body = png.subarray(at + 8, at + 8 + length);
    if (type === 'IHDR') {
      width = body.readUInt32BE(0);
      height = body.readUInt32BE(4);
      if (body[8] !== 16 || body[9] !== 0 || body[12] !== 0) throw new Error('Expected a 16-bit greyscale PNG that is not interlaced.');
    } else if (type === 'IDAT') idat.push(body);
    at += 12 + length;
  }
  const raw = inflateSync(Buffer.concat(idat));
  const rowBytes = width * 2 + 1;
  const values = new Uint16Array(width * height);
  for (let y = 0; y < height; y++) {
    if (raw[y * rowBytes] !== 0) throw new Error('Expected every PNG row to use filter 0.');
    for (let x = 0; x < width; x++) values[y * width + x] = raw.readUInt16BE(y * rowBytes + 1 + x * 2);
  }
  return { width, height, values };
}
