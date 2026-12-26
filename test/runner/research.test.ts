import { readFile } from 'node:fs/promises';
import { join } from 'node:path';
import type { PgBoss } from 'pg-boss';
import { describe, expect, it } from 'bun:test';
import { RESEARCH } from '../../src/runner/queue.js';
import { dataPath, parseSeed, researchFlow, seedResearch, settleMerged, type ResearchEntry } from '../../src/runner/research.js';
import type { Job } from '../../src/runner/types.js';
import { testQueue } from './fakes.js';

const NATIVITY = join(import.meta.dirname, '../../runner/seeds/nativity.json');
const entry = (id: string, after?: string[]): ResearchEntry => ({ id, name: id, ...(after ? { after } : {}) });
const nothingOnMain = async () => false;

/** Takes and completes every research job that can start now, as runs that opened a pull request would. */
async function runReady(boss: PgBoss): Promise<string[]> {
  const jobs = await boss.fetch<Job>(RESEARCH, { batchSize: 50, orderByCreatedOn: true });
  if (jobs.length) await boss.complete(RESEARCH, jobs.map((j) => j.id));
  return jobs.map((j) => j.data.vars.entityId!).sort();
}

describe('research queue', () => {
  it('starts an event only when everything it refers to is on main', async () => {
    await using queue = await testQueue();
    const { boss } = queue;
    await seedResearch(boss, [entry('person.mary'), entry('place.nazareth'), entry('event.visitation', ['person.mary', 'place.nazareth'])], 3, nothingOnMain);
    expect(await runReady(boss)).toEqual(['person.mary', 'place.nazareth']);

    // Both pull requests are open. Merging one is not enough.
    expect(await settleMerged(boss, async (path) => path === dataPath('person.mary'))).toEqual(['person.mary']);
    await Bun.sleep(1500);
    expect(await runReady(boss)).toEqual([]);
    expect(await settleMerged(boss, async () => true)).toEqual(['place.nazareth', 'event.visitation']);
  });

  it('keeps at most the given number of research pull requests open', async () => {
    await using queue = await testQueue();
    const { boss, until } = queue;
    await seedResearch(boss, ['a', 'b', 'c', 'd'].map((n) => entry(`person.${n}`)), 2, nothingOnMain);
    expect(await runReady(boss)).toEqual(['person.a', 'person.b']);
    expect(await runReady(boss)).toEqual([]);
    await settleMerged(boss, async (path) => path === dataPath('person.a'));
    expect(await until('the next entry', async () => (await runReady(boss))[0])).toBe('person.c');
  });

  it('leaves out what is already on main, and adds nothing if any of it is already queued', async () => {
    await using queue = await testQueue();
    const { boss } = queue;
    const seed = [entry('person.mary'), entry('person.joseph', ['person.mary'])];
    const added = await seedResearch(boss, seed, 3, async (path) => path === dataPath('person.mary'));
    expect(added.map((e) => e.id)).toEqual(['person.joseph']);
    expect(await runReady(boss)).toEqual(['person.joseph']);
    await expect(seedResearch(boss, [entry('person.anna'), entry('person.joseph')], 3, nothingOnMain)).rejects.toThrow('Already in the queue: person.joseph');
    expect(await runReady(boss)).toEqual([]);
  });

  it('does not research an entity someone added by hand while it waited', async () => {
    await using queue = await testQueue();
    await seedResearch(queue.boss, [entry('person.mary')], 3, nothingOnMain);
    await settleMerged(queue.boss, async () => true);
    expect(await runReady(queue.boss)).toEqual([]);
  });
});

describe('seed files', () => {
  it('maps ids to data paths and rejects a malformed seed', () => {
    expect(dataPath('person.herod-the-great')).toBe('data/people/herod-the-great.yaml');
    expect(dataPath('period.reign-of-herod')).toBe('data/periods/reign-of-herod.yaml');
    expect(() => parseSeed('[{ "id": "Mary", "name": "Mary" }]')).toThrow('must be an entity id');
    expect(() => parseSeed('[{ "id": "person.mary" }]')).toThrow('name');
    expect(() => parseSeed('[{ "id": "person.mary", "name": "Mary", "note": "typo" }]')).toThrow('note');
    expect(() => parseSeed('[{ "id": "person.mary", "name": "Mary" }, { "id": "person.mary", "name": "Mary" }]')).toThrow('twice');
    expect(() => researchFlow([entry('event.visitation', ['person.mary']), entry('person.mary')], 3)).toThrow('must be listed before it');
  });

  it('accepts the Nativity seed and puts every event after its people and places', async () => {
    const entries = parseSeed(await readFile(NATIVITY, 'utf8'));
    expect(researchFlow(entries, 3)).toHaveLength(entries.length * 2);
    const events = entries.filter((e) => e.id.startsWith('event.'));
    expect(events).toHaveLength(13);
    for (const event of events) {
      expect(event.after!.some((id) => id.startsWith('person.'))).toBe(true);
    }
    await using queue = await testQueue();
    await seedResearch(queue.boss, entries, 3, nothingOnMain);
    expect(await settleMerged(queue.boss, async () => true)).toHaveLength(entries.length);
  });
});
