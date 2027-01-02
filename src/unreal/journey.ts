import type { BBox, Grid } from '../terrain/grid.js';
import type { Entity } from '../types.js';
import { defaultLocation } from './area.js';
import { cellOf, cutCountry, flood, pointOf, toMetres } from './country.js';
import type { Country, Frame, Point } from './country.js';
import { cheapestPath, lengthOf, smoothPath, walkingHours } from './route.js';

export type Leg =
  | { to: string; beside_m?: [number, number] }
  | { ford_near: string; bank?: 'east' };

export interface JourneyConfig {
  origin: string;
  spacing_m: number;
  route_step: number;
  water: { name: string; at: Frame; below_m: number; north_of?: number }[];
  river: { from: Frame; to: Frame };
  roads: { id: string; name: string; claim: string; legs: Leg[] }[];
  stops: Stop[];
}

/** A village to build. `size_m` is half its width east and north, `off_m` its middle, from the cited point. */
export interface Stop {
  place: string;
  houses: number;
  size_m: [number, number];
  off_m?: [number, number];
  /** How far a spring keeps dry land green. */
  oasis_m?: number;
  /** For its houses and trees, where it was added after the others: without one, they would all move. */
  seed?: number;
}

export interface Road {
  id: string;
  name: string;
  claim: string;
  km: number;
  /** Where each leg ends: the index into `path`. */
  marks: { name: string; index: number }[];
  path: Point[];
}

export interface Journey {
  country: Country;
  /** 0 is land; 1, 2, 3 are the waters in the order of the config. */
  water: Uint8Array;
  river: Point[];
  roads: Road[];
  stops: (Stop & { name: string; claim: string; x: number; y: number })[];
}

/** Every `step`th height, for finding roads. */
export function thin(country: Country, step: number): Country {
  const cols = Math.floor((country.cols - 1) / step) + 1;
  const rows = Math.floor((country.rows - 1) / step) + 1;
  const heights = new Float32Array(cols * rows);
  for (let j = 0; j < rows; j++) for (let i = 0; i < cols; i++) heights[j * cols + i] = country.heights[j * step * country.cols + i * step]!;
  return { ...country, cols, rows, spacingM: country.spacingM * step, heights };
}

/** The line of the river: the cheapest path when every metre above the lowest ground of its row costs dearly. */
export function riverPath(land: Country, from: Point, to: Point): Point[] {
  const { cols, rows, heights, spacingM, west } = land;
  const reach = Math.ceil(9000 / spacingM);
  const floor = new Float32Array(rows).fill(Infinity);
  for (let j = 0; j < rows; j++) {
    const t = Math.min(Math.max((land.north - j * spacingM - from.y) / (to.y - from.y), 0), 1);
    const middle = Math.round((from.x + (to.x - from.x) * t - west) / spacingM);
    for (let i = Math.max(0, middle - reach); i <= Math.min(cols - 1, middle + reach); i++) floor[j] = Math.min(floor[j]!, heights[j * cols + i]!);
  }
  return cheapestPath(land, from, to, (metres, _rise, cell) => {
    const above = Math.max(0, heights[cell]! - floor[Math.floor(cell / cols)]!);
    return metres * (1 + above * above);
  });
}

/** Marks the cells within one cell of the river, so no step can jump it, and the easternmost river cell of each row. */
function riverBarrier(land: Country, river: Point[]): { wet: Uint8Array; eastEdge: Int32Array } {
  const wet = new Uint8Array(land.heights.length);
  const eastEdge = new Int32Array(land.rows).fill(-1);
  for (let k = 1; k < river.length; k++) {
    const a = river[k - 1]!;
    const b = river[k]!;
    const parts = Math.ceil(Math.hypot(b.x - a.x, b.y - a.y) / (land.spacingM / 2));
    for (let n = 0; n <= parts; n++) {
      const cell = cellOf(land, { x: a.x + ((b.x - a.x) * n) / parts, y: a.y + ((b.y - a.y) * n) / parts });
      const row = Math.floor(cell / land.cols);
      for (let dj = -1; dj <= 1; dj++) for (let di = -1; di <= 1; di++) wet[cell + dj * land.cols + di] = 1;
      eastEdge[row] = Math.max(eastEdge[row]!, cell % land.cols);
    }
  }
  return { wet, eastEdge };
}

