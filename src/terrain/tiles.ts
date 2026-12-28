import { sample, type BBox, type Grid } from './grid.js';

/** Web Mercator (EPSG:3857) XYZ tile maths, as used by MapLibre, Leaflet and three.js terrain loaders. */
export function lonToTileX(lon: number, z: number): number {
  return ((lon + 180) / 360) * 2 ** z;
}

export function latToTileY(lat: number, z: number): number {
  const r = (lat * Math.PI) / 180;
  return ((1 - Math.log(Math.tan(r) + 1 / Math.cos(r)) / Math.PI) / 2) * 2 ** z;
}

export function tileXToLon(x: number, z: number): number {
  return (x / 2 ** z) * 360 - 180;
}

export function tileYToLat(y: number, z: number): number {
  const n = Math.PI - (2 * Math.PI * y) / 2 ** z;
  return (Math.atan(Math.sinh(n)) * 180) / Math.PI;
}

export interface TileRange {
  z: number;
  minX: number;
  maxX: number;
  minY: number;
  maxY: number;
}

/** The tiles at zoom z that touch the bbox. */
export function tileRange(bbox: BBox, z: number): TileRange {
  const last = 2 ** z - 1;
  const clamp = (v: number) => Math.min(Math.max(v, 0), last);
  return {
    z,
    minX: clamp(Math.floor(lonToTileX(bbox.west, z))),
    maxX: clamp(Math.ceil(lonToTileX(bbox.east, z)) - 1),
    minY: clamp(Math.floor(latToTileY(bbox.north, z))),
    maxY: clamp(Math.ceil(latToTileY(bbox.south, z)) - 1),
  };
}

/**
 * Terrarium encoding (Mapzen / AWS Terrain Tiles): elevation = (R * 256 + G + B / 256) - 32768,
 * so the step is 1/256 m.
 */
export function encodeTerrarium(elevation: number, out: Uint8Array, offset: number): void {
  const q = Math.round((elevation + 32768) * 256);
  out[offset] = (q >> 16) & 255;
  out[offset + 1] = (q >> 8) & 255;
  out[offset + 2] = q & 255;
}

export function decodeTerrarium(r: number, g: number, b: number): number {
  return r * 256 + g + b / 256 - 32768;
}

/** Picks the coarsest pyramid level whose pixels are no bigger than the tile's pixels. */
export function levelFor(levels: Grid[], z: number, tileSize: number): Grid {
  const tilePixelDeg = 360 / (tileSize * 2 ** z);
  let chosen = levels[0]!;
  for (const level of levels) if (level.step <= tilePixelDeg + 1e-12) chosen = level;
  return chosen;
}

/**
 * Renders one Terrarium tile as RGBA. Every pixel is opaque: pixels whose centre is outside the
 * bbox repeat the nearest edge elevation (sample() clamps to the grid), and tiles.json `bounds`
 * marks the coverage. They are not left transparent, because browser decoders that go through a
 * canvas or a premultiplied ImageBitmap turn a transparent pixel into (0, 0, 0), which decodes to
 * -32768 m.
 */
export function renderTile(levels: Grid[], z: number, x: number, y: number, tileSize: number): Uint8Array {
  const grid = levelFor(levels, z, tileSize);
  const rgba = new Uint8Array(tileSize * tileSize * 4);
  const scale = tileSize;
  for (let py = 0; py < tileSize; py++) {
    const lat = tileYToLat(y + (py + 0.5) / scale, z);
    for (let px = 0; px < tileSize; px++) {
      const lon = tileXToLon(x + (px + 0.5) / scale, z);
      const o = (py * tileSize + px) * 4;
      encodeTerrarium(sample(grid, lon, lat), rgba, o);
      rgba[o + 3] = 255;
    }
  }
  return rgba;
}
