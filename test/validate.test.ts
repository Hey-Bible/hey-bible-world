import { readdir, readFile, rm, writeFile } from 'node:fs/promises';
import { join } from 'node:path';
import { describe, expect, it, spyOn } from 'bun:test';
import { addLines, emptyIndex, expandPassage, normalizeStrongs, strongsMatch } from '../src/validate/bible.js';
import { parsePassage, verseKey } from '../src/validate/refs.js';
import { renderReport } from '../src/validate/report.js';
import { assess } from '../src/validate/rubric.js';
import { runValidation } from '../src/validate/run.js';
import { normalizeText, stripMarkup } from '../src/validate/texts.js';
import { distanceKm } from '../src/validate/validate.js';
import { sampleWith } from './helpers.js';

/** Runs the validator over the sample data with some files added or replaced. */
async function errorsWith(files: Record<string, string | null>): Promise<string[]> {
  const result = await runValidation(await sampleWith(files), { cacheDerived: false });
  if (!result.content) return result.structural.map((p) => `STRUCTURE ${p.path}: ${p.message}`);
  return result.content.errors.map((e) => `${e.entity}${e.where ? ` (${e.where})` : ''}: ${e.message}`);
}

const place = (claims: string, extra = '') =>
  `id: place.test\nname: Test\nkind: settlement\nnames_original: [{ lang: greek, text: Βηθλέεμ, strongs: G965 }, { lang: hebrew, text: בית לחם, strongs: H1035 }]\n${extra}claims:\n${claims}`;
const PLACE = 'data/places/test.yaml';

describe('the sample data', () => {
  it('passes every check and gets the expected confidence levels', async () => {
    const result = await runValidation(await sampleWith(), { cacheDerived: false });
    expect(result.content?.errors).toEqual([]);
    const levels = Object.fromEntries(result.content!.claims.map((c) => [`${c.entity}#${c.claim}`, c.confidence]));
    expect(levels).toEqual({
      'event.birth-of-jesus#during-herods-reign': 'high',
      'person.jesus#born-in-bethlehem': 'high',
      'place.bethlehem-judah#birthplace-of-jesus': 'high',
      'place.bethlehem-judah#location': 'high',
      'place.bethlehem-judah#place-of-birth': 'low',
    });
    const cave = result.content!.claims.find((c) => c.claim === 'place-of-birth');
    expect(cave?.alternatives.map((a) => a.confidence)).toEqual(['medium']);
  });

  it('gives the same result from the derived Bible index it caches as from the source files', async () => {
    const root = await sampleWith();
    const fresh = await runValidation(root, { cacheDerived: false });
    const first = await runValidation(root, { cacheDerived: true });
    const derived = await readdir(join(root, 'sources', 'cache', 'derived'));
    expect(derived).toEqual([expect.stringMatching(/^bible-index-[0-9a-f]{16}\.json$/)]);
    const second = await runValidation(root, { cacheDerived: true });
    expect(first.content).toEqual(fresh.content);
    expect(second.content).toEqual(fresh.content);
    // A citation that only passes if the cached verses and Strong's numbers were reloaded intact.
    const bad = await sampleWith({ [PLACE]: place(`  - id: a
    claim: c
    basis: scripture-explicit
    evidence: [{ type: scripture, ref: "Luke 2:99" }, { type: scripture, ref: "Micah 5:2" }]
`) });
    await runValidation(bad, { cacheDerived: true });
    const cached = await runValidation(bad, { cacheDerived: true });
    expect(cached.content?.errors.map((e) => e.message)).toEqual(['Luke 2:99: verse 2:99 does not exist']);
  });
});

