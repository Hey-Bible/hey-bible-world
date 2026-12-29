import { describe, expect, it } from 'bun:test';
import type { Entity } from '../src/types.js';
import { placeCard } from '../src/unreal/explore.js';

const TITLES = new Map([['source.atlas', 'An atlas'], ['source.dig', 'A dig']]);

const NAIN = {
  id: 'place.nain',
  name: 'Nain',
  names_original: [{ text: 'Ναΐν' }],
  summary: ' A village. \n',
  claims: [
    {
      claim: 'It stood on the hill.',
      basis: 'divided',
      evidence: [
        { type: 'source', source: 'source.dig', section: 'Pottery', quote: 'Roman sherds' },
        { type: 'scripture', ref: 'Luke 7:11' },
      ],
      alternatives: [{ claim: 'It stood below.', basis: 'single-source', evidence: [{ type: 'source', source: 'source.atlas' }] }],
    },
    {
      claim: 'It is Nein today.',
      basis: 'scholarly-consensus',
      evidence: [
        { type: 'source', source: 'source.atlas', ref: '1' },
        { type: 'source', source: 'source.atlas', ref: '2' },
      ],
    },
  ],
} as unknown as Entity;

const event = (name: string, places?: string[]) => ({ id: `event.${name}`, name, places, passages: ['Luke 7:11-17', 'Luke 7:18'] }) as unknown as Entity;

describe('placeCard', () => {
  const card = placeCard(NAIN, { x: 10, y: -20 }, [event('A son lives', ['place.nain']), event('Elsewhere', ['place.cana']), event('Nowhere')], TITLES);

  it('keeps where the place is and what it is called', () => {
    expect(card).toMatchObject({ id: 'place.nain', name: 'Nain', original: 'Ναΐν', x: 10, y: -20, summary: 'A village.' });
  });

  it('leaves out the invisible joiner that fonts draw as a box', () => {
    const jerusalem = { ...NAIN, names_original: [{ text: 'לַ\u034fִם' }] } as unknown as Entity;
    expect(placeCard(jerusalem, { x: 0, y: 0 }, [], TITLES).original).toBe('לִַם');
  });

  it('says how sure each view is, by the rules of the validator', () => {
    expect(card.claims.map((c) => c.confidence)).toEqual(['disputed', 'high']);
    expect(card.claims[0]!.others).toEqual([{ claim: 'It stood below.', confidence: 'low', sources: ['An atlas'] }]);
  });

  it('names each source once, by its title', () => {
    expect(card.claims[0]!.sources).toEqual(['A dig, “Pottery”: “Roman sherds”', 'Luke 7:11']);
    expect(card.claims[1]!.sources).toEqual(['An atlas']);
  });

  it('lists only what happened there', () => {
    expect(card.events).toEqual([{ name: 'A son lives', passages: 'Luke 7:11-17; Luke 7:18' }]);
  });

  it('refuses a source that is not in the registry', () => {
    expect(() => placeCard(NAIN, { x: 0, y: 0 }, [], new Map())).toThrow('source.dig');
  });
});
