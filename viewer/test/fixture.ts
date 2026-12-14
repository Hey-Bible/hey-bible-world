import { indexWorld, type Entity, type Source, type World } from '../src/data.js';

export const SOURCES: Source[] = [
  {
    id: 'justin-martyr-dialogue-trypho',
    title: 'Justin Martyr, Dialogue with Trypho',
    publisher: 'CCEL',
    url: 'https://example.org/anf01',
    license: 'public-domain',
    attribution: 'Justin Martyr, Dialogue with Trypho (public domain).',
  },
  { id: 'openbible-geocoding', title: 'Bible Geocoding Data', publisher: 'OpenBible.info', url: 'https://example.org/geo', license: 'CC-BY-4.0' },
];

export const BETHLEHEM: Entity = {
  id: 'place.bethlehem-judah',
  name: 'Bethlehem',
  kind: 'settlement',
  claims: [
    {
      id: 'location',
      claim: 'Located at modern Bethlehem',
      basis: 'scholarly-consensus',
      location: { lat: 31.7054, lon: 35.2024 },
      evidence: [{ type: 'source', source: 'openbible-geocoding', record: 'Bethlehem 1' }],
    },
    {
      id: 'place-of-birth',
      claim: 'Born in the lower room of a house',
      basis: 'scholarly-majority',
      evidence: [{ type: 'scripture', ref: 'Luke 2:4-7' }],
      alternatives: [
        {
          claim: 'Born in a cave near the village',
          basis: 'tradition',
          location: { lat: 31.7043, lon: 35.2078 },
          evidence: [{ type: 'source', source: 'justin-martyr-dialogue-trypho', section: '78', quote: 'a certain cave <near> the village' }],
        },
      ],
    },
  ],
};

export const NAZARETH: Entity = {
  id: 'place.nazareth',
  name: 'Nazareth',
  kind: 'settlement',
  claims: [{ id: 'location', claim: 'In Galilee', basis: 'scholarly-consensus', location: { lat: 32.7021, lon: 35.2978 }, evidence: [{ type: 'scripture', ref: 'Luke 2:4' }] }],
};

export const MARY: Entity = { id: 'person.mary', name: 'Mary', claims: [{ id: 'm', claim: 'Mother of Jesus', basis: 'scripture-explicit', evidence: [{ type: 'scripture', ref: 'Luke 2:5' }] }] };

export const JOURNEY: Entity = {
  id: 'event.journey',
  name: 'Journey to Bethlehem',
  passages: ['Luke 2:1-5'],
  participants: ['person.mary'],
  places: ['place.nazareth', 'place.bethlehem-judah'],
  claims: [
    {
      id: 'date',
      claim: 'Before Herod died',
      basis: 'divided',
      time: { from: -7, to: -4 },
      evidence: [{ type: 'scripture', ref: 'Matthew 2:1' }],
      alternatives: [{ claim: 'The census of AD 6', basis: 'single-source', time: { from: 6, to: 6, approximate: false }, evidence: [{ type: 'scripture', ref: 'Luke 2:2' }] }],
    },
  ],
};

export const RETURN: Entity = {
  id: 'event.return',
  name: 'Return to Nazareth',
  passages: ['Matthew 2:19-23'],
  places: ['place.nazareth'],
  claims: [{ id: 't', claim: 'After Herod died', basis: 'scripture-explicit', time: { from: -4, to: -3 }, evidence: [{ type: 'scripture', ref: 'Matthew 2:19' }] }],
};

export const UNDATED: Entity = {
  id: 'event.undated',
  name: 'An undated event',
  passages: ['Luke 2:8'],
  claims: [{ id: 'x', claim: 'Something happened', basis: 'scripture-explicit', evidence: [{ type: 'scripture', ref: 'Luke 2:8' }] }],
};

export function fixtureWorld(): World {
  const entities = Object.fromEntries([BETHLEHEM, NAZARETH, MARY, JOURNEY, RETURN, UNDATED].map((e) => [e.id, e]));
  return indexWorld({ format: 1, entities }, { sources: SOURCES });
}
