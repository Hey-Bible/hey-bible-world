import { describe, expect, it } from 'bun:test';
import type { SceneSpec } from '../src/scenes.js';
import type { Entity } from '../src/types.js';
import { momentCard, placeCard } from '../src/unreal/explore.js';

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

describe('momentCard', () => {
  const scene = {
    id: 'galilee/a-son-lives',
    name: 'A son lives',
    summary: 'At the gate\n  of the village.\n',
    verses: ['Luke 7:12', 'Luke 7:14-15'],
    staging: {
      viewpoint: { basis: 'staging-choice', reason: 'Luke does not say\n which gate (place.nain#gate).' },
      choices: [{ id: 'gate', choice: 'A wooden\n gate', reason: 'Luke names a gate and not\n what it was made of (place.gate#wood).' }],
    },
    shots: [{ action: 'They carry him out.', verses: ['Luke 7:12'] }, { verses: ['Luke 7:14'] }],
  } as unknown as SceneSpec;
  const card = momentCard(scene, { ...NAIN, id: 'event.a-son-lives' } as Entity, 'place.nain', TITLES);

  it('says what is seen, with the verse, and skips a shot without words', () => {
    expect(card).toMatchObject({ id: 'galilee/a-son-lives', place: 'place.nain', passages: 'Luke 7:12; Luke 7:14-15', summary: 'At the gate of the village.' });
    expect(card.seen).toEqual([{ action: 'They carry him out.', passages: 'Luke 7:12' }]);
  });

  it('shows the claims of the event as sure as the validator is', () => {
    expect(card.claims.map((c) => [c.confidence, c.others.length])).toEqual([['disputed', 1], ['high', 0]]);
  });

  it('lists everything that the plan made up, with the reason', () => {
    expect(card.madeUp).toEqual([
      { choice: 'The spot where the scene stands', reason: 'Luke does not say which gate.' },
      { choice: 'A wooden gate', reason: 'Luke names a gate and not what it was made of.' },
    ]);
  });

  it('does not call the spot made up when a claim gives it', () => {
    const viewpoint = { ...scene.staging.viewpoint, basis: 'located-claim' as const, claim: 'place.nain#location' };
    const located = momentCard({ ...scene, staging: { ...scene.staging, viewpoint } }, { ...NAIN, id: 'event.a-son-lives' } as Entity, 'place.nain', TITLES);
    expect(located.madeUp.map((m) => m.choice)).toEqual(['A wooden gate']);
  });
});
