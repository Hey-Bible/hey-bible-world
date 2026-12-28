import { describe, expect, it } from 'bun:test';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { parse } from 'yaml';
import type { MapConfig } from '../src/map/config.js';
import { beside, curve, inside, onMap, projection, shorten, sparse } from '../src/map/geometry.js';
import { bandAt, blur, drawLand } from '../src/map/land.js';
import { buildMap, wrap } from '../src/map/svg.js';
import type { MapInputs } from '../src/map/svg.js';
import type { Entity } from '../src/types.js';
import type { Country } from '../src/unreal/country.js';
import type { JourneyConfig } from '../src/unreal/journey.js';
import { loadData } from '../src/load.js';

const root = join(import.meta.dir, '..');
const read = (...path: string[]) => parse(readFileSync(join(root, ...path), 'utf8')) as unknown;
const origin = { lon: 35, lat: 31 };
const view = { west: 34.9, south: 30.9, east: 35.1, north: 31.1 };

describe('geometry', () => {
  it('puts north up and the origin in the middle', () => {
    const map = projection(origin, view, 1000);
    expect(map.ofPlace(origin).x).toBeCloseTo(500);
    expect(map.ofPlace({ lon: 35, lat: 31.05 }).y).toBeLessThan(map.ofPlace(origin).y);
    expect(map.height).toBeGreaterThan(map.width); // a degree north is longer than a degree east
  });

  it('stops a line to a far place at the edge, in its true direction', () => {
    const box = { width: 100, height: 100 };
    expect(onMap({ x: 50, y: 50 }, { x: -350, y: 150 }, box, 10)).toEqual({ point: { x: 10, y: 60 }, outside: true });
    expect(onMap({ x: 50, y: 50 }, { x: 80, y: 20 }, box, 10)).toEqual({ point: { x: 80, y: 20 }, outside: false });
    expect(() => onMap({ x: -5, y: 50 }, { x: 500, y: 50 }, box, 10)).toThrow('one end on the map');
    // A place drawn on the map but within the margin of its edge counts as off the map, as `onMap` sees it.
    expect(inside({ x: 5, y: 50 }, box, 10)).toBe(false);
    expect(onMap({ x: 50, y: 50 }, { x: 5, y: 50 }, box, 10)).toEqual({ point: { x: 10, y: 50 }, outside: true });
  });

  it('bends a curve to the right of the way it goes', () => {
    const line = curve({ x: 0, y: 0 }, { x: 100, y: 0 }, 0.2);
    expect(line[20]!.x).toBeCloseTo(50);
    expect(line[20]!.y).toBeCloseTo(20); // y grows to the south
    expect(line.at(-1)).toEqual({ x: 100, y: 0 });
  });

  it('cuts, thins and moves a path', () => {
    const path = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10].map((x) => ({ x, y: 0 }));
    const cut = shorten(path, 2.5, 1.5);
    expect([cut[0]!.x, cut.at(-1)!.x]).toEqual([2.5, 8.5]);
    expect(() => shorten(path, 8, 8)).toThrow('shorter');
    expect(sparse(path, 4).map((p) => p.x)).toEqual([0, 4, 8, 10]);
    expect(beside(path, 3).every((p) => p.y === 3)).toBe(true);
  });
});

describe('land', () => {
  it('colours low and high land differently, and water flat', () => {
    expect(bandAt(-400)).not.toEqual(bandAt(700));
    const country: Country = { cols: 61, rows: 61, spacingM: 500, west: -15000, north: 15000, heights: new Float32Array(61 * 61).fill(700) };
    const water = new Uint8Array(61 * 61).map((_, k) => (k % 61 < 25 ? 1 : 0));
    const map = projection(origin, view, 60);
    const pixels = drawLand(country, water, map, origin, view.west, view.north);
    const at = (x: number) => [...pixels.slice((30 * 60 + x) * 4, (30 * 60 + x) * 4 + 3)];
    expect(at(59)).toEqual(bandAt(700));
    expect(at(2)).toEqual([0x8f, 0xb3, 0xc2]);
    expect(() => drawLand(country, water, projection(origin, { ...view, east: 36 }, 60), origin, view.west, view.north)).toThrow('measured land');
  });

  it('blurs without changing level ground', () => {
    expect([...blur(new Float32Array(12).fill(5), 4, 3, 1)]).toEqual(Array(12).fill(5));
  });
});

