import type { BBox, Grid } from '../terrain/grid.js';
import { inside, pixelOf } from '../terrain/grid.js';
import { round } from '../terrain/heightmap.js';
import type { Entity } from '../types.js';

const M_PER_DEG = (Math.PI / 180) * 6371008.8;
/** Unreal stores landscape heights in 16 bits: 32768 is zero and one step is 1/128 m at a z scale of 100. A larger z scale makes the steps coarser. */
const UNREAL_ZERO = 32768;
const UNREAL_STEPS_PER_M = 128;
/** 1/2 m steps already hold 32 km of height. */
const MIN_STEPS_PER_M = 2;

export interface AreaOptions {
  lon: number;
  lat: number;
  /** Samples along each side. Unreal landscapes need particular sizes, such as 1009 or 2017. */
  samples: number;
  /** Distance between samples in metres. */
  spacingM: number;
}

export interface AreaSidecar {
  format: 1;
  file: string;
  encoding: string;
  steps_per_m: number;
  unreal_z_scale: number;
  samples: number;
  spacing_m: number;
  centre: { lon: number; lat: number; elevation_m: number };
  /** Added back to a decoded height to get metres above sea level. */
  base_elevation_m: number;
  elevation_m: { min: number; max: number };
}

export interface Area {
  heights: Float32Array;
  raw: Buffer;
  sidecar: AreaSidecar;
}

/** Catmull-Rom weights: smooth, and exact at the source pixels. */
function weights(t: number): [number, number, number, number] {
  const t2 = t * t;
  const t3 = t2 * t;
  return [(-t3 + 2 * t2 - t) / 2, (3 * t3 - 5 * t2 + 2) / 2, (-3 * t3 + 4 * t2 + t) / 2, (t3 - t2) / 2];
}

/** Bicubic elevation at a point, so land finer than the source pixels has no visible facets. */
export function sampleSmooth(grid: Grid, lon: number, lat: number): number {
  const { x, y } = pixelOf(grid, lon, lat);
  const x0 = Math.floor(x);
  const y0 = Math.floor(y);
  const wx = weights(x - x0);
  const wy = weights(y - y0);
  const clamp = (v: number, size: number) => Math.min(Math.max(v, 0), size - 1);
  let sum = 0;
  for (let j = 0; j < 4; j++) {
    const row = clamp(y0 + j - 1, grid.height) * grid.width;
    for (let i = 0; i < 4; i++) sum += wy[j]! * wx[i]! * grid.data[row + clamp(x0 + i - 1, grid.width)]!;
  }
  return sum;
}

/**
 * Cuts a square around a point, in metres, as an Unreal landscape heightmap: 16-bit little-endian,
 * north-west sample first, rows running east.
 */
export function cutArea(grid: Grid, bbox: BBox, options: AreaOptions): Area {
  const { lon, lat, samples, spacingM } = options;
  const half = ((samples - 1) / 2) * spacingM;
  const dLat = half / M_PER_DEG;
  const mPerDegLon = M_PER_DEG * Math.cos((lat * Math.PI) / 180);
  const dLon = half / mPerDegLon;
  if (!inside(bbox, lon - dLon, lat - dLat) || !inside(bbox, lon + dLon, lat + dLat)) {
    throw new Error(`The ${round((half * 2) / 1000, 1)} km square around ${lat}, ${lon} reaches outside the terrain bbox.`);
  }

  const heights = new Float32Array(samples * samples);
  let min = Infinity;
  let max = -Infinity;
  for (let j = 0; j < samples; j++) {
    const sampleLat = lat + (half - j * spacingM) / M_PER_DEG;
    for (let i = 0; i < samples; i++) {
      const h = sampleSmooth(grid, lon + (i * spacingM - half) / mPerDegLon, sampleLat);
      heights[j * samples + i] = h;
      if (h < min) min = h;
      if (h > max) max = h;
    }
  }

  const base = Math.round((min + max) / 2);
  const reach = Math.max(max - base, base - min);
  let stepsPerM = UNREAL_STEPS_PER_M;
  // Keep half a step of room, so the highest sample cannot round up past 65535.
  while (reach * stepsPerM >= UNREAL_ZERO - 1) stepsPerM /= 2;
  if (stepsPerM < MIN_STEPS_PER_M) throw new Error(`The area spans ${round(max - min, 0)} m, which is more than there is on Earth. Check the terrain.`);
  const raw = Buffer.alloc(heights.length * 2);
  for (let k = 0; k < heights.length; k++) raw.writeUInt16LE(Math.round((heights[k]! - base) * stepsPerM) + UNREAL_ZERO, k * 2);

  const sidecar: AreaSidecar = {
    format: 1,
    file: 'heightmap.r16',
    encoding: 'uint16 little-endian; metres = (value - 32768) / steps_per_m + base_elevation_m; north-west first, rows run east',
    steps_per_m: stepsPerM,
    unreal_z_scale: (100 * UNREAL_STEPS_PER_M) / stepsPerM,
    samples,
    spacing_m: spacingM,
    centre: { lon, lat, elevation_m: round(sampleSmooth(grid, lon, lat), 2) },
    base_elevation_m: base,
    elevation_m: { min: round(min, 2), max: round(max, 2) },
  };
  return { heights, raw, sidecar };
}

/** The location of a place's default position, and the claim it comes from. Alternatives do not count. */
export function defaultLocation(place: Entity): { claim: string; lon: number; lat: number } {
  const claims = place.claims as { id: string; location?: { lat: number; lon: number } }[];
  const located = claims.find((c) => c.location);
  if (!located?.location) throw new Error(`${place.id} has no location in the data, so there is nothing to centre on.`);
  return { claim: located.id, lon: located.location.lon, lat: located.location.lat };
}
