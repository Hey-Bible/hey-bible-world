import { mkdir, readFile, writeFile } from 'node:fs/promises';
import { join, relative } from 'node:path';
import { Resvg } from '@resvg/resvg-js';
import { parse } from 'yaml';
import { loadData } from '../load.js';
import { applyCorrections } from '../terrain/corrections.js';
import { mosaic } from '../terrain/grid.js';
import { loadTerrainInputs } from '../terrain/load.js';
import { encodeRgba8 } from '../terrain/png.js';
import type { Entity } from '../types.js';
import { defaultLocation } from '../unreal/area.js';
import { buildJourney } from '../unreal/journey.js';
import type { JourneyConfig } from '../unreal/journey.js';
import type { MapConfig } from './config.js';
import { projection } from './geometry.js';
import { drawLand } from './land.js';
import { buildMap } from './svg.js';

const root = process.cwd();
const read = async (...path: string[]) => parse(await readFile(join(root, ...path), 'utf8')) as unknown;

async function main(): Promise<void> {
  const name = process.argv[2] ?? 'nativity';
  const config = (await read('maps', `${name}.yaml`)) as MapConfig;
  const world = (await read('unreal', 'journey.yaml')) as JourneyConfig;
  const terrain = await loadTerrainInputs(root); // refuses data that does not pass its schema
  const { files } = await loadData(root);
  const events = files.filter((f) => f.kind === 'event').map((f) => f.data as Entity);

  const grid = mosaic(terrain.tiles, terrain.config.bbox);
  applyCorrections(grid, terrain.corrections);
  const journey = buildJourney(grid, terrain.config.bbox, terrain.places, world);
  const home = terrain.places.find((p) => p.id === world.origin)!; // buildJourney has checked it
  const origin = defaultLocation(home);
  const map = projection(origin, config.view, config.width_px);
  const land = encodeRgba8(map.width, map.height, drawLand(journey.country, journey.water, map, origin, config.view.west, config.view.north));

  const svg = buildMap({ config, journey, origin: world.origin, places: terrain.places, events, land });
  const png = new Resvg(svg, { font: { loadSystemFonts: true } }).render().asPng();
  const out = join(root, 'build', 'maps');
  await mkdir(out, { recursive: true });
  await writeFile(join(out, `${name}.svg`), svg);
  await writeFile(join(out, `${name}.png`), png);
  console.log(`✓ Wrote ${relative(root, join(out, name))}.svg and .png`);
}

main().catch((error: Error) => {
  console.error(`✗ ${error.message}`);
  process.exitCode = 1;
});
