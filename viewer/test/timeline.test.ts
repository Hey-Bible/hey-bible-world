import { describe, expect, it } from 'vitest';
import type { Event } from '../src/data.js';
import { filterEvents, formatRange, formatYear, overlaps, yearsBetween } from '../src/timeline.js';
import { JOURNEY, RETURN, UNDATED } from './fixture.js';

const events = [JOURNEY, RETURN, UNDATED] as Event[];

describe('years', () => {
  it('skips year 0', () => {
    expect(yearsBetween(-2, 2)).toEqual([-2, -1, 1, 2]);
  });

  it('formats BC and AD', () => {
    expect(formatYear(-4)).toBe('4 BC');
    expect(formatYear(6)).toBe('AD 6');
    expect(formatRange({ from: -7, to: -4 })).toBe('c. 7–4 BC');
    expect(formatRange({ from: 6, to: 6, approximate: false })).toBe('AD 6');
    expect(formatRange({ from: -2, to: 1 })).toBe('c. 2 BC – AD 1');
  });

  it('detects overlap inclusively', () => {
    expect(overlaps({ from: -7, to: -4 }, { from: -4, to: 1 })).toBe(true);
    expect(overlaps({ from: -7, to: -4 }, { from: -3, to: 1 })).toBe(false);
  });
});

describe('filterEvents', () => {
  it('shows everything in the full window, earliest first and undated last', () => {
    const entries = filterEvents(events, { from: -10, to: 7 });
    expect(entries.map((e) => [e.event.id, e.visible])).toEqual([
      ['event.journey', true],
      ['event.return', true],
      ['event.undated', true],
    ]);
    expect(entries[2]?.undated).toBe(true);
  });

  it('keeps an event when only an alternative date is in the window', () => {
    const visible = filterEvents(events, { from: 1, to: 7 }).filter((e) => e.visible).map((e) => e.event.id);
    expect(visible).toEqual(['event.journey', 'event.undated']);
  });

  it('hides events dated entirely outside the window', () => {
    const entries = filterEvents(events, { from: -10, to: -8 });
    expect(entries.find((e) => e.event.id === 'event.return')?.visible).toBe(false);
    expect(entries.find((e) => e.event.id === 'event.journey')?.visible).toBe(false);
  });
});
