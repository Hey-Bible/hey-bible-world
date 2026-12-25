import { createHash } from 'node:crypto';
import { mkdir, readdir, readFile, rm, writeFile } from 'node:fs/promises';
import { dirname, join } from 'node:path';
import type { Entity } from '../types.js';
import type { TerrainConfig } from './config.js';
import { applyCorrections, type Correction, type CorrectionReport } from './corrections.js';
import { minMax, mosaic, pyramid, type SourceTile } from './grid.js';
import { buildHeightmap, round } from './heightmap.js';
import { placeOnTerrain, type PlacedPlace } from './places.js';
import { encodeRgba8 } from './png.js';
import { renderTile, tileRange } from './tiles.js';

export const TERRAIN_OUT_DIR = join('build', 'terrain');
const GENERATOR = 'bun run terrain:build';
/** Generator strings of earlier builds that may still be replaced (before the move to Bun). */
const EARLIER_GENERATORS = ['npm run terrain:build'];

export interface TerrainInputs {
  config: TerrainConfig;
  configText: string;
  corrections: Correction[];
  correctionsText: string;
  tiles: SourceTile[];
  /** The pinned hashes of the source files, recorded in the manifest. */
  sourceFiles: { name: string; sha256: string }[];
  /** The source's attribution line from the registry, copied into tiles.json. */
  attribution: string;
  places: Entity[];
}

export interface TerrainBuild {
  /** Every output file by path relative to build/terrain/, including manifest.json. */
  files: Map<string, Buffer>;
  manifest: TerrainManifest;
  places: PlacedPlace[];
}

export interface TerrainManifest {
  format: 1;
  generator: string;
  inputs: {
    config_sha256: string;
    corrections_sha256: string;
    source: string;
    source_files: { name: string; sha256: string }[];
  };
  grid: { width: number; height: number; pixel_size_deg: number; elevation_m: { min: number; max: number } };
  corrections: CorrectionReport[];
  web_tiles: { encoding: 'terrarium'; scheme: 'xyz'; tile_size: number; zooms: { z: number; count: number }[] };
  /** sha256 of the sorted "<sha256>  <path>" lines of every output. Equal digests mean identical outputs. */
  digest: string;
  outputs: Record<string, { sha256: string; bytes: number }>;
}

const sha256 = (data: string | Buffer) => createHash('sha256').update(data).digest('hex');
const json = (value: unknown) => Buffer.from(`${JSON.stringify(value, null, 2)}\n`);

export interface TerrainBuildOptions {
  /**
   * Absolute URL the tiles/ directory will be served from. TileJSON 3.0 requires absolute
   * endpoints, and MapLibre resolves a relative one against the page, not tiles.json. Without
   * it, tiles.json holds the relative template `{z}/{x}/{y}.png`.
   */
  tilesBaseUrl?: string;
}

/** The `tiles` endpoint for tiles.json: absolute under `base`, or relative without one. */
export function tilesEndpoint(base?: string): string {
  if (base === undefined) return '{z}/{x}/{y}.png';
  let url: URL;
  try {
    url = new URL(base);
  } catch {
    throw new Error(`--tiles-base-url ${JSON.stringify(base)} is not an absolute URL`);
  }
  if (url.protocol !== 'http:' && url.protocol !== 'https:') {
    throw new Error(`--tiles-base-url ${JSON.stringify(base)} must be an http or https URL`);
  }
  // url.search and url.hash are '' for a bare trailing '?' or '#', so check the raw string.
  if (base.includes('?') || base.includes('#')) {
    throw new Error(`--tiles-base-url ${JSON.stringify(base)} must not have a query or fragment`);
  }
  if (url.username !== '' || url.password !== '') {
    throw new Error(`--tiles-base-url ${JSON.stringify(base)} must not have credentials`);
  }
  // Built from the parsed URL, so the path comes out percent-encoded.
  return `${url.origin}${url.pathname.replace(/\/+$/, '')}/{z}/{x}/{y}.png`;
}

/**
 * Builds the terrain outputs in memory. The result depends only on the inputs: no clocks,
 * no randomness, and every map iterated in sorted order.
 */
