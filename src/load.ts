import { readdir, readFile } from 'node:fs/promises';
import { join, relative, sep } from 'node:path';
import { parse } from 'yaml';
import { ifExists } from './files.js';
import { ENTITY_KINDS, KIND_FOLDERS, type LoadedFile, type Problem } from './types.js';

export interface LoadResult {
  files: LoadedFile[];
  problems: Problem[];
}

/** Reads every entity file under `<root>/data`, one YAML file per entity. */
export async function loadData(root: string): Promise<LoadResult> {
  const files: LoadedFile[] = [];
  const problems: Problem[] = [];

  for (const kind of ENTITY_KINDS) {
    const dir = join(root, 'data', KIND_FOLDERS[kind]);
    // A missing folder just means no entities of that kind yet.
    const names = (await ifExists(readdir(dir))) ?? [];
    for (const name of names.sort()) {
      if (name.startsWith('.')) continue;
      const path = relative(root, join(dir, name)).split(sep).join('/');
      if (!name.endsWith('.yaml')) {
        problems.push({ path, message: 'Entity files must use the .yaml extension.' });
        continue;
      }
      const text = await readFile(join(dir, name), 'utf8');
      try {
        const data: unknown = parse(text);
        files.push({ path, kind, data });
      } catch (error) {
        problems.push({ path, message: `Not valid YAML: ${(error as Error).message}` });
      }
    }
  }

  return { files, problems };
}
