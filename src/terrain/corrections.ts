import type { BBox, Grid } from './grid.js';

export type Area = { bbox: BBox } | { polygon: [number, number][] };

export type Operation = { type: 'flatten-to'; elevation_m: number } | { type: 'boundary-mean' } | { type: 'ignore' };

export interface Correction {
  id: string;
  name: string;
  claim: string;
  basis: string;
  evidence: unknown[];
  area: Area;
  operation: Operation;
}

export interface CorrectionReport {
  id: string;
  operation: Operation['type'];
  /** Source pixels whose centre is inside the area. */
  pixels: number;
  /** The elevation range inside the area before and after, in metres. Null when no pixel is inside. */
  before: { min: number; max: number } | null;
  after: { min: number; max: number } | null;
}

function ring(area: Area): [number, number][] {
  if ('polygon' in area) return area.polygon;
  const { west, south, east, north } = area.bbox;
  return [
    [west, south],
    [east, south],
    [east, north],
    [west, north],
  ];
}

/** Even-odd point-in-polygon test. */
export function inPolygon(points: [number, number][], lon: number, lat: number): boolean {
  let result = false;
  for (let i = 0, j = points.length - 1; i < points.length; j = i++) {
    const [xi, yi] = points[i]!;
    const [xj, yj] = points[j]!;
    if (yi > lat !== yj > lat && lon < ((xj - xi) * (lat - yi)) / (yj - yi) + xi) result = !result;
  }
  return result;
}

/** Marks the grid pixels whose centre lies in the area. A bbox includes its edges. */
export function areaMask(grid: Grid, area: Area): Uint8Array {
  const mask = new Uint8Array(grid.width * grid.height);
  const eps = grid.step * 1e-6;
  for (let j = 0; j < grid.height; j++) {
    const lat = grid.lat0 - j * grid.step;
    for (let i = 0; i < grid.width; i++) {
      const lon = grid.lon0 + i * grid.step;
      let hit: boolean;
      if ('bbox' in area) {
        const b = area.bbox;
        hit = lon >= b.west - eps && lon <= b.east + eps && lat >= b.south - eps && lat <= b.north + eps;
      } else {
        hit = inPolygon(ring(area), lon, lat);
      }
      if (hit) mask[j * grid.width + i] = 1;
    }
  }
  return mask;
}

function rangeOf(grid: Grid, mask: Uint8Array): { min: number; max: number } | null {
  let min = Infinity;
  let max = -Infinity;
  for (let k = 0; k < mask.length; k++) {
    if (!mask[k]) continue;
    const v = grid.data[k]!;
    if (v < min) min = v;
    if (v > max) max = v;
  }
  return min === Infinity ? null : { min, max };
}

/** Mean of the pixels that are outside the mask but touch it (4-neighbours). */
function boundaryMean(grid: Grid, mask: Uint8Array): number | null {
  const { width, height } = grid;
  let sum = 0;
  let n = 0;
  for (let j = 0; j < height; j++) {
    for (let i = 0; i < width; i++) {
      const k = j * width + i;
      if (mask[k]) continue;
      const touches =
        (i > 0 && mask[k - 1]) || (i < width - 1 && mask[k + 1]) || (j > 0 && mask[k - width]) || (j < height - 1 && mask[k + width]);
      if (touches) {
        sum += grid.data[k]!;
        n++;
      }
    }
  }
  return n === 0 ? null : sum / n;
}

/** Applies the corrections in order, in place, and reports what each one changed. */
export function applyCorrections(grid: Grid, corrections: Correction[]): CorrectionReport[] {
  return corrections.map((correction) => {
    const mask = areaMask(grid, correction.area);
    const pixels = mask.reduce((n, m) => n + m, 0);
    const before = rangeOf(grid, mask);
    const op = correction.operation;
    let value: number | null = null;
    if (op.type === 'flatten-to') value = op.elevation_m;
    if (op.type === 'boundary-mean') value = boundaryMean(grid, mask);
    if (value !== null) {
      for (let k = 0; k < mask.length; k++) if (mask[k]) grid.data[k] = value;
    }
    return { id: correction.id, operation: op.type, pixels, before, after: rangeOf(grid, mask) };
  });
}
