import { mkdir, writeFile } from 'node:fs/promises';
import { join } from 'node:path';
import type { Entity } from './types.js';

export interface WorldBuild {
  format: 1;
  entities: Record<string, Entity>;
}

/** Compiles validated entities into one JSON document, sorted by id so builds are reproducible. */
export function compile(entities: Iterable<Entity>): WorldBuild {
  const sorted = [...entities].sort((a, b) => (a.id < b.id ? -1 : a.id > b.id ? 1 : 0));
  return { format: 1, entities: Object.fromEntries(sorted.map((e) => [e.id, e])) };
}

export async function writeBuild(root: string, build: WorldBuild): Promise<string> {
  const dir = join(root, 'build');
  await mkdir(dir, { recursive: true });
  const path = join(dir, 'world.json');
  await writeFile(path, `${JSON.stringify(build, null, 2)}\n`);
  return path;
}
