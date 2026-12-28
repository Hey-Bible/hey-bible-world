import { mkdir, readFile, writeFile } from 'node:fs/promises';
import { join, relative } from 'node:path';
import { parse } from 'yaml';
import { applyCorrections } from '../terrain/corrections.js';
import { mosaic } from '../terrain/grid.js';
import { loadTerrainInputs } from '../terrain/load.js';
import { COUNTRY_STEPS_PER_M, encodeCountry, toMetres } from './country.js';
import { defaultLocation } from './area.js';
import { buildJourney } from './journey.js';
import type { JourneyConfig } from './journey.js';

const root = process.cwd();

async function main(): Promise<void> {
  const config = parse(await readFile(join(root, 'unreal', 'journey.yaml'), 'utf8')) as JourneyConfig;
  const inputs = await loadTerrainInputs(root);
  const grid = mosaic(inputs.tiles, inputs.config.bbox);
  applyCorrections(grid, inputs.corrections);
  const { country, water, river, roads, stops } = buildJourney(grid, inputs.config.bbox, inputs.places, config);

  const located = (id: string) => {
    const place = inputs.places.find((p) => p.id === id);
    if (!place) throw new Error(`No place "${id}" in data/places/.`);
    return defaultLocation(place);
  };
  const temple = toMetres(located(config.origin), located('place.jerusalem-temple'));

  const out = join(root, 'build', 'unreal', 'journey');
  await mkdir(out, { recursive: true });
  const round = (p: { x: number; y: number }) => [Math.round(p.x * 10) / 10, Math.round(p.y * 10) / 10];
  const { heights: _heights, ...frame } = country;
  await writeFile(join(out, 'heights.i16'), encodeCountry(country));
  await writeFile(join(out, 'water.u8'), water);
  await writeFile(join(out, 'journey.json'), JSON.stringify({
    note: 'Metres east and north of the origin. Roads between places, and houses, are staging; see docs/unreal.md.',
    origin: config.origin, ...frame, steps_per_m: COUNTRY_STEPS_PER_M, waters: config.water.map((w) => w.name),
    temple: round(temple), river: river.map(round), roads: roads.map((r) => ({ ...r, path: r.path.map(round) })), stops,
  }));
  console.log(`✓ Wrote ${relative(root, out)}: ${country.cols} x ${country.rows} heights, ${country.spacingM} m apart`);
  for (const road of roads) console.log(`  ${road.name}: ${road.km} km (${road.marks.map((m) => m.name).join(', ')})`);
}

main().catch((error: Error) => {
  console.error(`✗ ${error.message}`);
  process.exitCode = 1;
});
