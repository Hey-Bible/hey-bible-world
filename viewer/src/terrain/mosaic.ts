/**
 * Pure terrain maths for the viewer: which Terrarium tiles to fetch, stitching them into one height
 * grid, sampling it, and projecting lon/lat to the scene's local metres. No three.js or DOM here.
 */
import { decodeTerrarium, latToTileY, lonToTileX, tileRange, tileXToLon, tileYToLat, type TileRange } from '../../../src/terrain/tiles.js';

export interface TileJson {
  tiles: string[];
  tileSize?: number;
  minzoom: number;
  maxzoom: number;
  /** [west, south, east, north] */
  bounds: [number, number, number, number];
  attribution?: string;
  encoding?: string;
}

export interface Bounds {
  west: number;
  south: number;
  east: number;
  north: number;
}

export function boundsOf(tileJson: TileJson): Bounds {
  const [west, south, east, north] = tileJson.bounds;
  return { west, south, east, north };
}

/** The tile URLs for one zoom, resolved against the TileJSON's own absolute URL. */
export function tileUrls(tileJson: TileJson, tileJsonUrl: string, z: number): { x: number; y: number; url: string }[] {
  const range = tileRange(boundsOf(tileJson), z);
  const template = tileJson.tiles[0];
  if (!template) throw new Error('TileJSON has no tile URL template');
  const out: { x: number; y: number; url: string }[] = [];
  for (let y = range.minY; y <= range.maxY; y++) {
    for (let x = range.minX; x <= range.maxX; x++) {
      const path = template.replace('{z}', String(z)).replace('{x}', String(x)).replace('{y}', String(y));
      out.push({ x, y, url: new URL(path, tileJsonUrl).href });
    }
  }
  return out;
}

/** A stitched grid of Web Mercator tile pixels. Pixel (0, 0) is the north-west pixel of tile (minX, minY). */
export interface Mosaic {
  range: TileRange;
  tileSize: number;
  width: number;
  height: number;
  /** Elevation in metres per pixel; NaN where there is no data. */
  heights: Float32Array;
}

export function createMosaic(range: TileRange, tileSize: number): Mosaic {
  const width = (range.maxX - range.minX + 1) * tileSize;
  const height = (range.maxY - range.minY + 1) * tileSize;
  return { range, tileSize, width, height, heights: new Float32Array(width * height).fill(Number.NaN) };
}

/** Decodes one RGBA Terrarium tile into the mosaic. Transparent pixels (outside the terrain bbox) stay NaN. */
export function addTile(mosaic: Mosaic, x: number, y: number, rgba: Uint8Array | Uint8ClampedArray): void {
  const { tileSize, width, range } = mosaic;
  if (rgba.length !== tileSize * tileSize * 4) throw new Error(`tile ${x}/${y} has ${rgba.length / 4} pixels, expected ${tileSize * tileSize}`);
  const ox = (x - range.minX) * tileSize;
  const oy = (y - range.minY) * tileSize;
  for (let py = 0; py < tileSize; py++) {
    for (let px = 0; px < tileSize; px++) {
      const i = (py * tileSize + px) * 4;
      mosaic.heights[(oy + py) * width + ox + px] = rgba[i + 3]! === 0 ? Number.NaN : decodeTerrarium(rgba[i]!, rgba[i + 1]!, rgba[i + 2]!);
    }
  }
}

/** The lon/lat of a mosaic pixel's centre (or any fractional pixel position). */
export function pixelToLonLat(mosaic: Mosaic, px: number, py: number): { lon: number; lat: number } {
  const z = mosaic.range.z;
  return {
    lon: tileXToLon(mosaic.range.minX + (px + 0.5) / mosaic.tileSize, z),
    lat: tileYToLat(mosaic.range.minY + (py + 0.5) / mosaic.tileSize, z),
  };
}

