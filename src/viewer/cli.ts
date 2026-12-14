import { join, relative, resolve } from 'node:path';
import { TERRAIN_OUT_DIR } from '../terrain/build.js';
import { prepareViewerData, VIEWER_DATA_DIR } from './prepare.js';

const root = process.cwd();
const args = process.argv.slice(2);

function option(name: string): string | undefined {
  const i = args.indexOf(name);
  return i >= 0 ? args[i + 1] : undefined;
}

async function main(): Promise<number> {
  const dataRoot = resolve(option('--data') ?? root);
  const terrainDir = resolve(option('--terrain') ?? join(root, TERRAIN_OUT_DIR));
  const outDir = resolve(option('--out') ?? join(root, VIEWER_DATA_DIR));
  const zooms = (option('--zooms') ?? '10').split(',').map((z) => Number.parseInt(z, 10));
  if (zooms.some((z) => !Number.isInteger(z))) {
    console.error('Usage: tsx src/viewer/cli.ts [--data <root with data/>] [--terrain <dir>] [--out <dir>] [--zooms 10,11]');
    return 2;
  }
  const result = await prepareViewerData({ root, dataRoot, terrainDir, outDir, zooms });
  console.log(`✓ Wrote viewer data to ${relative(root, outDir)}: ${result.entities} entities, ${result.sources} sources, terrain zooms ${result.zooms.join(', ')}`);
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
