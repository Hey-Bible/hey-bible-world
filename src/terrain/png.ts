import { crc32, deflateSync } from 'node:zlib';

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
