import { describe, expect, it } from 'bun:test';
import type { Grid } from '../src/terrain/grid.js';
import type { Entity } from '../src/types.js';
import { cutArea, defaultLocation, sampleSmooth } from '../src/unreal/area.js';

const BBOX = { west: 35, south: 31, east: 35.2, north: 31.2 };

/** A 0.2 degree grid at 0.001 degree whose elevation is `f(lon, lat)`. */
function gridOf(f: (lon: number, lat: number) => number): Grid {
  const width = 201;
  const height = 201;
  const data = new Float32Array(width * height);
  for (let j = 0; j < height; j++) for (let i = 0; i < width; i++) data[j * width + i] = f(35 + i * 0.001, 31.2 - j * 0.001);
  return { width, height, lon0: 35, lat0: 31.2, step: 0.001, data };
}

const slope = gridOf((lon, lat) => 500 + 1000 * (lon - 35) + 2000 * (lat - 31));
const centre = { lon: 35.1, lat: 31.1, samples: 101, spacingM: 20 };
const decode = (raw: Buffer, k: number, base: number) => (raw.readUInt16LE(k * 2) - 32768) / 128 + base;

describe('sampleSmooth', () => {
  it('reproduces source pixels and planes', () => {
    expect(sampleSmooth(slope, 35.05, 31.05)).toBeCloseTo(650, 2);
    expect(sampleSmooth(slope, 35.0504, 31.0507)).toBeCloseTo(651.8, 2);
  });
});

describe('cutArea', () => {
  it('writes heights Unreal can decode back to metres', () => {
    const { raw, heights, sidecar } = cutArea(slope, BBOX, centre);
    expect(raw.length).toBe(101 * 101 * 2);
    const middle = 50 * 101 + 50;
    expect(decode(raw, middle, sidecar.base_elevation_m)).toBeCloseTo(800, 1);
    expect(decode(raw, 7, sidecar.base_elevation_m)).toBeCloseTo(heights[7]!, 1);
    expect(sidecar.centre.elevation_m).toBeCloseTo(800, 1);
  });

  it('puts the north-west corner first and runs rows east', () => {
    const { heights } = cutArea(slope, BBOX, centre);
    expect(heights[1]!).toBeGreaterThan(heights[0]!); // the land rises to the east
    expect(heights[101]!).toBeLessThan(heights[0]!); // and falls to the south
  });

  it('keeps distances in metres', () => {
    const { heights } = cutArea(slope, BBOX, centre);
    // 2000 m of rise per degree of latitude, over 100 steps of 20 m
    expect(heights[0]! - heights[100 * 101]!).toBeCloseTo((2000 * 2000) / 111195, 1);
  });

  it('refuses an area that leaves the terrain', () => {
    expect(() => cutArea(slope, BBOX, { ...centre, spacingM: 500 })).toThrow('outside the terrain bbox');
  });

  it('takes coarser steps when the land is too tall for the usual ones', () => {
    const cliff = gridOf((lon) => (lon > 35.1 ? 1400 : 0));
    const { raw, heights, sidecar } = cutArea(cliff, BBOX, centre);
    expect(sidecar.steps_per_m).toBe(32);
    expect(sidecar.unreal_z_scale).toBe(400);
    expect((raw.readUInt16LE(0) - 32768) / 32 + sidecar.base_elevation_m).toBeCloseTo(heights[0]!, 1);
    expect((raw.readUInt16LE(100 * 2) - 32768) / 32 + sidecar.base_elevation_m).toBeCloseTo(heights[100]!, 1);
  });

  it('refuses heights that cannot be real', () => {
    const broken = gridOf((lon) => (lon > 35.1 ? 90000 : 0));
    expect(() => cutArea(broken, BBOX, centre)).toThrow('Check the terrain');
  });
});

describe('defaultLocation', () => {
  const place = (claims: unknown[]) => ({ id: 'place.x', claims }) as unknown as Entity;
  it('takes the first located claim', () => {
    expect(defaultLocation(place([{ id: 'a' }, { id: 'b', location: { lat: 1, lon: 2 } }]))).toEqual({ claim: 'b', lat: 1, lon: 2 });
  });
  it('does not fall back to an alternative', () => {
    expect(() => defaultLocation(place([{ id: 'a', alternatives: [{ location: { lat: 1, lon: 2 } }] }]))).toThrow('no location');
  });
});
