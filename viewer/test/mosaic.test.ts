import { describe, expect, it } from 'vitest';
import { encodeTerrarium, tileRange } from '../../src/terrain/tiles.js';
import {
  addTile,
  boundsOf,
  createMosaic,
  frameFor,
  fromLocal,
  heightRange,
  isWater,
  lonLatToPixel,
  pixelToLonLat,
  sampleHeight,
  tileUrls,
  toLocal,
  type TileJson,
} from '../src/terrain/mosaic.js';

const TILEJSON: TileJson = { tiles: ['{z}/{x}/{y}.png'], tileSize: 4, minzoom: 10, maxzoom: 10, bounds: [34.7, 31.4, 35.8, 33.0], encoding: 'terrarium' };

/** A tile whose elevation is f(global pixel x, y); alpha 0 where f returns null. */
function tile(size: number, ox: number, oy: number, f: (x: number, y: number) => number | null): Uint8Array {
  const rgba = new Uint8Array(size * size * 4);
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const h = f(ox + x, oy + y);
      encodeTerrarium(h ?? 0, rgba, (y * size + x) * 4);
      rgba[(y * size + x) * 4 + 3] = h === null ? 0 : 255;
    }
  }
  return rgba;
}

describe('tiles', () => {
  it('lists the tiles covering the bbox, resolved against the TileJSON URL', () => {
    const urls = tileUrls(TILEJSON, 'https://world.example/data/terrain/tiles.json', 10);
    expect(urls).toHaveLength(24);
    expect(urls[0]).toEqual({ x: 610, y: 412, url: 'https://world.example/data/terrain/10/610/412.png' });
    expect(urls.at(-1)).toMatchObject({ x: 613, y: 417 });
  });
});

describe('mosaic', () => {
  const range = { z: 10, minX: 610, maxX: 611, minY: 412, maxY: 412 };

  it('stitches tiles side by side and decodes Terrarium', () => {
    const m = createMosaic(range, 4);
    expect([m.width, m.height]).toEqual([8, 4]);
    const plane = (x: number, y: number) => 100 + x * 10 - y;
    addTile(m, 610, 412, tile(4, 0, 0, plane));
    addTile(m, 611, 412, tile(4, 4, 0, plane));
    expect(m.heights[0]).toBe(100);
    expect(m.heights[7]).toBe(170);
    expect(m.heights[3 * 8 + 5]).toBe(147);
    expect(heightRange(m)).toEqual({ min: 97, max: 170 });
  });

  it('samples bilinearly, exactly on a plane, across a tile seam', () => {
    const m = createMosaic(range, 4);
    const plane = (x: number, y: number) => 100 + x * 10 - y * 2;
    addTile(m, 610, 412, tile(4, 0, 0, plane));
    addTile(m, 611, 412, tile(4, 4, 0, plane));
    const { lon, lat } = pixelToLonLat(m, 3.5, 1.25);
    expect(sampleHeight(m, lon, lat)).toBeCloseTo(plane(3.5, 1.25), 3);
    const back = lonLatToPixel(m, lon, lat);
    expect(back.px).toBeCloseTo(3.5, 9);
    expect(back.py).toBeCloseTo(1.25, 9);
  });

  it('leaves transparent pixels as no data and samples around them', () => {
    const m = createMosaic({ ...range, maxX: 610 }, 4);
    addTile(m, 610, 412, tile(4, 0, 0, (x) => (x === 0 ? null : 200)));
    expect(Number.isNaN(m.heights[0]!)).toBe(true);
    const { lon, lat } = pixelToLonLat(m, 0.5, 1);
    expect(sampleHeight(m, lon, lat)).toBe(200);
    const outside = pixelToLonLat(m, -3, 1);
    expect(Number.isNaN(sampleHeight(m, outside.lon, outside.lat))).toBe(true);
  });

  it('refuses a tile of the wrong size', () => {
    expect(() => addTile(createMosaic(range, 4), 610, 412, new Uint8Array(8))).toThrow(/expected 16/);
  });

  it('finds flat water at or below sea level, not flat land above it', () => {
    const m = createMosaic({ ...range, maxX: 610 }, 4);
    addTile(m, 610, 412, tile(4, 0, 0, (x) => (x < 3 ? -415 : 300)));
    expect(isWater(m, 1, 1)).toBe(true);
    expect(isWater(m, 2, 1)).toBe(false); // Its east neighbour is land.
    const land = createMosaic({ ...range, maxX: 610 }, 4);
    addTile(land, 610, 412, tile(4, 0, 0, () => 300));
    expect(isWater(land, 1, 1)).toBe(false);
  });

  it('uses the same tile range as the terrain build', () => {
    expect(tileRange(boundsOf(TILEJSON), 10)).toEqual({ z: 10, minX: 610, maxX: 613, minY: 412, maxY: 417 });
  });
});

describe('local frame', () => {
  const frame = frameFor(boundsOf(TILEJSON));

  it('centres on the bbox and round-trips', () => {
    expect(toLocal(frame, 35.25, 32.2)).toEqual({ x: 0, z: -0 });
    const p = toLocal(frame, 35.2024, 31.7054);
    const back = fromLocal(frame, p.x, p.z);
    expect(back.lon).toBeCloseTo(35.2024, 9);
    expect(back.lat).toBeCloseTo(31.7054, 9);
  });

  it('puts Bethlehem about 111 km south of Nazareth, with north as -z', () => {
    const n = toLocal(frame, 35.2978, 32.7021);
    const b = toLocal(frame, 35.2024, 31.7054);
    expect(b.z - n.z).toBeGreaterThan(110_000);
    expect(Math.hypot(b.x - n.x, b.z - n.z) / 1000).toBeCloseTo(111.4, 0);
  });
});