describe('the files the validator reads', () => {
  it('rebuilds a damaged Bible index and says so', async () => {
    const root = await sampleWith();
    await runValidation(root, { cacheDerived: true });
    const folder = join(root, 'sources', 'cache', 'derived');
    const path = join(folder, (await readdir(folder))[0]!);
    const intact = await readFile(path, 'utf8');
    await writeFile(path, intact.slice(0, 100));

    const warn = spyOn(console, 'warn').mockImplementation(() => {});
    try {
      expect((await runValidation(root, { cacheDerived: true })).content?.errors).toEqual([]);
      expect(warn.mock.calls.flat().join()).toContain('is damaged and will be rebuilt');
    } finally {
      warn.mockRestore();
    }
    expect(await readFile(path, 'utf8')).toBe(intact);
    expect(await readdir(folder)).toHaveLength(1); // no temporary file left over
  });

  it('says how to download a missing source', async () => {
    const root = await sampleWith();
    await rm(join(root, 'sources', 'cache'), { recursive: true });
    await expect(runValidation(root, { cacheDerived: false })).rejects.toThrow('Run `bun run sources:fetch` first');
  });
});

describe('scripture citations', () => {
  it('rejects verses, chapters and books that do not exist', async () => {
    const errors = await errorsWith({
      [PLACE]: place(`  - id: a
    claim: c
    basis: scripture-explicit
    evidence:
      - { type: scripture, ref: "Luke 2:99" }
      - { type: scripture, ref: "Luke 9:1" }
      - { type: scripture, ref: "Hezekiah 1:1" }
`),
    });
    expect(errors).toEqual([
      'place.test (a): Luke 2:99: verse 2:99 does not exist',
      'place.test (a): Luke 9:1: chapter 9 does not exist',
      'place.test (a): "Hezekiah" is not a book name we recognize (use the full English name, e.g. "Song of Solomon")',
    ]);
  });

  it('requires at least one cited passage to name the entity, by Strong\'s number', async () => {
    const errors = await errorsWith({
      [PLACE]: place(`  - id: a
    claim: Birthplace of Jesus
    basis: scripture-explicit
    evidence: [{ type: scripture, ref: "Luke 1:31" }]
`),
    });
    expect(errors).toEqual(['place.test (a): none of the cited passages mention this entity (G965, H1035); cite a passage that names it']);
  });

  it('finds Bethlehem in Micah 5:2 under English numbering (Hebrew 5:1), and not in Micah 1:1', async () => {
    const claim = (ref: string) => `  - id: a
    claim: c
    basis: scripture-explicit
    evidence: [{ type: scripture, ref: "${ref}" }]
`;
    expect(await errorsWith({ [PLACE]: place(claim('Micah 5:2')) })).toEqual([]);
    expect(await errorsWith({ [PLACE]: place(claim('Micah 1:1')) })).toHaveLength(1);
  });

  it('passes the Micah example by design: the verse names Bethlehem, and only the verifier can tell the claim is wrong', async () => {
    const errors = await errorsWith({
      [PLACE]: place(`  - id: home-of-micah
    claim: Bethlehem was the home of the prophet Micah
    basis: scripture-explicit
    evidence: [{ type: scripture, ref: "Micah 5:2" }]
`),
    });
    expect(errors).toEqual([]);
  });

  it('checks entity-level passages on events', async () => {
    const errors = await errorsWith({
      'data/events/test.yaml': `id: event.test\nname: Test\npassages: ["Luke 2:1-9"]\nclaims:\n  - { id: a, claim: c, basis: scripture-explicit, evidence: [{ type: scripture, ref: "Luke 2:1" }] }\n`,
    });
    expect(errors).toEqual(['event.test (passages): Luke 2:1-9: verse 2:8 does not exist']);
  });
});

