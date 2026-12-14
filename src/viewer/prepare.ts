import { cp, mkdir, readFile, rm, writeFile } from 'node:fs/promises';
import { join } from 'node:path';
import { compile, type WorldBuild } from '../build.js';
import { checkData } from '../check.js';
import { loadRegistry } from '../sources/registry.js';

/** Where `npm run viewer:data` writes, relative to the repository root. Vite serves it as /data/. */
export const VIEWER_DATA_DIR = join('viewer', 'public', 'data');

/** The registry fields the viewer shows next to a citation. */
export interface ViewerSource {
  id: string;
  title: string;
  publisher: string;
  url: string;
  license: string;
  attribution?: string;
}

export interface ViewerSources {
  sources: ViewerSource[];
}

export interface PrepareOptions {
  /** The repository root: sources/registry.yaml is read from here. */
  root: string;
  /** The root whose data/ folder is compiled into world.json. */
  dataRoot: string;
  /** The terrain build, with tiles/tiles.json. */
  terrainDir: string;
  outDir: string;
  /** Tile zooms to copy. The viewer uses the highest one. */
  zooms: number[];
}

export interface PrepareResult {
  entities: number;
  sources: number;
  zooms: number[];
}

/** The imported sources, with the fields the viewer needs for attribution. Rejected sources are left out. */
export function viewerSources(registry: Awaited<ReturnType<typeof loadRegistry>>): ViewerSources {
  return {
    sources: registry.sources
      .filter((s) => s.status === 'imported')
      .map(({ id, title, publisher, url, license, attribution }) => ({ id, title, publisher, url, license, ...(attribution ? { attribution } : {}) })),
  };
}

/**
 * Writes everything the static viewer loads at runtime: world.json (the data build), sources.json
 * (attribution from the registry) and the Terrarium tiles at the chosen zooms.
 */
export async function prepareViewerData(options: PrepareOptions): Promise<PrepareResult> {
  const { entities, problems } = await checkData(options.dataRoot);
  if (problems.length > 0) {
    throw new Error(`the data has ${problems.length} problem(s); run npm run check:\n${problems.map((p) => `  ${p.path}: ${p.message}`).join('\n')}`);
  }
  const world: WorldBuild = compile([...entities.values()].map((e) => e.entity));
  const sources = viewerSources(await loadRegistry(options.root));

  const tilesDir = join(options.terrainDir, 'tiles');
  let tileJson: { minzoom: number; maxzoom: number; [key: string]: unknown };
  try {
    tileJson = JSON.parse(await readFile(join(tilesDir, 'tiles.json'), 'utf8'));
  } catch {
    throw new Error(`no terrain tiles in ${tilesDir}; run npm run terrain:build first`);
  }
  const zooms = [...new Set(options.zooms)].sort((a, b) => a - b);
  for (const z of zooms) {
    if (z < tileJson.minzoom || z > tileJson.maxzoom) throw new Error(`zoom ${z} is outside the terrain build (${tileJson.minzoom}–${tileJson.maxzoom})`);
  }

  await rm(options.outDir, { recursive: true, force: true });
  await mkdir(join(options.outDir, 'terrain'), { recursive: true });
  await writeFile(join(options.outDir, 'world.json'), `${JSON.stringify(world)}\n`);
  await writeFile(join(options.outDir, 'sources.json'), `${JSON.stringify(sources)}\n`);
  for (const z of zooms) await cp(join(tilesDir, String(z)), join(options.outDir, 'terrain', String(z)), { recursive: true });
  const copied = { ...tileJson, minzoom: zooms[0], maxzoom: zooms[zooms.length - 1] };
  await writeFile(join(options.outDir, 'terrain', 'tiles.json'), `${JSON.stringify(copied, null, 2)}\n`);

  return { entities: Object.keys(world.entities).length, sources: sources.sources.length, zooms };
}
