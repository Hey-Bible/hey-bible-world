import { describe, expect, it } from 'bun:test';
import type { Grid } from '../src/terrain/grid.js';
import type { Entity } from '../src/types.js';
import { cellOf, cutCountry, encodeCountry, flood, pointOf, toMetres } from '../src/unreal/country.js';
import type { Country } from '../src/unreal/country.js';
import { buildJourney, riverPath } from '../src/unreal/journey.js';
import type { JourneyConfig } from '../src/unreal/journey.js';
import { cheapestPath, lengthOf, smoothPath, walkingHours } from '../src/unreal/route.js';

/** A flat map of 100 m cells, `cols` wide, with the origin in the north-west corner and heights from `f(col, row)`. */
function land(cols: number, rows: number, f: (i: number, j: number) => number): Country {
  const heights = new Float32Array(cols * rows);
  for (let j = 0; j < rows; j++) for (let i = 0; i < cols; i++) heights[j * cols + i] = f(i, j);
  return { cols, rows, spacingM: 100, west: 0, north: 0, heights };
}
const at = (i: number, j: number) => ({ x: i * 100, y: -j * 100 });
const walk = (metres: number, rise: number) => walkingHours(metres, rise);

describe('country', () => {
  const grid: Grid = { width: 201, height: 201, lon0: 35, lat0: 31.2, step: 0.001, data: new Float32Array(201 * 201).map((_, k) => (k % 201) * 2 - 200) };
  const bbox = { west: 35, south: 31, east: 35.2, north: 31.2 };
  const origin = { lon: 35.1, lat: 31.1 };

  it('covers the bbox with the origin on a sample', () => {
    const c = cutCountry(grid, bbox, origin, 50);
    const k = cellOf(c, { x: 0, y: 0 });
    expect(pointOf(c, k)).toEqual({ x: 0, y: 0 });
    expect(c.heights[k]!).toBeCloseTo(0, 1);
    expect(c.west).toBeGreaterThanOrEqual(toMetres(origin, { lon: 35, lat: 31.1 }).x);
    expect(c.west + c.cols * 50).toBeGreaterThan(toMetres(origin, { lon: 35.2, lat: 31.1 }).x);
  });

  it('stores land below the sea', () => {
    const raw = encodeCountry(land(2, 1, (i) => (i === 0 ? -415.26 : 1012.5)));
    expect([raw.readInt16LE(0), raw.readInt16LE(2)]).toEqual([-4153, 10125]);
  });

  it('fills water up to its shore and no further', () => {
    const c = land(7, 5, (i) => (i < 3 || i > 5 ? -10 : 20)); // a second low part lies behind a ridge
    const water = new Uint8Array(35);
    expect(flood(c, 0, (h) => h < 0, water, 2)).toBe(15);
    expect(water[2]).toBe(2);
    expect(water[6]).toBe(0);
    expect(() => flood(c, 4, (h) => h < 0, water, 2)).toThrow('not water');
  });
});

describe('cheapestPath', () => {
  it('goes straight over level ground', () => {
    const path = cheapestPath(land(30, 30, () => 0), at(2, 2), at(27, 2), walk);
    expect(lengthOf(path)).toBeCloseTo(2500);
  });

  it('walks around a hill, and through a gap in a wall', () => {
    const hill = land(41, 41, (i, j) => 600 * Math.exp(-((i - 20) ** 2 + (j - 20) ** 2) / 40));
    const middle = cheapestPath(hill, at(2, 20), at(38, 20), walk).map((p) => hill.heights[cellOf(hill, p)]!);
    expect(Math.max(...middle)).toBeLessThan(200);
    const flat = land(21, 21, () => 0);
    const path = cheapestPath(flat, at(2, 2), at(18, 2), (m, r, cell) => (cell % 21 > 8 && cell % 21 < 12 && Math.floor(cell / 21) !== 15 ? Infinity : walk(m, r)));
    expect(path.some((p) => p.y === -1500)).toBe(true);
    expect(() => cheapestPath(flat, at(2, 2), at(18, 2), (m, r, cell) => (cell % 21 > 8 && cell % 21 < 12 ? Infinity : walk(m, r)))).toThrow('no way');
  });
});

