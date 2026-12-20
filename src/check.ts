import { basename } from 'node:path';
import { loadData } from './load.js';
import { checkScene, loadScenes, type LoadedScene } from './scenes.js';
import { checkFile } from './schema.js';
import type { Entity, LoadedFile, Problem } from './types.js';

export interface CheckResult {
  entities: Map<string, { file: LoadedFile; entity: Entity }>;
  /** Scene specs that passed their checks. */
  scenes: LoadedScene[];
  problems: Problem[];
}

/**
 * Structural checks: YAML parses, each file matches its schema, ids are unique,
 * the id's type matches its folder, the file name matches the id, claim ids are unique,
 * every reference to another entity resolves, and every scene spec refers to entities, claims and
 * positions that exist.
 */
export async function checkData(root: string): Promise<CheckResult> {
  const { files, problems } = await loadData(root);
  const entities = new Map<string, { file: LoadedFile; entity: Entity }>();

  for (const file of files) {
    const schemaProblems = checkFile(file);
    if (schemaProblems.length > 0) {
      problems.push(...schemaProblems);
      continue;
    }
    const entity = file.data as Entity;
    const [prefix, slug] = entity.id.split('.') as [string, string];
    if (prefix !== file.kind) {
      problems.push({ path: file.path, message: `id "${entity.id}" is a ${prefix}, but the file is in the ${file.kind} folder` });
    }
    if (basename(file.path, '.yaml') !== slug) {
      problems.push({ path: file.path, message: `file name must match the id: expected ${slug}.yaml` });
    }
    const existing = entities.get(entity.id);
    if (existing) {
      problems.push({ path: file.path, message: `duplicate id "${entity.id}" (also in ${existing.file.path})` });
      continue;
    }
    const claimIds = new Set<string>();
    for (const claim of entity.claims as { id: string }[]) {
      if (claimIds.has(claim.id)) {
        problems.push({ path: file.path, message: `duplicate claim id "${claim.id}"` });
      }
      claimIds.add(claim.id);
    }
    entities.set(entity.id, { file, entity });
  }

  for (const { file, entity } of entities.values()) {
    for (const ref of collectEntityRefs(entity)) {
      if (!entities.has(ref)) {
        problems.push({ path: file.path, message: `refers to "${ref}", which does not exist` });
      }
    }
  }

  const loaded = await loadScenes(root);
  problems.push(...loaded.problems);
  const graph = new Map([...entities].map(([id, e]) => [id, e.entity]));
  const scenes = loaded.scenes.filter((scene) => {
    const found = checkScene(scene, graph);
    problems.push(...found);
    return found.length === 0;
  });

  return { entities, scenes, problems };
}

const ID_PATTERN = /^(person|place|event|period)\.[a-z0-9]+(-[a-z0-9]+)*$/;
const REF_FIELDS = new Set(['person', 'participants', 'places', 'period', 'follows', 'within']);

/** Finds every reference to another entity in the fields that hold them. */
export function collectEntityRefs(entity: Entity): string[] {
  const refs: string[] = [];
  const visit = (value: unknown, key: string | undefined): void => {
    if (typeof value === 'string') {
      if (key && REF_FIELDS.has(key) && ID_PATTERN.test(value)) refs.push(value);
    } else if (Array.isArray(value)) {
      for (const item of value) visit(item, key);
    } else if (value && typeof value === 'object') {
      for (const [k, v] of Object.entries(value)) visit(v, k);
    }
  };
  for (const [k, v] of Object.entries(entity)) {
    if (k !== 'id') visit(v, k);
  }
  return refs;
}