describe('source citations', () => {
  const sourceClaim = (evidence: string, basis = 'tradition') => `  - id: a
    claim: c
    basis: ${basis}
    evidence:
      - ${evidence}
`;

  it('rejects sources that are not in the registry, and rejected sources', async () => {
    expect(await errorsWith({ [PLACE]: place(sourceClaim('{ type: source, source: my-blog, quote: "x" }')) })).toEqual([
      'place.test (a): source "my-blog" is not in sources/registry.yaml',
    ]);
    expect(await errorsWith({ [PLACE]: place(sourceClaim('{ type: source, source: stepbible-ttesv, quote: "x" }')) })).toEqual([
      'place.test (a): source "stepbible-ttesv" was rejected (NonCommercial terms are incompatible with CC BY-SA.) and cannot be cited',
    ]);
  });

  it('finds a quote across line breaks, and rejects a quote the source does not contain', async () => {
    const real = '{ type: source, source: justin-martyr-dialogue-trypho, quote: "since Joseph could not find a lodging in that village, he took up his quarters in a certain cave" }';
    expect(await errorsWith({ [PLACE]: place(sourceClaim(real)) })).toEqual([]);
    const invented = '{ type: source, source: justin-martyr-dialogue-trypho, quote: "Jesus was born in a stable behind the inn" }';
    expect(await errorsWith({ [PLACE]: place(sourceClaim(invented)) })).toEqual([
      'place.test (a): the quote was not found in justin-martyr-dialogue-trypho: "Jesus was born in a stable behind the inn"',
    ]);
  });

  it('finds quotes in the values of JSON and JSON Lines sources, but not in their field names', async () => {
    const quoted = (source: string, quote: string) => errorsWith({ [PLACE]: place(sourceClaim(`{ type: source, source: ${source}, quote: "${quote}" }`)) });
    expect(await quoted('theographic', 'bethlehem_218')).toEqual([]);
    expect(await quoted('openbible-geocoding', 'Bethlehem 1')).toEqual([]);
    expect(await quoted('theographic', 'displayTitle')).toEqual(['place.test (a): the quote was not found in theographic: "displayTitle"']);
    expect(await quoted('openbible-geocoding', 'friendly_id')).toEqual(['place.test (a): the quote was not found in openbible-geocoding: "friendly_id"']);
  });

  it('rejects records that do not exist, and sources that cannot be cited by record', async () => {
    expect(await errorsWith({ [PLACE]: place(sourceClaim('{ type: source, source: openbible-geocoding, record: "Bethlehem 9" }')) })).toEqual([
      'place.test (a): record "Bethlehem 9" does not exist in openbible-geocoding',
    ]);
    expect(await errorsWith({ [PLACE]: place(sourceClaim('{ type: source, source: theographic, record: "bethlehem_218" }')) })).toEqual([]);
    expect(await errorsWith({ [PLACE]: place(sourceClaim('{ type: source, source: justin-martyr-dialogue-trypho, record: "78" }')) })).toEqual([
      'place.test (a): justin-martyr-dialogue-trypho cannot be cited by record; cite it with a quote',
    ]);
  });
});

describe('locations', () => {
  const located = (lat: number, lon: number) => `  - id: a
    claim: c
    basis: scholarly-consensus
    location: { lat: ${lat}, lon: ${lon} }
    evidence: [{ type: source, source: openbible-geocoding, record: "Bethlehem 1" }]
`;

  it('accepts a location near the cited record and rejects one far from it', async () => {
    expect(await errorsWith({ [PLACE]: place(located(31.7054, 35.2024)) })).toEqual([]);
    const [error] = await errorsWith({ [PLACE]: place(located(32.7354, 35.1897)) });
    expect(error).toMatch(/^place\.test \(a\): the location is 11\d\.\d km from openbible-geocoding record "Bethlehem 1"/);
  });

  it('catches swapped latitude and longitude by the distance to the cited record', async () => {
    const [error] = await errorsWith({ [PLACE]: place(located(35.2024, 31.7054)) });
    expect(error).toMatch(/km from openbible-geocoding record "Bethlehem 1"/);
  });

  it('uses a Theographic record\'s OpenBible coordinates when it has no latitude and longitude of its own', async () => {
    const theographic = (lat: number, lon: number) => ({
      [PLACE]: place(`  - id: a
    claim: c
    basis: scholarly-consensus
    location: { lat: ${lat}, lon: ${lon} }
    evidence: [{ type: source, source: theographic, record: "bethlehem_218" }]
`),
      'sources/cache/theographic/places.json': JSON.stringify([
        { id: 'rec1', fields: { placeLookup: 'bethlehem_218', openBibleLat: '31.706999', openBibleLong: '35.203153' } },
      ]),
    });
    expect(await errorsWith(theographic(31.7054, 35.2024))).toEqual([]);
    const [error] = await errorsWith(theographic(32.7354, 35.1897));
    expect(error).toMatch(/km from theographic record "bethlehem_218"/);
  });

  it('flags a location outside the map area', async () => {
    const errors = await errorsWith({ [PLACE]: place(located(61.2, 35.2)) });
    expect(errors).toContain('place.test (a): location 61.2, 35.2 is outside the map area; check that latitude and longitude are not swapped');
  });
});