it('smoothPath keeps both ends and rounds the corner', () => {
  const path = smoothPath([at(0, 0), at(10, 0), at(10, 10)]);
  expect(path[0]).toEqual(at(0, 0));
  expect(path[path.length - 1]).toEqual(at(10, 10));
  expect(path).not.toContainEqual(at(10, 0));
  expect(lengthOf(path)).toBeLessThan(2000);
});

it('riverPath stays in the lowest ground', () => {
  const valley = land(41, 41, (i, j) => Math.abs(i - 20 - Math.round(5 * Math.sin(j / 6))) * 5 - j);
  const path = riverPath(valley, at(20, 0), at(20, 38));
  const above = path.map((p) => valley.heights[cellOf(valley, p)]! - p.y / 100); // the bed falls 1 m a row
  expect(Math.max(...above)).toBeLessThanOrEqual(5);
  expect(above.filter((h) => h === 0).length / path.length).toBeGreaterThan(0.85);
});

describe('buildJourney', () => {
  // 0.2 degrees of land with a north-south valley at 35.1 and a lake at its north end.
  const width = 201;
  const data = new Float32Array(width * width);
  for (let j = 0; j < width; j++) for (let i = 0; i < width; i++) data[j * width + i] = j < 20 && Math.abs(i - 100) < 10 ? -50 : Math.abs(i - 100) * 0.5 - j * 0.05;
  const grid: Grid = { width, height: width, lon0: 35, lat0: 31.2, step: 0.001, data };
  const place = (id: string, lat: number, lon: number) => ({ id, name: id.slice(6), claims: [{ id: 'location', location: { lat, lon } }] }) as unknown as Entity;
  const places = [place('place.a', 31.15, 35.05), place('place.b', 31.05, 35.05)];
  const config: JourneyConfig = {
    origin: 'place.b', spacing_m: 50, route_step: 2,
    water: [{ name: 'lake', at: { lat: 31.19, lon: 35.1 }, below_m: -40 }],
    river: { from: { lat: 31.178, lon: 35.1 }, to: { lat: 31.01, lon: 35.1 } },
    roads: [
      { id: 'west', name: 'West', claim: 'x', legs: [{ to: 'place.a' }, { to: 'place.b' }] },
      { id: 'east', name: 'East', claim: 'x', legs: [{ to: 'place.a' }, { ford_near: 'place.a' }, { ford_near: 'place.b', bank: 'east' }, { to: 'place.b' }] },
    ],
    stops: [{ place: 'place.a', houses: 3, size_m: [50, 50] }],
  };
  const journey = buildJourney(grid, { west: 35, south: 31, east: 35.2, north: 31.2 }, places, config);
  const riverX = journey.river[Math.floor(journey.river.length / 2)]!.x;

  it('keeps a road on its own bank and crosses the river only at the fords', () => {
    const [west, east] = journey.roads;
    expect(Math.max(...west!.path.map((p) => p.x))).toBeLessThan(riverX);
    const between = east!.path.slice(east!.marks[1]!.index + 20, east!.marks[2]!.index - 20);
    expect(between.length).toBeGreaterThan(10);
    expect(Math.min(...between.map((p) => p.x))).toBeGreaterThan(riverX - 50);
    expect(east!.km).toBeGreaterThan(west!.km);
  });

  it('starts and ends at the cited places', () => {
    expect(journey.roads[0]!.path.at(-1)).toEqual({ x: 0, y: 0 });
    expect(journey.stops[0]).toMatchObject({ name: 'a', claim: 'place.a#location' });
    expect(journey.roads[0]!.marks.map((m) => m.name)).toEqual(['a', 'b']);
  });

  it('names a place that is missing', () => {
    expect(() => buildJourney(grid, { west: 35, south: 31, east: 35.2, north: 31.2 }, places, { ...config, origin: 'place.c' })).toThrow('place.c');
  });
});
