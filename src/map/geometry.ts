import type { BBox } from '../terrain/grid.js';
import { toMetres } from '../unreal/country.js';
import type { Frame, Point } from '../unreal/country.js';

/** Turns places and metres into pixels of the map. North is up. */
export interface Projection {
  width: number;
  height: number;
  metresPerPx: number;
  ofMetres(point: Point): Point;
  ofPlace(at: Frame): Point;
}

export function projection(origin: Frame, view: BBox, width: number): Projection {
  const nw = toMetres(origin, { lon: view.west, lat: view.north });
  const se = toMetres(origin, { lon: view.east, lat: view.south });
  const metresPerPx = (se.x - nw.x) / width;
  const ofMetres = (p: Point) => ({ x: (p.x - nw.x) / metresPerPx, y: (nw.y - p.y) / metresPerPx });
  return { width, height: Math.round((nw.y - se.y) / metresPerPx), metresPerPx, ofMetres, ofPlace: (at) => ofMetres(toMetres(origin, at)) };
}

export interface Box {
  width: number;
  height: number;
}

export const inside = (p: Point, box: Box, margin: number) =>
  p.x >= margin && p.y >= margin && p.x <= box.width - margin && p.y <= box.height - margin;

/** `to`, or where the straight way there leaves the map, `margin` pixels inside its edge. `from` must be on the map. */
export function onMap(from: Point, to: Point, box: Box, margin: number): { point: Point; outside: boolean } {
  if (!inside(from, box, margin)) throw new Error('A line on the map must have one end on the map.');
  if (inside(to, box, margin)) return { point: to, outside: false };
  const reach = (start: number, end: number, size: number) => {
    if (end < margin) return (margin - start) / (end - start);
    if (end > size - margin) return (size - margin - start) / (end - start);
    return 1;
  };
  const part = Math.min(reach(from.x, to.x, box.width), reach(from.y, to.y, box.height));
  return { point: { x: from.x + (to.x - from.x) * part, y: from.y + (to.y - from.y) * part }, outside: true };
}

/** Points along a curve from `a` to `b`. Its middle lies `bend` times its length to the right of the straight way. */
export function curve(a: Point, b: Point, bend: number, parts = 40): Point[] {
  const middle = { x: (a.x + b.x) / 2 - (b.y - a.y) * bend * 2, y: (a.y + b.y) / 2 + (b.x - a.x) * bend * 2 };
  return Array.from({ length: parts + 1 }, (_, k) => {
    const t = k / parts;
    const [p, q, r] = [(1 - t) ** 2, 2 * t * (1 - t), t ** 2];
    return { x: p * a.x + q * middle.x + r * b.x, y: p * a.y + q * middle.y + r * b.y };
  });
}

/** Cuts `start` and `end` pixels off a path, so that it stops beside a picture and not on it. */
export function shorten(path: Point[], start: number, end: number): Point[] {
  return cutStart(cutStart(path, start).reverse(), end).reverse();
}

function cutStart(path: Point[], length: number): Point[] {
  let left = length;
  for (let k = 1; k < path.length; k++) {
    const [a, b] = [path[k - 1]!, path[k]!];
    const step = Math.hypot(b.x - a.x, b.y - a.y);
    if (step > left) return [{ x: a.x + ((b.x - a.x) * left) / step, y: a.y + ((b.y - a.y) * left) / step }, ...path.slice(k)];
    left -= step;
  }
  throw new Error(`A line on the map is shorter than the ${Math.round(length)} pixels to cut off it.`);
}

/** Leaves out points closer than `gap` pixels to the last one kept, which makes the file much smaller. */
export function sparse(path: Point[], gap: number): Point[] {
  const kept = [path[0]!];
  for (const p of path.slice(1, -1)) {
    const last = kept.at(-1)!;
    if (Math.hypot(p.x - last.x, p.y - last.y) >= gap) kept.push(p);
  }
  return [...kept, path.at(-1)!];
}

/** The same path, `px` pixels to the right of itself (or left, below 0), so two roads that share a stretch both show. */
export function beside(path: Point[], px: number): Point[] {
  return path.map((p, k) => {
    const before = path[Math.max(k - 1, 0)]!;
    const after = path[Math.min(k + 1, path.length - 1)]!;
    const length = Math.hypot(after.x - before.x, after.y - before.y);
    return { x: p.x - ((after.y - before.y) / length) * px, y: p.y + ((after.x - before.x) / length) * px };
  });
}