export function buildTerrain(inputs: TerrainInputs, options: TerrainBuildOptions = {}): TerrainBuild {
  const { config } = inputs;
  const endpoint = tilesEndpoint(options.tilesBaseUrl);
  const files = new Map<string, Buffer>();

  const grid = mosaic(inputs.tiles, config.bbox);
  const corrections = applyCorrections(grid, inputs.corrections);
  const range = minMax(grid);

  const heightmap = buildHeightmap(grid, config.heightmap.step);
  files.set('heightmap.png', heightmap.png);
  files.set('heightmap.json', json(heightmap.sidecar));

  const { min_zoom, max_zoom, tile_size } = config.web_tiles;
  const levels = pyramid(grid, 12);
  const zooms: { z: number; count: number }[] = [];
  for (let z = min_zoom; z <= max_zoom; z++) {
    const r = tileRange(config.bbox, z);
    let count = 0;
    for (let x = r.minX; x <= r.maxX; x++) {
      for (let y = r.minY; y <= r.maxY; y++) {
        files.set(`tiles/${z}/${x}/${y}.png`, encodeRgba8(tile_size, tile_size, renderTile(levels, z, x, y, tile_size)));
        count++;
      }
    }
    zooms.push({ z, count });
  }
  files.set(
    'tiles/tiles.json',
    json({
      tilejson: '3.0.0',
      name: 'Hey Bible World terrain',
      encoding: 'terrarium',
      scheme: 'xyz',
      tiles: [endpoint],
      tileSize: tile_size,
      minzoom: min_zoom,
      maxzoom: max_zoom,
      bounds: [config.bbox.west, config.bbox.south, config.bbox.east, config.bbox.north],
      attribution: inputs.attribution,
    }),
  );

  const places = placeOnTerrain(
    { bbox: config.bbox, grid, heightmap: heightmap.grid, tileZoom: max_zoom, tileSize: tile_size },
    inputs.places,
  );
  files.set('places.json', json({ format: 1, places }));

  const outputs: TerrainManifest['outputs'] = {};
  for (const path of [...files.keys()].sort()) {
    const body = files.get(path)!;
    outputs[path] = { sha256: sha256(body), bytes: body.length };
  }
  const digest = sha256(
    Object.entries(outputs)
      .map(([path, o]) => `${o.sha256}  ${path}\n`)
      .join(''),
  );
  const manifest: TerrainManifest = {
    format: 1,
    generator: GENERATOR,
    inputs: {
      config_sha256: sha256(inputs.configText),
      corrections_sha256: sha256(inputs.correctionsText),
      source: config.source,
      source_files: [...inputs.sourceFiles].sort((a, b) => (a.name < b.name ? -1 : a.name > b.name ? 1 : 0)),
    },
    grid: {
      width: grid.width,
      height: grid.height,
      pixel_size_deg: round(grid.step, 12),
      elevation_m: { min: round(range.min, 2), max: round(range.max, 2) },
    },
    corrections,
    web_tiles: { encoding: 'terrarium', scheme: 'xyz', tile_size, zooms },
    digest,
    outputs,
  };
  files.set('manifest.json', json(manifest));
  return { files, manifest, places };
}

/**
 * Throws unless outDir is safe to replace: missing, empty, or an earlier terrain build (it holds
 * a manifest.json written by this tool). Guards against `--out .` deleting the repository.
 */
export async function assertReplaceable(outDir: string): Promise<void> {
  let entries: string[];
  try {
    entries = await readdir(outDir);
  } catch (error) {
    if ((error as NodeJS.ErrnoException).code === 'ENOENT') return;
    throw error;
  }
  if (entries.length === 0) return;
  let manifest: unknown;
  try {
    manifest = JSON.parse(await readFile(join(outDir, 'manifest.json'), 'utf8'));
  } catch {
    manifest = undefined;
  }
  const generator = (manifest as { generator?: unknown } | undefined)?.generator;
  if (generator !== GENERATOR && !EARLIER_GENERATORS.includes(generator as string)) {
    throw new Error(`${outDir} is not empty and is not an earlier terrain build (no manifest.json from ${GENERATOR}); refusing to replace it.`);
  }
}

/** Replaces outDir with the build's files, after checking that it is safe to replace. */
export async function writeTerrain(outDir: string, build: TerrainBuild): Promise<void> {
  await assertReplaceable(outDir);
  await rm(outDir, { recursive: true, force: true });
  for (const [path, body] of build.files) {
    const full = join(outDir, path);
    await mkdir(dirname(full), { recursive: true });
    await writeFile(full, body);
  }
}
