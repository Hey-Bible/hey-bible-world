import { inflateSync } from 'node:zlib';

/**
 * Writes a tiny uncompressed, single-band int16 GeoTIFF in WGS84 (little-endian, one strip),
 * shaped like an SRTM tile. The tiepoint is the north-west pixel's centre for pixel-is-point
 * (rasterType 2) and its corner for pixel-is-area (rasterType 1).
 */
export function writeTinyGeoTiff(opts: {
  width: number;
  height: number;
  /** Pixel size in degrees. */
  res: number;
  tieLon: number;
  tieLat: number;
  values: Int16Array;
  rasterType?: 1 | 2;
  nodata?: number;
}): Uint8Array {
  const { width, height, res, tieLon, tieLat, values, rasterType = 2 } = opts;
  const nodata = `${opts.nodata ?? -32768}\0`;
  type Entry = { tag: number; type: number; values: number[] | string };
  const SHORT = 3, LONG = 4, DOUBLE = 12, ASCII = 2;
  const entries: Entry[] = [
    { tag: 256, type: LONG, values: [width] },
    { tag: 257, type: LONG, values: [height] },
    { tag: 258, type: SHORT, values: [16] },
    { tag: 259, type: SHORT, values: [1] },
    { tag: 262, type: SHORT, values: [1] },
    { tag: 273, type: LONG, values: [0] }, // strip offset, patched below
    { tag: 277, type: SHORT, values: [1] },
    { tag: 278, type: LONG, values: [height] },
    { tag: 279, type: LONG, values: [width * height * 2] },
    { tag: 339, type: SHORT, values: [2] },
    { tag: 33550, type: DOUBLE, values: [res, res, 0] },
    { tag: 33922, type: DOUBLE, values: [0, 0, 0, tieLon, tieLat, 0] },
    { tag: 34735, type: SHORT, values: [1, 1, 0, 3, 1024, 0, 1, 2, 1025, 0, 1, rasterType, 2048, 0, 1, 4326] },
    { tag: 42113, type: ASCII, values: nodata },
  ];
  const size = (e: Entry) => (e.type === ASCII ? (e.values as string).length : (e.values as number[]).length * (e.type === DOUBLE ? 8 : e.type === LONG ? 4 : 2));
  const ifdOffset = 8;
  const ifdSize = 2 + entries.length * 12 + 4;
  let extra = ifdOffset + ifdSize;
  const extras: { offset: number; entry: Entry }[] = [];
  for (const e of entries) {
    if (size(e) > 4) {
      extras.push({ offset: extra, entry: e });
      extra += size(e) + (size(e) % 2);
    }
  }
  const stripOffset = extra;
  (entries.find((e) => e.tag === 273)!.values as number[])[0] = stripOffset;
  const buf = Buffer.alloc(stripOffset + width * height * 2);
  buf.write('II', 0, 'ascii');
  buf.writeUInt16LE(42, 2);
  buf.writeUInt32LE(ifdOffset, 4);
  buf.writeUInt16LE(entries.length, ifdOffset);
  const writeValues = (e: Entry, at: number) => {
    if (e.type === ASCII) buf.write(e.values as string, at, 'latin1');
    else
      (e.values as number[]).forEach((v, i) => {
        if (e.type === SHORT) buf.writeUInt16LE(v, at + i * 2);
        else if (e.type === LONG) buf.writeUInt32LE(v, at + i * 4);
        else buf.writeDoubleLE(v, at + i * 8);
      });
  };
  entries.forEach((e, i) => {
    const at = ifdOffset + 2 + i * 12;
    buf.writeUInt16LE(e.tag, at);
    buf.writeUInt16LE(e.type, at + 2);
    buf.writeUInt32LE(e.type === ASCII ? (e.values as string).length : (e.values as number[]).length, at + 4);
    const ext = extras.find((x) => x.entry === e);
    if (ext) buf.writeUInt32LE(ext.offset, at + 8);
    else writeValues(e, at + 8);
  });
  buf.writeUInt32LE(0, ifdOffset + 2 + entries.length * 12);
  for (const { offset, entry } of extras) writeValues(entry, offset);
  for (let k = 0; k < values.length; k++) buf.writeInt16LE(values[k]!, stripOffset + k * 2);
  return new Uint8Array(buf);
}

/** Decodes the PNGs our encoder writes (filter 0 only). Returns raw samples, big-endian for 16 bit. */
export function decodePng(png: Buffer): { width: number; height: number; bitDepth: number; colorType: number; pixels: Buffer } {
  let offset = 8;
  let width = 0, height = 0, bitDepth = 0, colorType = 0;
  const idat: Buffer[] = [];
  while (offset < png.length) {
    const length = png.readUInt32BE(offset);
    const type = png.toString('ascii', offset + 4, offset + 8);
    const data = png.subarray(offset + 8, offset + 8 + length);
    if (type === 'IHDR') {
      width = data.readUInt32BE(0);
      height = data.readUInt32BE(4);
      bitDepth = data[8]!;
      colorType = data[9]!;
    } else if (type === 'IDAT') idat.push(data);
    offset += 12 + length;
  }
  const raw = inflateSync(Buffer.concat(idat));
  const channels = colorType === 6 ? 4 : 1;
  const rowBytes = (width * channels * bitDepth) / 8;
  const pixels = Buffer.alloc(rowBytes * height);
  for (let y = 0; y < height; y++) {
    if (raw[y * (rowBytes + 1)] !== 0) throw new Error('only filter 0 is supported');
    raw.copy(pixels, y * rowBytes, y * (rowBytes + 1) + 1, (y + 1) * (rowBytes + 1));
  }
  return { width, height, bitDepth, colorType, pixels };
}
