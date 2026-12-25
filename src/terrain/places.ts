import type { Entity } from '../types.js';
import { inside, pixelOf, sample, type BBox, type Grid } from './grid.js';
import { round } from './heightmap.js';
import { latToTileY, lonToTileX } from './tiles.js';

export interface TerrainFrame {
  bbox: BBox;
  /** The corrected source-resolution grid, for elevations. */
  grid: Grid;
  /** The heightmap grid, for pixel positions. */
  heightmap: Grid;
  tileZoom: number;
  tileSize: number;
}

export interface TerrainPosition {
  lat: number;
  lon: number;
  inside: boolean;
  /** Bilinear elevation from the corrected terrain, in metres. Null outside the bbox. */
  elevation_m: number | null;
  /**
   * Position on heightmap.png. x and y are pixel coordinates in which pixel centres are whole
   * numbers; u and v run from 0 to 1 from the west and north edges of the image (image space, so
   * v = 0 is north; Blender's UV origin is bottom-left, so use 1 - v there). u and v are clamped
   * to 0..1, because the heightmap drops a leftover source column and row on the east and south.
   */
  heightmap: { x: number; y: number; u: number; v: number } | null;
  /** The web tile at the highest zoom, and the pixel within it. */
  tile: { z: number; x: number; y: number; px: number; py: number } | null;
}

export interface PlacedClaim extends TerrainPosition {
  claim: string;
  /** Index into the claim's alternatives, when the position is an alternative. */
  alternative?: number;
}

export interface PlacedPlace {
  id: string;
  name: string;
  positions: PlacedClaim[];
}

const clamp01 = (v: number) => Math.min(Math.max(v, 0), 1);

/** Where a point falls on the terrain. */
export function locate(frame: TerrainFrame, lon: number, lat: number): TerrainPosition {
  if (!inside(frame.bbox, lon, lat)) return { lat, lon, inside: false, elevation_m: null, heightmap: null, tile: null };
  const { x, y } = pixelOf(frame.heightmap, lon, lat);
  const tx = lonToTileX(lon, frame.tileZoom);
  const ty = latToTileY(lat, frame.tileZoom);
  return {
    lat,
    lon,
    inside: true,
    elevation_m: round(sample(frame.grid, lon, lat), 1),
    heightmap: {
      x: round(x, 2),
      y: round(y, 2),
      u: round(clamp01((x + 0.5) / frame.heightmap.width), 6),
      v: round(clamp01((y + 0.5) / frame.heightmap.height), 6),
    },
    tile: {
      z: frame.tileZoom,
      x: Math.floor(tx),
      y: Math.floor(ty),
      px: Math.floor((tx - Math.floor(tx)) * frame.tileSize),
      py: Math.floor((ty - Math.floor(ty)) * frame.tileSize),
    },
  };
}

interface LocatedClaim {
  id: string;
  location?: { lat: number; lon: number };
  alternatives?: { location?: { lat: number; lon: number } }[];
}

/**
 * Places every place entity that has a located claim. The default position of a claim comes
 * first; positions of its alternatives follow, so a viewer can show them too.
 */
export function placeOnTerrain(frame: TerrainFrame, places: Entity[]): PlacedPlace[] {
  const result: PlacedPlace[] = [];
  for (const place of [...places].sort((a, b) => (a.id < b.id ? -1 : a.id > b.id ? 1 : 0))) {
    const positions: PlacedClaim[] = [];
    for (const claim of place.claims as LocatedClaim[]) {
      if (claim.location) positions.push({ claim: claim.id, ...locate(frame, claim.location.lon, claim.location.lat) });
      claim.alternatives?.forEach((alt, index) => {
        if (alt.location) positions.push({ claim: claim.id, alternative: index, ...locate(frame, alt.location.lon, alt.location.lat) });
      });
    }
    if (positions.length > 0) result.push({ id: place.id, name: place.name, positions });
  }
  return result;
}
