import type { BBox, Grid } from '../terrain/grid.js';
import { sampleSmooth } from './area.js';

export const M_PER_DEG = (Math.PI / 180) * 6371008.8;
/** Heights are stored as whole tenths of a metre, which keeps the Dead Sea and the hills in 16 bits. */
export const COUNTRY_STEPS_PER_M = 10;

export interface Point {
  x: number;
  y: number;
}

/** Metres east and north of an origin. A flat map: distances east to west are exact at the origin's latitude only. */
export interface Frame {
  lon: number;
  lat: number;
}

export function toMetres(frame: Frame, at: Frame): Point {
  return { x: (at.lon - frame.lon) * M_PER_DEG * Math.cos((frame.lat * Math.PI) / 180), y: (at.lat - frame.lat) * M_PER_DEG };
}

/** A grid of heights in metres. Row 0 is the north edge, column 0 the west edge. */
export interface Country {
  cols: number;
  rows: number;
  spacingM: number;
  /** Metres east and north of the origin, at the north-west sample. */
  west: number;
  north: number;
  heights: Float32Array;
}

/** Samples the whole bbox every `spacingM` metres, with the origin on a sample. */
export function cutCountry(grid: Grid, bbox: BBox, origin: Frame, spacingM: number): Country {
  const nw = toMetres(origin, { lon: bbox.west, lat: bbox.north });
  const se = toMetres(origin, { lon: bbox.east, lat: bbox.south });
  const west = Math.ceil(nw.x / spacingM) * spacingM;
  const north = Math.floor(nw.y / spacingM) * spacingM;
  const cols = Math.floor((se.x - west) / spacingM) + 1;
  const rows = Math.floor((north - se.y) / spacingM) + 1;
  const perDegLon = M_PER_DEG * Math.cos((origin.lat * Math.PI) / 180);
  const heights = new Float32Array(cols * rows);
  for (let j = 0; j < rows; j++) {
    const lat = origin.lat + (north - j * spacingM) / M_PER_DEG;
    for (let i = 0; i < cols; i++) heights[j * cols + i] = sampleSmooth(grid, origin.lon + (west + i * spacingM) / perDegLon, lat);
  }
  return { cols, rows, spacingM, west, north, heights };
}

export function cellOf(country: Country, at: Point): number {
  const i = Math.round((at.x - country.west) / country.spacingM);
  const j = Math.round((country.north - at.y) / country.spacingM);
  if (i < 0 || j < 0 || i >= country.cols || j >= country.rows) throw new Error(`${at.x}, ${at.y} is outside the land.`);
  return j * country.cols + i;
}

export function pointOf(country: Country, cell: number): Point {
  return { x: country.west + (cell % country.cols) * country.spacingM, y: country.north - Math.floor(cell / country.cols) * country.spacingM };
}

/** Every cell joined to `start` through cells that `wet` accepts, marked with `mark` in `into`. Returns how many. */
export function flood(country: Country, start: number, wet: (height: number, cell: number) => boolean, into: Uint8Array, mark: number): number {
  const { cols, heights } = country;
  if (!wet(heights[start]!, start)) throw new Error(`Cell ${start} is ${heights[start]!.toFixed(1)} m high, which is not water.`);
  const open = [start];
  into[start] = mark;
  let count = 0;
  while (open.length > 0) {
    const cell = open.pop()!;
    count++;
    const i = cell % cols;
    for (const next of [i > 0 ? cell - 1 : -1, i < cols - 1 ? cell + 1 : -1, cell - cols, cell + cols]) {
      if (next < 0 || next >= heights.length || into[next] === mark || !wet(heights[next]!, next)) continue;
      into[next] = mark;
      open.push(next);
    }
  }
  return count;
}

export function encodeCountry(country: Country): Buffer {
  const raw = Buffer.alloc(country.heights.length * 2);
  for (let k = 0; k < country.heights.length; k++) raw.writeInt16LE(Math.round(country.heights[k]! * COUNTRY_STEPS_PER_M), k * 2);
  return raw;
}
