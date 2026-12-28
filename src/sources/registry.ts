import { readFile } from 'node:fs/promises';
import { join } from 'node:path';
import { parse } from 'yaml';
import { compileSchema, describeErrors } from '../schema.js';

export interface SourceFile {
  name: string;
  url: string;
  sha256: string;
  bytes: number;
}

export interface Source {
  id: string;
  title: string;
  publisher: string;
  url: string;
  status: 'imported' | 'rejected';
  license: string;
  license_verified: string;
  attribution?: string;
  used_for?: string;
  notes?: string;
  /** No check needs its files, so they are only fetched when the source is named. */
  optional?: true;
  rejected_reason?: string;
  files?: SourceFile[];
}

export interface Registry {
  sources: Source[];
}

export const REGISTRY_PATH = join('sources', 'registry.yaml');
export const CACHE_DIR = join('sources', 'cache');

/** Reads and validates sources/registry.yaml. Throws with every problem listed. */
export async function loadRegistry(root: string): Promise<Registry> {
  const data: unknown = parse(await readFile(join(root, REGISTRY_PATH), 'utf8'));
  const validate = compileSchema('source-registry.schema.json');
  const problems = validate(data) ? [] : describeErrors(validate.errors);
  const registry = data as Registry;
  if (problems.length === 0) {
    const ids = new Set<string>();
    for (const source of registry.sources) {
      if (ids.has(source.id)) problems.push(`duplicate source id "${source.id}"`);
      ids.add(source.id);
      const names = new Set<string>();
      for (const file of source.files ?? []) {
        if (names.has(file.name)) problems.push(`${source.id}: duplicate file name "${file.name}"`);
        names.add(file.name);
      }
    }
  }
  if (problems.length > 0) {
    throw new Error(`${REGISTRY_PATH} is invalid:\n${problems.map((p) => `  ${p}`).join('\n')}`);
  }
  return registry;
}

/** The path, relative to the repository root, where a source file is cached. */
export function cachePath(source: Pick<Source, 'id'>, file: Pick<SourceFile, 'name'>): string {
  return join(CACHE_DIR, source.id, file.name);
}

export function importedSources(registry: Registry): Source[] {
  return registry.sources.filter((s) => s.status === 'imported');
}
