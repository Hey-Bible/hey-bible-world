import { describe, expect, it } from 'bun:test';
import { rm, writeFile } from 'node:fs/promises';
import { join } from 'node:path';
import { checkData } from '../src/check.js';
import { ifExists } from '../src/files.js';
import { SAMPLE_ROOT, sampleWith } from './helpers.js';

const messages = async (root: string) => (await checkData(root)).problems.map((p) => `${p.path}: ${p.message}`);

const BETHLEHEM = 'data/places/bethlehem-judah.yaml';

describe('checkData', () => {
  it('accepts the sample data', async () => {
    const { entities, problems } = await checkData(SAMPLE_ROOT);
    expect(problems).toEqual([]);
    expect([...entities.keys()].sort()).toEqual(['event.birth-of-jesus', 'person.jesus', 'place.bethlehem-judah']);
  });

  it('treats a missing folder as empty, but stops if a folder cannot be read', async () => {
    const root = await sampleWith();
    await rm(join(root, 'data/periods'), { recursive: true, force: true });
    expect((await checkData(root)).problems).toEqual([]);
    await writeFile(join(root, 'data/periods'), 'a file where the folder should be');
    await expect(checkData(root)).rejects.toThrow('ENOTDIR');
  });

  it('ifExists hides only "not found"', async () => {
    expect(await ifExists(Promise.resolve('text'))).toBe('text');
    expect(await ifExists(Promise.reject(Object.assign(new Error('gone'), { code: 'ENOENT' })))).toBeUndefined();
    await expect(ifExists(Promise.reject(Object.assign(new Error('denied'), { code: 'EACCES' })))).rejects.toThrow('denied');
  });

  it('rejects a claim with no evidence', async () => {
    const root = await sampleWith({
      'data/people/mary.yaml': 'id: person.mary\nname: Mary\nclaims:\n  - { id: x, claim: Mother of Jesus, basis: scripture-explicit, evidence: [] }\n',
    });
    expect(await messages(root)).toEqual(['data/people/mary.yaml: /claims/0/evidence: must NOT have fewer than 1 items']);
  });

  it('rejects a confidence level set by hand, because the validator assigns it', async () => {
    const root = await sampleWith({
      'data/people/mary.yaml':
        'id: person.mary\nname: Mary\nclaims:\n  - id: x\n    claim: Mother of Jesus\n    basis: scripture-explicit\n    confidence: high\n    evidence: [{ type: scripture, ref: "Luke 1:31" }]\n',
    });
    expect(await messages(root)).toEqual(['data/people/mary.yaml: /claims/0: unknown field "confidence"']);
  });

  it('rejects an unknown basis with the allowed values listed', async () => {
    const root = await sampleWith({
      'data/people/mary.yaml':
        'id: person.mary\nname: Mary\nclaims:\n  - { id: x, claim: Mother of Jesus, basis: obvious, evidence: [{ type: scripture, ref: "Luke 1:31" }] }\n',
    });
    const [message] = await messages(root);
    expect(message).toContain('/claims/0/basis: must be one of "scripture-explicit"');
  });

  it('rejects a source citation with neither a quote nor a record', async () => {
    const root = await sampleWith({
      'data/people/mary.yaml':
        'id: person.mary\nname: Mary\nclaims:\n  - { id: x, claim: Mother of Jesus, basis: tradition, evidence: [{ type: source, source: some-book }] }\n',
    });
    expect((await messages(root)).join('\n')).toContain('must have required property \'quote\'');
  });

  it('rejects malformed Strong\'s numbers and verse references', async () => {
    const root = await sampleWith({
      'data/people/mary.yaml':
        'id: person.mary\nname: Mary\nnames_original: [{ lang: greek, text: Μαριάμ, strongs: "3137" }]\nclaims:\n  - { id: x, claim: Mother of Jesus, basis: scripture-explicit, evidence: [{ type: scripture, ref: "Luke one" }] }\n',
    });
    const all = (await messages(root)).join('\n');
    expect(all).toContain('/names_original/0/strongs: must match pattern');
    expect(all).toContain('/claims/0/evidence/0/ref: must match pattern');
  });

  it('accepts multi-word and numbered book names', async () => {
    const root = await sampleWith({
      'data/people/solomon.yaml':
        'id: person.solomon\nname: Solomon\nclaims:\n  - id: x\n    claim: Son of David\n    basis: scripture-explicit\n    evidence:\n      - { type: scripture, ref: "1 Kings 1:30" }\n      - { type: scripture, ref: "Song of Solomon 1:1" }\n      - { type: scripture, ref: "2 Samuel 12:24-13:1" }\n',
    });
    expect(await messages(root)).toEqual([]);
  });

  it('rejects year 0, which historical numbering does not have', async () => {
    const root = await sampleWith({
      'data/events/birth-of-jesus.yaml':
        'id: event.birth-of-jesus\nname: The birth of Jesus\npassages: ["Luke 2:1-7"]\nclaims:\n  - { id: y, claim: c, basis: divided, time: { from: -4, to: 0 }, evidence: [{ type: scripture, ref: "Luke 2:1" }] }\n',
    });
    expect((await messages(root)).join('\n')).toContain('/claims/0/time/to: must NOT be valid');
  });

  it('rejects an id whose type does not match its folder, and a file name that does not match the id', async () => {
    const root = await sampleWith({
      'data/people/nazareth.yaml':
        'id: place.nazareth\nname: Nazareth\nkind: settlement\nclaims:\n  - { id: x, claim: c, basis: scripture-explicit, evidence: [{ type: scripture, ref: "Luke 2:4" }] }\n',
    });
    // The person schema rejects a place id before the folder check runs.
    expect((await messages(root)).join('\n')).toContain('data/people/nazareth.yaml: /id: must match pattern');

    const root2 = await sampleWith({
      'data/people/joseph-of-nazareth.yaml':
        'id: person.joseph\nname: Joseph\nclaims:\n  - { id: x, claim: c, basis: scripture-explicit, evidence: [{ type: scripture, ref: "Luke 2:4" }] }\n',
    });
    expect(await messages(root2)).toEqual(['data/people/joseph-of-nazareth.yaml: file name must match the id: expected joseph.yaml']);
  });

  it('rejects duplicate claim ids', async () => {
    const root = await sampleWith({
      'data/people/mary.yaml':
        'id: person.mary\nname: Mary\nclaims:\n  - { id: x, claim: a, basis: scripture-explicit, evidence: [{ type: scripture, ref: "Luke 1:31" }] }\n  - { id: x, claim: b, basis: scripture-explicit, evidence: [{ type: scripture, ref: "Luke 1:31" }] }\n',
    });
    expect(await messages(root)).toEqual(['data/people/mary.yaml: duplicate claim id "x"']);
  });

  it('reports references to entities that do not exist', async () => {
    const root = await sampleWith({ 'data/people/jesus.yaml': null });
    expect(await messages(root)).toEqual(['data/events/birth-of-jesus.yaml: refers to "person.jesus", which does not exist']);
  });

  it('reports invalid YAML and wrong extensions without stopping', async () => {
    const root = await sampleWith({
      'data/people/broken.yaml': 'id: [unclosed\n',
      'data/people/notes.yml': 'id: person.notes\n',
    });
    const all = await messages(root);
    expect(all.some((m) => m.startsWith('data/people/broken.yaml: Not valid YAML'))).toBe(true);
    expect(all).toContain('data/people/notes.yml: Entity files must use the .yaml extension.');
  });

  it('rejects unknown top-level fields on an entity', async () => {
    const root = await sampleWith({
      'data/people/mary.yaml':
        'id: person.mary\nname: Mary\nfavorite_color: blue\nclaims:\n  - { id: x, claim: a, basis: scripture-explicit, evidence: [{ type: scripture, ref: "Luke 1:31" }] }\n',
    });
    expect(await messages(root)).toEqual(['data/people/mary.yaml: (top level): unknown field "favorite_color"']);
  });
});
