import { join, relative, resolve } from 'node:path';
import { buildTerrain, TERRAIN_OUT_DIR, writeTerrain } from './build.js';
import { loadTerrainInputs } from './load.js';

const root = process.cwd();
const args = process.argv.slice(2);

function option(name: string): string | undefined {
  const i = args.indexOf(name);
  return i >= 0 ? args[i + 1] : undefined;
}

async function main(): Promise<number> {
  if (args[0] !== 'build') {
    console.error('Usage: bun src/terrain/cli.ts build [--data <root with data/places>] [--out <dir>] [--tiles-base-url <url>]');
    return 2;
  }
  const dataRoot = resolve(option('--data') ?? root);
  const outDir = resolve(option('--out') ?? join(root, TERRAIN_OUT_DIR));

  const inputs = await loadTerrainInputs(root, dataRoot);
  const build = buildTerrain(inputs, { tilesBaseUrl: option('--tiles-base-url') });
  await writeTerrain(outDir, build);

  const { manifest } = build;
  const bytes = Object.values(manifest.outputs).reduce((n, o) => n + o.bytes, 0);
  const tiles = manifest.web_tiles.zooms.reduce((n, z) => n + z.count, 0);
  console.log(`✓ Wrote ${Object.keys(manifest.outputs).length + 1} files (${(bytes / 1e6).toFixed(1)} MB) to ${relative(root, outDir) || '.'}`);
  console.log(`  grid ${manifest.grid.width} x ${manifest.grid.height}, elevation ${manifest.grid.elevation_m.min} to ${manifest.grid.elevation_m.max} m`);
  console.log(`  ${tiles} web tiles (${manifest.web_tiles.zooms.map((z) => `z${z.z}: ${z.count}`).join(', ')})`);
  for (const c of manifest.corrections) console.log(`  correction ${c.id} (${c.operation}): ${c.pixels} pixels`);
  for (const place of build.places) {
    for (const p of place.positions) {
      const where = p.inside ? `${p.elevation_m} m at heightmap (${p.heightmap!.x}, ${p.heightmap!.y})` : 'outside the bbox';
      console.log(`  ${place.id} [${p.claim}${p.alternative === undefined ? '' : ` alt ${p.alternative}`}]: ${where}`);
    }
  }
  console.log(`  digest ${manifest.digest}`);
  // TODO(#12): upload build/terrain/ to R2. manifest.json lists every file with its sha256 and
  // size, so the uploader can skip files that are already there and verify the ones it sends.
  return 0;
}

main().then(
  (code) => {
    process.exitCode = code;
  },
  (error: Error) => {
    console.error(`✗ ${error.message}`);
    process.exitCode = 1;
  },
);