export function lonLatToPixel(mosaic: Mosaic, lon: number, lat: number): { px: number; py: number } {
  const z = mosaic.range.z;
  return {
    px: (lonToTileX(lon, z) - mosaic.range.minX) * mosaic.tileSize - 0.5,
    py: (latToTileY(lat, z) - mosaic.range.minY) * mosaic.tileSize - 0.5,
  };
}

export function heightAtPixel(mosaic: Mosaic, px: number, py: number): number {
  if (px < 0 || py < 0 || px >= mosaic.width || py >= mosaic.height) return Number.NaN;
  return mosaic.heights[py * mosaic.width + px]!;
}

/**
 * Bilinear elevation at a point. Neighbours with no data are left out and the remaining weights
 * renormalised, so points near the bbox edge still get a height. NaN when none of the four has data.
 */
export function sampleHeight(mosaic: Mosaic, lon: number, lat: number): number {
  const { px, py } = lonLatToPixel(mosaic, lon, lat);
  const x0 = Math.floor(px);
  const y0 = Math.floor(py);
  const fx = px - x0;
  const fy = py - y0;
  let sum = 0;
  let weight = 0;
  for (const [dx, dy, w] of [
    [0, 0, (1 - fx) * (1 - fy)],
    [1, 0, fx * (1 - fy)],
    [0, 1, (1 - fx) * fy],
    [1, 1, fx * fy],
  ] as const) {
    const h = heightAtPixel(mosaic, x0 + dx, y0 + dy);
    if (!Number.isNaN(h) && w > 0) {
      sum += h * w;
      weight += w;
    }
  }
  if (weight === 0) {
    const h = heightAtPixel(mosaic, Math.round(px), Math.round(py));
    return h;
  }
  return sum / weight;
}

/** The lowest and highest elevation in the mosaic, ignoring pixels with no data. */
export function heightRange(mosaic: Mosaic): { min: number; max: number } {
  let min = Number.POSITIVE_INFINITY;
  let max = Number.NEGATIVE_INFINITY;
  for (const h of mosaic.heights) {
    if (Number.isNaN(h)) continue;
    if (h < min) min = h;
    if (h > max) max = h;
  }
  return { min, max };
}

/**
 * True when a pixel and its eight neighbours share one elevation at or below sea level: the flat
 * surface SRTM gives the Mediterranean, the Sea of Galilee and the Dead Sea.
 */
export function isWater(mosaic: Mosaic, px: number, py: number): boolean {
  const h = heightAtPixel(mosaic, px, py);
  if (Number.isNaN(h) || h > 0.5) return false;
  for (let dy = -1; dy <= 1; dy++) {
    for (let dx = -1; dx <= 1; dx++) {
      const n = heightAtPixel(mosaic, px + dx, py + dy);
      if (!Number.isNaN(n) && Math.abs(n - h) > 0.05) return false;
    }
  }
  return true;
}

const EARTH_RADIUS_M = 6_371_008.8;
const RAD = Math.PI / 180;

/**
 * A local east-north frame in metres around an origin (equirectangular at the origin's latitude,
 * under 1% error across this slice). Scene x is east and scene z is south, so north is -z.
 */
export interface LocalFrame {
  lon0: number;
  lat0: number;
}

export function frameFor(bounds: Bounds): LocalFrame {
  return { lon0: (bounds.west + bounds.east) / 2, lat0: (bounds.south + bounds.north) / 2 };
}

export function toLocal(frame: LocalFrame, lon: number, lat: number): { x: number; z: number } {
  return {
    x: (lon - frame.lon0) * RAD * EARTH_RADIUS_M * Math.cos(frame.lat0 * RAD),
    z: -(lat - frame.lat0) * RAD * EARTH_RADIUS_M,
  };
}

export function fromLocal(frame: LocalFrame, x: number, z: number): { lon: number; lat: number } {
  return {
    lon: frame.lon0 + x / (RAD * EARTH_RADIUS_M * Math.cos(frame.lat0 * RAD)),
    lat: frame.lat0 - z / (RAD * EARTH_RADIUS_M),
  };
}
