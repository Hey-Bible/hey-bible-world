import { parse } from 'yaml';
import { ENTITY_KINDS, KIND_FOLDERS, type EntityKind } from '../../types.js';
import { researchBranch, type JobSource } from './source.js';

export interface QueueEntry {
  id: string;
  name: string;
  notes?: string;
}

const ID = /^(person|place|event|period)\.([a-z0-9]+(?:-[a-z0-9]+)*)$/;

/** The data file an entity id lives in, e.g. `place.bethlehem-judah` -> `data/places/bethlehem-judah.yaml`. */
export function dataPath(id: string): string {
  const match = ID.exec(id);
  if (!match) throw new Error(`Not a valid entity id: ${id}`);
  return `data/${KIND_FOLDERS[match[1] as EntityKind]}/${match[2]}.yaml`;
}

/** Parses and checks the research queue: an ordered list of `{ id, name, notes? }` with unique ids. */
export function parseQueue(text: string): QueueEntry[] {
  const data: unknown = parse(text);
  if (!Array.isArray(data)) throw new Error('The research queue must be a YAML list.');
  const seen = new Set<string>();
  return data.map((item: unknown, i) => {
    const entry = item as Partial<QueueEntry> | null;
    if (!entry || typeof entry.id !== 'string' || !ID.test(entry.id)) {
      throw new Error(`Research queue item ${i + 1} needs an id like person.mary (one of ${ENTITY_KINDS.join(', ')}).`);
    }
    if (typeof entry.name !== 'string' || !entry.name.trim()) throw new Error(`Research queue item ${entry.id} needs a name.`);
    if (entry.notes !== undefined && typeof entry.notes !== 'string') throw new Error(`Research queue item ${entry.id}: notes must be text.`);
    if (seen.has(entry.id)) throw new Error(`Research queue lists ${entry.id} twice.`);
    seen.add(entry.id);
    return { id: entry.id, name: entry.name, ...(entry.notes ? { notes: entry.notes.trim() } : {}) };
  });
}

/**
 * The next entities in the research queue (on the default branch) that have no data file
 * there yet and no open pull request adding one. Stops at the open research pull request
 * limit so reviews do not pile up.
 */
export const researchSource: JobSource = {
  type: 'research',
  async discover({ config, github, repo }) {
    const text = await repo.readFile(config.researchQueuePath);
    if (text === null) return [];
    const queue = parseQueue(text);
    const pulls = await github.openPullRequests();

    const openResearch = pulls.filter((pr) => pr.headRefName.startsWith('agent/research-')).length;
    const room = config.maxOpenResearchPullRequests - openResearch;
    if (room <= 0) return [];

    const branches = new Set(pulls.map((pr) => pr.headRefName));
    const filesInPulls = new Set(pulls.flatMap((pr) => pr.files));
    const jobs = [];
    for (const entry of queue) {
      if (jobs.length >= room) break;
      const path = dataPath(entry.id);
      if (branches.has(researchBranch(entry.id)) || filesInPulls.has(path)) continue;
      if (await repo.fileExists(path)) continue;
      jobs.push({
        type: 'research' as const,
        key: `research:${entry.id}`,
        title: `Research ${entry.name} (${entry.id})`,
        branch: researchBranch(entry.id),
        vars: {
          entityId: entry.id,
          entityName: entry.name,
          entityPath: path,
          entityNotes: entry.notes ?? 'None.',
        },
      });
    }
    return jobs;
  },
};
