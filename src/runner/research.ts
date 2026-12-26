import type { FlowJob, PgBoss } from 'pg-boss';
import { z } from 'zod';
import { KIND_FOLDERS, type EntityKind } from '../types.js';
import { jobId, MERGED, RESEARCH } from './queue.js';
import type { Job } from './types.js';

const ID = /^(person|place|event|period)\.([a-z0-9]+(?:-[a-z0-9]+)*)$/;
const entityId = z.string().regex(ID, 'must be an entity id like person.mary');

/** One entity to research. */
const entry = z.strictObject({
  id: entityId,
  name: z.string().trim().min(1),
  /** Hints for the research agent. They are not claims and need no sources. */
  notes: z.string().trim().min(1).optional(),
  /** Entities whose data must be on main first, because this one refers to them. */
  after: z.array(entityId).optional(),
});
export type ResearchEntry = z.infer<typeof entry>;

/** The data file an entity id lives in, e.g. `place.bethlehem-judah` -> `data/places/bethlehem-judah.yaml`. */
export function dataPath(id: string): string {
  const match = ID.exec(id);
  if (!match) throw new Error(`Not a valid entity id: ${id}`);
  return `data/${KIND_FOLDERS[match[1] as EntityKind]}/${match[2]}.yaml`;
}

/** Reads a seed file: a JSON list of entries with unique ids. */
export function parseSeed(text: string): ResearchEntry[] {
  const entries = z.array(entry).parse(JSON.parse(text));
  const seen = new Set<string>();
  for (const { id } of entries) {
    if (seen.has(id)) throw new Error(`The seed lists ${id} twice.`);
    seen.add(id);
  }
  return entries;
}

export const researchKey = (id: string) => `research:${id}`;
export const mergedKey = (id: string) => `merged:${id}`;

function researchJob({ id, name, notes }: ResearchEntry): Job {
  return {
    type: 'research',
    key: researchKey(id),
    title: `Research ${name} (${id})`,
    branch: `agent/research-${id.replace('.', '-')}`,
    vars: { entityId: id, entityName: name, entityPath: dataPath(id), entityNotes: notes ?? 'None.' },
  };
}

/**
 * The pg-boss jobs for a list of entries: a research job and a `merged` job for each.
 *
 * A research job waits for the `merged` job of everything in its `after`. It also waits for the
 * entry `maxOpen` places before it, so at most that many research pull requests are open at once
 * and a mistake the agent keeps making shows up before it is in every file.
 */
export function researchFlow(entries: ResearchEntry[], maxOpen: number): FlowJob[] {
  const earlier = new Set<string>();
  return entries.flatMap((e, i) => {
    // Only looking back also means entries can never wait for each other in a circle.
    const missing = (e.after ?? []).filter((id) => !earlier.has(id));
    if (missing.length) throw new Error(`${e.id} comes after ${missing.join(', ')}, which must be listed before it or already be on main.`);
    earlier.add(e.id);
    const job = researchJob(e);
    const ahead = entries[i - maxOpen];
    const dependsOn = new Set([...(e.after ?? []), ...(ahead ? [ahead.id] : [])].map(mergedKey));
    return [
      { ref: job.key, name: RESEARCH, data: job, options: { id: jobId(job.key), singletonKey: job.branch }, dependsOn: [...dependsOn] },
      { ref: mergedKey(e.id), name: MERGED, data: { entityId: e.id, title: `${e.name} (${e.id}) is on main` }, options: { id: jobId(mergedKey(e.id)) } },
    ];
  });
}

/** Adds a seed's entries to the queue, all or none, leaving out entities that are already on main. */
export async function seedResearch(boss: PgBoss, entries: ResearchEntry[], maxOpen: number, isOnMain: (path: string) => Promise<boolean>): Promise<ResearchEntry[]> {
  const done = new Set<string>();
  for (const id of new Set(entries.flatMap((e) => [e.id, ...(e.after ?? [])]))) {
    if (await isOnMain(dataPath(id))) done.add(id);
  }
  const wanted = entries.filter((e) => !done.has(e.id)).map((e) => ({ ...e, after: e.after?.filter((id) => !done.has(id)) }));
  const queued = [];
  for (const { id } of wanted) if (await boss.getJobById(RESEARCH, jobId(researchKey(id)))) queued.push(id);
  if (queued.length) throw new Error(`Already in the queue: ${queued.join(', ')}. Nothing was added.`);
  await addFlow(boss, researchFlow(wanted, maxOpen));
  return wanted;
}

async function addFlow(boss: PgBoss, jobs: FlowJob[]): Promise<void> {
  if (jobs.some((job) => job.dependsOn?.length)) {
    await boss.flow(jobs);
    return;
  }
  // flow() refuses a list in which nothing waits for anything. Repeating these is harmless: ids that exist are skipped.
  for (const { name, data, options } of jobs) await boss.send(name, data, options);
}

/** Records that an entity is on main, which lets the research waiting for it start. */
export async function markMerged(boss: PgBoss, id: string): Promise<void> {
  // Someone may have written the file by hand, so the research is done too even if it never ran.
  await boss.complete(RESEARCH, jobId(researchKey(id)), null, { includeQueued: true });
  await boss.complete(MERGED, jobId(mergedKey(id)), null, { includeQueued: true });
}

/** Checks every entity still waiting to be merged against main. Returns the ones that are there. */
export async function settleMerged(boss: PgBoss, isOnMain: (path: string) => Promise<boolean>): Promise<string[]> {
  const waiting = await boss.findJobs<{ entityId: string }>(MERGED, { where: { state: 'created' } });
  const merged = [];
  for (const { data } of waiting) {
    if (!(await isOnMain(dataPath(data.entityId)))) continue;
    await markMerged(boss, data.entityId);
    merged.push(data.entityId);
  }
  return merged;
}
