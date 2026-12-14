import { describe, expect, it } from 'vitest';
import { DEFAULT_FLIGHT, flightPose, smoothstep } from '../src/flight.js';

const from = { x: 0, z: -100_000 };
const to = { x: -10_000, z: 10_000 };

describe('flightPose', () => {
  it('eases in and out', () => {
    expect(smoothstep(0)).toBe(0);
    expect(smoothstep(0.5)).toBe(0.5);
    expect(smoothstep(1)).toBe(1);
    expect(smoothstep(2)).toBe(1);
  });

  it('starts behind the origin and ends looking at the destination', () => {
    const ground = () => 500;
    const start = flightPose(from, to, 0, ground);
    expect(Math.hypot(start.position.x - from.x, start.position.z - from.z)).toBeCloseTo(DEFAULT_FLIGHT.back, 6);
    const end = flightPose(from, to, 1, ground);
    expect(end.target).toEqual({ x: to.x, y: 500, z: to.z });
    expect(Math.hypot(end.position.x - to.x, end.position.z - to.z)).toBeCloseTo(DEFAULT_FLIGHT.back, 6);
  });

  it('keeps its clearance over the highest ground beneath it', () => {
    const ridge = (x: number, z: number) => (Math.abs(z + 50_000) < 4000 ? 3000 : x * 0);
    for (let t = 0; t <= 1; t += 0.01) {
      const pose = flightPose(from, to, t, ridge);
      expect(pose.position.y).toBeGreaterThanOrEqual(ridge(pose.position.x, pose.position.z) + DEFAULT_FLIGHT.clearance);
    }
  });

  it('treats missing ground as sea level', () => {
    expect(flightPose(from, to, 0.5, () => Number.NaN).position.y).toBe(DEFAULT_FLIGHT.clearance);
  });
});