describe('the confidence rubric', () => {
  it('requires the evidence each basis implies', async () => {
    const errors = await errorsWith({
      [PLACE]: place(`  - id: a
    claim: c
    basis: scripture-explicit
    evidence: [{ type: source, source: justin-martyr-dialogue-trypho, quote: "a certain cave near the village" }]
  - id: b
    claim: c
    basis: divided
    evidence: [{ type: scripture, ref: "Luke 2:4" }]
  - id: c
    claim: c
    basis: scholarly-majority
    evidence: [{ type: scripture, ref: "Luke 2:4" }]
`),
    });
    expect(errors).toEqual([
      'place.test (a): basis "scripture-explicit" needs at least one scripture citation',
      'place.test (b): basis "divided" needs the other positions recorded in alternatives',
      'place.test (c): basis "scholarly-majority" needs at least one cited source',
      'place.test (c): basis "scholarly-majority" needs the minority position recorded in alternatives',
    ]);
  });

  it('maps each basis to its level', () => {
    const level = (basis: Parameters<typeof assess>[0]['basis']) =>
      assess({ basis, evidence: [{ type: 'scripture' }, { type: 'source' }], alternatives: [{}] }, true);
    expect(level('scripture-explicit')).toEqual({ confidence: 'high', problems: [] });
    expect(level('scholarly-consensus').confidence).toBe('high');
    expect(level('scholarly-majority').confidence).toBe('medium');
    expect(level('tradition').confidence).toBe('low');
    expect(level('single-source').confidence).toBe('low');
    expect(level('divided').confidence).toBe('disputed');
  });
});

describe('the timeline', () => {
  const person = (slug: string, from: number, to: number, extra = '') =>
    `id: person.${slug}\nname: ${slug}\nlifespan: { from: ${from}, to: ${to} }\n${extra}claims:\n  - { id: a, claim: c, basis: tradition, evidence: [{ type: source, source: justin-martyr-dialogue-trypho, quote: "a certain cave" }] }\n`;
  const event = (slug: string, from: number, to: number, extra = '') =>
    `id: event.${slug}\nname: ${slug}\npassages: ["Luke 2:1"]\n${extra}claims:\n  - { id: a, claim: c, basis: tradition, time: { from: ${from}, to: ${to} }, evidence: [{ type: source, source: justin-martyr-dialogue-trypho, quote: "a certain cave" }] }\n`;

  it('requires parents to be born before their children', async () => {
    const errors = await errorsWith({
      'data/people/child.yaml': person('child', -20, 30, 'relations: [{ type: father, person: person.parent }]\n'),
      'data/people/parent.yaml': person('parent', -10, 40),
    });
    expect(errors).toEqual(['person.child (relations): person.parent (father) is not born before person.child']);
  });

  it('checks mother and child relations the same way', async () => {
    const errors = await errorsWith({
      'data/people/child.yaml': person('child', -20, 30, 'relations: [{ type: mother, person: person.mother }]\n'),
      'data/people/mother.yaml': person('mother', -20, 40),
      'data/people/parent.yaml': person('parent', -10, 40, 'relations: [{ type: child, person: person.kid }]\n'),
      'data/people/kid.yaml': person('kid', -30, 20),
    });
    expect(errors).toEqual([
      'person.child (relations): person.mother (mother) is not born before person.child',
      'person.parent (relations): person.kid (child) is not born after person.parent',
    ]);
    expect(
      await errorsWith({
        'data/people/child.yaml': person('child', 1, 30, 'relations: [{ type: mother, person: person.mother }]\n'),
        'data/people/mother.yaml': person('mother', -20, 40, 'relations: [{ type: child, person: person.child }]\n'),
      }),
    ).toEqual([]);
  });

  it('requires participants to be alive during an event', async () => {
    const errors = await errorsWith({
      'data/people/late.yaml': person('late', 20, 60),
      'data/events/early.yaml': event('early', -6, -4, 'participants: [person.late]\n'),
    });
    expect(errors).toEqual(['event.early (participants): person.late is not alive during this event (-6 to -4)']);
  });

  it('rejects an event that ends before an event it follows begins, and backwards ranges', async () => {
    const errors = await errorsWith({
      'data/events/first.yaml': event('first', 10, 12),
      'data/events/second.yaml': event('second', 1, 5, 'follows: [event.first]\n'),
      'data/events/backwards.yaml': event('backwards', 5, 1),
    });
    expect(errors).toContain('event.second (follows): ends before event.first begins, but is listed as following it');
    expect(errors).toContain('event.backwards (a): time starts after it ends');
  });
});