function nearest(path: Point[], to: Point): Point {
  return path.reduce((best, p) => (Math.hypot(p.x - to.x, p.y - to.y) < Math.hypot(best.x - to.x, best.y - to.y) ? p : best));
}

/** Puts the legs one after the other, without repeating the point where two of them meet. */
function joined(legs: Point[][]): { path: Point[]; ends: number[] } {
  const path: Point[] = [];
  const ends: number[] = [];
  for (const leg of legs) {
    path.push(...(path.length > 0 ? leg.slice(1) : leg));
    ends.push(path.length - 1);
  }
  return { path, ends };
}

export function buildJourney(grid: Grid, bbox: BBox, places: Entity[], config: JourneyConfig): Journey {
  const find = (id: string) => {
    const place = places.find((p) => p.id === id);
    if (!place) throw new Error(`No place "${id}" in data/places/.`);
    return { name: place.name, ...defaultLocation(place) };
  };
  const origin = find(config.origin);
  const at = (id: string) => toMetres(origin, find(id));
  const country = cutCountry(grid, bbox, origin, config.spacing_m);

  const water = new Uint8Array(country.heights.length);
  config.water.forEach((w, n) => {
    const limit = w.north_of === undefined ? -Infinity : toMetres(origin, { lat: w.north_of, lon: w.at.lon }).y;
    flood(country, cellOf(country, toMetres(origin, w.at)), (h, cell) => h < w.below_m && pointOf(country, cell).y > limit, water, n + 1);
  });

  const land = thin(country, config.route_step);
  const river = riverPath(land, toMetres(origin, config.river.from), toMetres(origin, config.river.to));
  const { wet, eastEdge } = riverBarrier(land, river);
  const lakeAt = (cell: number) => {
    const p = pointOf(land, cell);
    return water[cellOf(country, p)]! > 0;
  };

  const roads = config.roads.map((road) => {
    const stops = road.legs.map((leg) => {
      if ('ford_near' in leg) return { name: 'ford', point: nearest(river, at(leg.ford_near)), ford: true, east: leg.bank === 'east' };
      const p = at(leg.to);
      const [dx, dy] = leg.beside_m ?? [0, 0];
      return { name: leg.beside_m ? `near ${find(leg.to).name}` : find(leg.to).name, point: { x: p.x + dx, y: p.y + dy }, ford: false, east: false };
    });
    const fords = stops.filter((s) => s.ford).map((s) => s.point);
    const legs = stops.slice(1).map((stop, k) =>
      cheapestPath(land, stops[k]!.point, stop.point, (metres, rise, cell) => {
        const p = pointOf(land, cell);
        const atFord = fords.some((f) => Math.hypot(f.x - p.x, f.y - p.y) < 4 * land.spacingM);
        if (wet[cell] && !atFord) return Infinity;
        if (stop.east && !atFord && cell % land.cols < eastEdge[Math.floor(cell / land.cols)]!) return Infinity;
        return lakeAt(cell) ? Infinity : walkingHours(metres, rise);
      }),
    );
    const { path, ends } = joined(legs.map((leg) => smoothPath(leg)));
    const marks = [{ name: stops[0]!.name, index: 0 }, ...ends.map((index, k) => ({ name: stops[k + 1]!.name, index }))];
    return { id: road.id, name: road.name, claim: road.claim, km: Math.round(lengthOf(path) / 100) / 10, marks, path };
  });

  const stops = config.stops.map((stop) => {
    const { claim, name } = find(stop.place);
    const { x, y } = at(stop.place);
    return { ...stop, name, claim: `${stop.place}#${claim}`, x, y };
  });
  return { country, water, river: smoothPath(river, 3), roads, stops };
}
