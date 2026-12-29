import { mkdir, readFile, writeFile } from 'node:fs/promises';
import { join, relative } from 'node:path';
import { ifExists } from '../files.js';
import { loadData } from '../load.js';
import { loadRegistry } from '../sources/registry.js';
import type { Entity } from '../types.js';
import { placeCard } from './explore.js';
import type { Stop } from './journey.js';

const root = process.cwd();
const TEMPLE = 'place.jerusalem-temple';

async function readJourney(path: string): Promise<{ stops: (Stop & { x: number; y: number })[]; temple: [number, number] }> {
  const text = await ifExists(readFile(path, 'utf8'));
  if (text === undefined) throw new Error(`There is no ${relative(root, path)}. Run \`bun run unreal:journey\` first.`);
  return JSON.parse(text);
}

async function main(): Promise<void> {
  const { files, problems } = await loadData(root);
  if (problems.length > 0) throw new Error(`The data has problems. Run \`bun run check\`. The first: ${problems[0]!.path}: ${problems[0]!.message}`);
  const entities = new Map(files.map((f) => [(f.data as Entity).id, f.data as Entity]));
  const events = files.filter((f) => f.kind === 'event').map((f) => f.data as Entity);
  const titles = new Map((await loadRegistry(root)).sources.map((s) => [s.id, s.title]));

  const journey = await readJourney(join(root, 'build', 'unreal', 'journey', 'journey.json'));
  const spots = [...journey.stops.map((s) => ({ id: s.place, x: s.x, y: s.y })), { id: TEMPLE, x: journey.temple[0], y: journey.temple[1] }];
  const places = spots.map(({ id, x, y }) => {
    const place = entities.get(id);
    if (!place) throw new Error(`No place "${id}" in data/places/.`);
    return placeCard(place, { x, y }, events, titles);
  });

  const out = join(root, 'unreal', 'Content', 'Explore');
  await mkdir(out, { recursive: true });
  await writeFile(join(out, 'places.json'), JSON.stringify({ format: 1, places }));
  console.log(`✓ Wrote ${relative(root, out)}/places.json: ${places.length} places, ${places.reduce((n, p) => n + p.claims.length, 0)} claims`);
}

main().catch((error: Error) => {
  console.error(`✗ ${error.message}`);
  process.exitCode = 1;
});
