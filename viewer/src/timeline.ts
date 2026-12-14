import { timeRanges, type Event, type TimeRange } from './data.js';

/** Historical years have no year 0: 1 BC (-1) is followed by AD 1 (1). */
export function yearsBetween(from: number, to: number): number[] {
  const years: number[] = [];
  for (let y = from; y <= to; y++) if (y !== 0) years.push(y);
  return years;
}

export function formatYear(year: number): string {
  return year < 0 ? `${-year} BC` : `AD ${year}`;
}

export function formatRange(range: TimeRange): string {
  const approx = range.approximate === false ? '' : 'c. ';
  if (range.from === range.to) return `${approx}${formatYear(range.from)}`;
  if (range.from < 0 && range.to < 0) return `${approx}${-range.from}–${-range.to} BC`;
  return `${approx}${formatYear(range.from)} – ${formatYear(range.to)}`;
}

export function overlaps(a: TimeRange, b: { from: number; to: number }): boolean {
  return a.from <= b.to && b.from <= a.to;
}

export interface TimelineEntry {
  event: Event;
  ranges: TimeRange[];
  /** True when no claim on the event gives a time; undated events stay visible. */
  undated: boolean;
  visible: boolean;
}

/**
 * Filters events to a window of years. An event is shown when any of its dated positions (default
 * or alternative) falls in the window, so filtering never hides a disputed date's other options.
 * Sorted by earliest year, undated last.
 */
export function filterEvents(events: Event[], window: { from: number; to: number }): TimelineEntry[] {
  const entries = events.map((event) => {
    const ranges = timeRanges(event);
    const undated = ranges.length === 0;
    return { event, ranges, undated, visible: undated || ranges.some((r) => overlaps(r, window)) };
  });
  const start = (e: TimelineEntry) => (e.undated ? Number.POSITIVE_INFINITY : Math.min(...e.ranges.map((r) => r.from)));
  return entries.sort((a, b) => start(a) - start(b) || a.event.name.localeCompare(b.event.name));
}
