import { mkdir, writeFile } from 'node:fs/promises';
import { join, relative } from 'node:path';
import { applyCorrections } from '../terrain/corrections.js';
import { mosaic } from '../terrain/grid.js';
import { loadTerrainInputs } from '../terrain/load.js';
import { cutArea, defaultLocation } from './area.js';

const USAGE = 'Usage: bun run unreal:area <place id> [--samples 2017] [--spacing 5] [--name <folder>]';
const root = process.cwd();
const args = process.argv.slice(2);

function numberOption(name: string, fallback: number, whole = false): number {
  const i = args.indexOf(name);
  if (i < 0) return fallback;
  const value = Number(args[i + 1]);
  if (!(value > 0) || (whole && !Number.isInteger(value))) throw new Error(`${name} needs a ${whole ? 'whole ' : ''}number above 0. ${USAGE}`);
  return value;
}

function nameOption(fallback: string): string {
  const i = args.indexOf('--name');
  if (i < 0) return fallback;
  const value = args[i + 1];
  if (!value || !/^[a-z0-9-]+$/.test(value)) throw new Error(`--name needs lower-case letters, digits and dashes. ${USAGE}`);
  return value;
}

async function main(): Promise<void> {
  const [id] = args;
  if (!id || id.startsWith('--')) throw new Error(USAGE);
  const samples = numberOption('--samples', 2017, true);
  const spacingM = numberOption('--spacing', 5);
  const name = nameOption(id.replace(/^place\./, ''));

  const inputs = await loadTerrainInputs(root);
  const place = inputs.places.find((p) => p.id === id);
  if (!place) throw new Error(`No place "${id}" in data/places/.`);
  const position = defaultLocation(place);

  const grid = mosaic(inputs.tiles, inputs.config.bbox);
  applyCorrections(grid, inputs.corrections);
  const area = cutArea(grid, inputs.config.bbox, { lon: position.lon, lat: position.lat, samples, spacingM });

  const out = join(root, 'build', 'unreal', name);
  await mkdir(out, { recursive: true });
  await writeFile(join(out, area.sidecar.file), area.raw);
  await writeFile(join(out, 'area.json'), `${JSON.stringify({ place: id, claim: position.claim, ...area.sidecar }, null, 2)}\n`);
  const { min, max } = area.sidecar.elevation_m;
  console.log(`✓ Wrote ${relative(root, out)}: ${((samples - 1) * spacingM) / 1000} km square, ${min} to ${max} m, centre ${area.sidecar.centre.elevation_m} m`);
}

main().catch((error: Error) => {
  console.error(`✗ ${error.message}`);
  process.exitCode = 1;
});