describe('building blocks', () => {
  it('names books by their STEPBible abbreviation', () => {
    expect(verseKey({ book: 'Luk', chapter: 2, verse: 4 })).toBe('Luk.2.4');
    // @ts-expect-error: the typecheck rejects any other spelling
    verseKey({ book: 'Luke', chapter: 2, verse: 4 });
  });

  it('normalizes and matches Strong\'s numbers', () => {
    expect(normalizeStrongs('G0965')).toBe('G965');
    expect(normalizeStrongs('H1035G')).toBe('H1035G');
    expect(strongsMatch('G2501', 'G2501G')).toBe(true);
    expect(strongsMatch('G2501G', 'G2501H')).toBe(false);
    expect(strongsMatch('G965', 'G9650')).toBe(false);
  });

  it('parses passages and expands ranges across chapters', () => {
    const index = emptyIndex();
    addLines(index, ['Luk.1.79#01=N\tw\tw\tG1\t', 'Luk.1.80#01=N\tw\tw\tG2\t', 'Luk.2.1#01=N\tw\tw\tG3\t'], 3);
    const passage = parsePassage('Luke 1:79-2:1');
    expect(typeof passage).toBe('object');
    const verses = expandPassage(index, passage as Exclude<typeof passage, string>);
    expect(verses).toEqual([
      { book: 'Luk', chapter: 1, verse: 79 },
      { book: 'Luk', chapter: 1, verse: 80 },
      { book: 'Luk', chapter: 2, verse: 1 },
    ]);
    expect(parsePassage('Luke 2:7-4')).toBe('"Luke 2:7-4" ends before it starts');
  });

  it('strips markup and decodes named and numeric entities without decoding twice', () => {
    expect(stripMarkup('<p>a&nbsp;<i>b</i> &lt;c&gt; &#8217;d&#x2014;e&quot; &amp;quot; &#39;f&apos;</p>')).toBe(' a b <c> ’d—e" &quot; \'f\' ');
  });

  it('normalizes quotes across wrapping, curly quotes, dashes and spacing around punctuation', () => {
    expect(normalizeText('the “inn” — (\n kjv )')).toBe(normalizeText('the "inn" - (kjv)'));
  });

  it('measures distance in kilometers', () => {
    expect(distanceKm([31.7054, 35.2024], [31.7683, 35.2137])).toBeCloseTo(7.1, 0);
  });

  it('renders a report an agent can act on', () => {
    const report = renderReport([], {
      errors: [{ entity: 'place.x', where: 'a', message: 'something is wrong' }],
      claims: [{ entity: 'place.x', claim: 'a', text: 'A | B', confidence: 'low', alternatives: [{ text: 'C', confidence: 'medium' }] }],
    });
    expect(report).toContain('❌ 1 problem(s) found.');
    expect(report).toContain('- `place.x` (a): something is wrong');
    expect(report).toContain('| `place.x` | A \\| B | low | C (medium) |');
    const multiline = renderReport([], {
      errors: [],
      claims: [{ entity: 'place.x', claim: 'a', text: 'First line\nsecond line\n', confidence: 'low', alternatives: [{ text: 'C\r\nD', confidence: 'medium' }] }],
    });
    expect(multiline).toContain('| `place.x` | First line second line | low | C D (medium) |');
  });
});
