import { describe, expect, it } from 'vitest';
import { confidenceOf } from '../src/confidence.js';
import { eventsAt, eventsWith, findPlace, indexWorld, kindOf, placeLocations, primaryLocation, timeRanges, type Place } from '../src/data.js';
import { BETHLEHEM, fixtureWorld, JOURNEY } from './fixture.js';

describe('indexWorld', () => {
  it('splits entities by kind and sorts them by name', () => {
    const world = fixtureWorld();
    expect(world.places.map((p) => p.name)).toEqual(['Bethlehem', 'Nazareth']);
    expect(world.events.map((e) => e.id)).toEqual(['event.undated', 'event.journey', 'event.return']);
    expect(world.people).toHaveLength(1);
    expect(world.sources.get('openbible-geocoding')?.publisher).toBe('OpenBible.info');
  });

  it('refuses an unknown build format', () => {
    expect(() => indexWorld({ format: 2, entities: {} }, { sources: [] })).toThrow(/format 2/);
  });

  it('reads the kind from the id', () => {
    expect(kindOf('event.birth-of-jesus')).toBe('event');
    expect(() => kindOf('thing.x')).toThrow();
  });
});

describe('placeLocations', () => {
  it('lists default locations first, then alternatives with their index', () => {
    const locations = placeLocations(BETHLEHEM as Place);
    expect(locations).toHaveLength(2);
    expect(locations[0]).toMatchObject({ claimId: 'location', lat: 31.7054, basis: 'scholarly-consensus' });
    expect(locations[0]?.alternative).toBeUndefined();
    expect(locations[1]).toMatchObject({ claimId: 'place-of-birth', alternative: 0, basis: 'tradition' });
    expect(primaryLocation(BETHLEHEM as Place)?.claimId).toBe('location');
  });

  it('has no primary location for an unlocated place', () => {
    expect(primaryLocation({ id: 'place.x', name: 'X', claims: [{ id: 'a', claim: 'c', basis: 'tradition', evidence: [] }] })).toBeUndefined();
  });
});

describe('relations', () => {
  it('finds events at a place and with a person', () => {
    const world = fixtureWorld();
    expect(eventsAt(world, 'place.nazareth').map((e) => e.id)).toEqual(['event.journey', 'event.return']);
    expect(eventsWith(world, 'person.mary').map((e) => e.id)).toEqual(['event.journey']);
  });

  it('finds the journey places by id, then by name', () => {
    const world = fixtureWorld();
    expect(findPlace(world, ['place.bethlehem', 'place.bethlehem-judah'], [])?.name).toBe('Bethlehem');
    expect(findPlace(world, ['place.missing'], ['nazareth'])?.id).toBe('place.nazareth');
    expect(findPlace(world, ['event.journey'], [])).toBeUndefined();
  });

  it('collects every time range, alternatives included', () => {
    expect(timeRanges(JOURNEY)).toEqual([{ from: -7, to: -4 }, { from: 6, to: 6, approximate: false }]);
  });
});

describe('confidence', () => {
  it('derives the level from the basis with the draft rubric', () => {
    expect(confidenceOf({ basis: 'tradition' })).toBe('low');
    expect(confidenceOf({ basis: 'scholarly-majority' })).toBe('medium');
    expect(confidenceOf({ basis: 'scripture-explicit' })).toBe('high');
    expect(confidenceOf({ basis: 'divided' })).toBe('disputed');
  });

  it('prefers a level recorded by the build', () => {
    expect(confidenceOf({ basis: 'tradition', confidence: 'medium' })).toBe('medium');
    expect(confidenceOf({ basis: 'tradition', confidence: 'certain' })).toBe('low');
  });
});