describe('the Nativity map', async () => {
  const { files } = await loadData(root);
  const of = (kind: string) => files.filter((f) => f.kind === kind).map((f) => f.data as Entity);
  const config = read('maps', 'nativity.yaml') as MapConfig;
  const world = read('unreal', 'journey.yaml') as JourneyConfig;
  const straight = Array.from({ length: 101 }, (_, k) => ({ x: 9000 - k * 90, y: 110800 - k * 1108 }));
  const input: MapInputs = {
    config, origin: world.origin, places: of('place'), events: of('event'), land: Buffer.from('land'),
    journey: { river: straight, roads: world.roads.map((r) => ({ id: r.id, name: r.name, claim: r.claim, km: 119.4, marks: [], path: straight })) },
  };
  const svg = buildMap(input);

  it('is the same every time and names every place, journey and passage', () => {
    expect(buildMap(input)).toBe(svg);
    for (const text of ['Nazareth', 'Bethlehem', 'Jerusalem', 'to Egypt', 'from Egypt', 'about 119 km', 'Luke 2:4-5', 'Matthew 2:13-15']) expect(svg).toContain(text);
    for (const journey of config.journeys) expect(svg).toContain(journey.title);
  });

  it('moves when a place moves in the data', () => {
    const moved = structuredClone(input.places);
    const nain = moved.find((p) => p.id === 'place.nain')!;
    (nain.claims as { location?: { lat: number } }[]).find((c) => c.location)!.location!.lat += 0.1;
    expect(buildMap({ ...input, places: moved })).not.toBe(svg);
  });

  it('draws both roads because the sources differ', () => {
    const [first] = config.journeys;
    expect(first).toMatchObject({ roads: ['hills', 'valley'] });
    const route = (of('event').find((e) => e.id === first!.event)!.claims as { id: string; basis: string }[]).find((c) => c.id === first!.claim)!;
    expect(route.basis).toBe('divided');
    expect(svg).toContain('Sources differ on the road.');
  });

  it('fits the cards to the width of the map', () => {
    const cards = (out: string) => [...out.matchAll(/<rect x="([\d.]+)" y="[\d.]+" width="([\d.]+)" height="[\d.]+" rx="26"/g)].map((m) => Number(m[1]) + Number(m[2]));
    for (const width_px of [1400, 1800, 2400]) {
      const out = buildMap({ ...input, config: { ...config, width_px } });
      expect(Math.max(...cards(out))).toBeLessThanOrEqual(width_px);
      expect(Math.max(...cards(out))).toBeGreaterThan(width_px - 50);
    }
    expect(() => buildMap({ ...input, config: { ...config, width_px: 900 } })).toThrow('too narrow');
  });

  it('makes every card tall enough for its longest text', () => {
    const [first, ...rest] = config.journeys;
    const long = { ...first!, text: `${first!.text} `.repeat(4).trim() };
    const tall = (out: string) => Number(/<rect x="[\d.]+" y="[\d.]+" width="[\d.]+" height="([\d.]+)" rx="26"/.exec(out)![1]);
    expect(tall(buildMap({ ...input, config: { ...config, journeys: [long, ...rest] } }))).toBeGreaterThan(tall(svg) + 5 * 38);
  });

  it('draws a map with no journeys and no cards', () => {
    const out = buildMap({ ...input, config: { ...config, journeys: [] } });
    const height = Number(/<svg [^>]*height="([\d.]+)"/.exec(out)![1]);
    expect(Number.isFinite(height)).toBe(true);
    expect(out).not.toContain('Infinity');
    expect(out).not.toContain('rx="26"');
  });

  it('refuses a claim, road or place that does not exist', () => {
    const [first, ...rest] = config.journeys;
    expect(() => buildMap({ ...input, config: { ...config, journeys: [{ ...first!, claim: 'nope' }, ...rest] } })).toThrow('nope');
    expect(() => buildMap({ ...input, journey: { ...input.journey, roads: [] } })).toThrow('No road "hills"');
    expect(() => buildMap({ ...input, places: [] })).toThrow('place.bethlehem-judah');
  });
});

it('wrap keeps every word and no line too long', () => {
  const text = 'They bring Jesus to the temple in Jerusalem';
  expect(wrap(text, 16).join(' ')).toBe(text);
  expect(Math.max(...wrap(text, 16).map((l) => l.length))).toBeLessThanOrEqual(16);
});
