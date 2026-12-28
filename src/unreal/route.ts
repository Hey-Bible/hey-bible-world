import { cellOf, pointOf } from './country.js';
import type { Country, Point } from './country.js';

/** Cost of one step: `metres` along the ground, `rise` metres up (or down, below 0), into cell `to`. Infinity forbids it. */
export type StepCost = (metres: number, rise: number, to: number) => number;

/** Hours to walk a step, after Tobler: about 5 km an hour on level ground, less on a slope. */
export function walkingHours(metres: number, rise: number): number {
  return metres / 1000 / (6 * Math.exp(-3.5 * Math.abs(rise / metres + 0.05)));
}

/** A binary heap of cells by cost. */
class Queue {
  private cells: number[] = [];
  private costs: number[] = [];
  get size(): number {
    return this.cells.length;
  }
  push(cell: number, cost: number): void {
    let k = this.cells.length;
    while (k > 0) {
      const up = (k - 1) >> 1;
      if (this.costs[up]! <= cost) break;
      this.cells[k] = this.cells[up]!;
      this.costs[k] = this.costs[up]!;
      k = up;
    }
    this.cells[k] = cell;
    this.costs[k] = cost;
  }
  pop(): { cell: number; cost: number } {
    const top = { cell: this.cells[0]!, cost: this.costs[0]! };
    const cell = this.cells.pop()!;
    const cost = this.costs.pop()!;
    const n = this.cells.length;
    if (n === 0) return top;
    let k = 0;
    for (;;) {
      let down = 2 * k + 1;
      if (down >= n) break;
      if (down + 1 < n && this.costs[down + 1]! < this.costs[down]!) down++;
      if (this.costs[down]! >= cost) break;
      this.cells[k] = this.cells[down]!;
      this.costs[k] = this.costs[down]!;
      k = down;
    }
    this.cells[k] = cell;
    this.costs[k] = cost;
    return top;
  }
}

/** Steps to the 8 neighbours and the 8 knight's moves, so a path can bend by less than 45 degrees. */
const MOVES = [[1, 0], [0, 1], [-1, 0], [0, -1], [1, 1], [-1, 1], [1, -1], [-1, -1], [2, 1], [1, 2], [-2, 1], [-1, 2], [2, -1], [1, -2], [-2, -1], [-1, -2]] as const;

/** The cheapest way between two points over the land (Dijkstra's method). */
export function cheapestPath(country: Country, from: Point, to: Point, cost: StepCost): Point[] {
  const { cols, rows, spacingM, heights } = country;
  const start = cellOf(country, from);
  const goal = cellOf(country, to);
  const best = new Float64Array(heights.length).fill(Infinity);
  const previous = new Int32Array(heights.length).fill(-1);
  const queue = new Queue();
  best[start] = 0;
  queue.push(start, 0);
  while (queue.size > 0) {
    const { cell, cost: spent } = queue.pop();
    if (spent > best[cell]!) continue;
    if (cell === goal) break;
    const i = cell % cols;
    const j = (cell - i) / cols;
    for (const [di, dj] of MOVES) {
      const ni = i + di;
      const nj = j + dj;
      if (ni < 0 || nj < 0 || ni >= cols || nj >= rows) continue;
      const next = nj * cols + ni;
      const total = spent + cost(Math.hypot(di, dj) * spacingM, heights[next]! - heights[cell]!, next);
      if (total >= best[next]!) continue;
      best[next] = total;
      previous[next] = cell;
      queue.push(next, total);
    }
  }
  if (!Number.isFinite(best[goal]!)) throw new Error('There is no way between these two points.');
  const path = [];
  for (let cell = goal; cell !== -1; cell = previous[cell]!) path.push(pointOf(country, cell));
  path.reverse();
  path[0] = from;
  path[path.length - 1] = to;
  return path;
}

export function lengthOf(path: Point[]): number {
  let sum = 0;
  for (let k = 1; k < path.length; k++) sum += Math.hypot(path[k]!.x - path[k - 1]!.x, path[k]!.y - path[k - 1]!.y);
  return sum;
}

/** Rounds the corners of a path (Chaikin's method). The two ends stay where they are. */
export function smoothPath(path: Point[], times = 2): Point[] {
  let out = path;
  for (let n = 0; n < times; n++) {
    const next = [out[0]!];
    for (let k = 1; k < out.length; k++) {
      const a = out[k - 1]!;
      const b = out[k]!;
      next.push({ x: a.x * 0.75 + b.x * 0.25, y: a.y * 0.75 + b.y * 0.25 }, { x: a.x * 0.25 + b.x * 0.75, y: a.y * 0.25 + b.y * 0.75 });
    }
    next.push(out[out.length - 1]!);
    out = next;
  }
  return out;
}
