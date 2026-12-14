import { readFile } from 'node:fs/promises';
import { join } from 'node:path';
import { loadData } from '../load.js';
import { checkFile } from '../schema.js';
import { sha256File } from '../sources/fetch.js';
import { cachePath, loadRegistry } from '../sources/registry.js';
import type { Entity } from '../types.js';
import type { TerrainInputs } from './build.js';
import { loadConfig, loadCorrections } from './config.js';
import { readGeoTiff } from './geotiff.js';

/**
 * Reads everything a terrain build needs from a repository root: the config, the corrections,
 * the source tiles (checked against their pinned hashes) and the place entities.
 * `dataRoot` is where data/places/ is read from; it defaults to `root`.
 */
export async function loadTerrainInputs(root: string, dataRoot = root): Promise<TerrainInputs> {
  const { config, text: configText } = await loadConfig(root);
  const { corrections, text: correctionsText } = await loadCorrections(root);

  const registry = await loadRegistry(root);
  const source = registry.sources.find((s) => s.id === config.source);
  if (!source || source.status !== 'imported') {
    throw new Error(`terrain/config.yaml: "${config.source}" is not an imported source in sources/registry.yaml.`);
  }
  const tiles = [];
  const sourceFiles = [];
  for (const name of config.tiles) {
    const file = source.files?.find((f) => f.name === name);
    if (!file) throw new Error(`terrain/config.yaml: ${config.source} has no file "${name}" in the registry.`);
    const path = join(root, cachePath(source, file));
    const hash = await sha256File(path).catch(() => null);
    if (hash === null) throw new Error(`${cachePath(source, file)} is missing. Run \`npm run sources:fetch ${source.id}\`.`);
    if (hash !== file.sha256) {
      throw new Error(`${cachePath(source, file)} does not match its pinned hash. Run \`npm run sources:fetch ${source.id}\`.`);
    }
    tiles.push(await readGeoTiff(name, await readFile(path)));
    sourceFiles.push({ name, sha256: file.sha256 });
  }

  const { files, problems } = await loadData(dataRoot);
  const places: Entity[] = [];
  for (const file of files.filter((f) => f.kind === 'place')) {
    const fileProblems = checkFile(file);
    problems.push(...fileProblems);
    if (fileProblems.length === 0) places.push(file.data as Entity);
  }
  if (problems.length > 0) {
    throw new Error(`Place data has problems (run \`npm run check\`):\n${problems.map((p) => `  ${p.path}: ${p.message}`).join('\n')}`);
  }

  return { config, configText, corrections, correctionsText, tiles, sourceFiles, attribution: source.attribution ?? '', places };
}
