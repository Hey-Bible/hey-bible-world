import { mkdir, readFile, writeFile } from 'node:fs/promises';
import { join, relative } from 'node:path';
import { ifExists } from '../files.js';
import { loadData } from '../load.js';
import { loadScenes, type SceneSpec } from '../scenes.js';
import { loadRegistry } from '../sources/registry.js';
import type { Entity } from '../types.js';
import { momentCard, placeCard } from './explore.js';
import type { Stop } from './journey.js';

const root = process.cwd();
const TEMPLE = 'place.jerusalem-temple';
/** The scenes that play in the app, in the order of the story. */
const MOMENTS = ['nativity/incense', 'nativity/annunciation', 'nativity/visitation', 'nativity/naming', 'nativity/birth', 'nativity/shepherds', 'nativity/presentation', 'nativity/magi', 'childhood/teachers'];
/** The app has no page for the fields, so that scene is found at the village beside them. */
const SHOWN_AT: Record<string, string> = { 'place.shepherds-fields': 'place.bethlehem-judah' };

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

  const plans = await loadScenes(root);
  if (plans.problems.length > 0) throw new Error(`The scenes have problems. Run \`bun run check\`. The first: ${plans.problems[0]!.path}: ${plans.problems[0]!.message}`);
  const scenes = plans.scenes.map((s) => s.data as SceneSpec);
  const moments = MOMENTS.map((id) => {
    const scene = scenes.find((s) => s.id === id);
    const event = scene && entities.get(scene.event);
    if (!event) throw new Error(`No scene "${id}" in scenes/, or its event is not in data/events/.`);
    const place = SHOWN_AT[scene.place] ?? scene.place;
    if (!spots.some((s) => s.id === place)) throw new Error(`The scene "${id}" is at ${place}, which is not a place in the app.`);
    return momentCard(scene, event, place, titles);
  });

  const out = join(root, 'unreal', 'Content', 'Explore');
  await mkdir(out, { recursive: true });
  await writeFile(join(out, 'places.json'), JSON.stringify({ format: 1, places }));
  console.log(`✓ Wrote ${relative(root, out)}/places.json: ${places.length} places, ${places.reduce((n, p) => n + p.claims.length, 0)} claims`);
  await writeFile(join(out, 'moments.json'), JSON.stringify({ format: 1, moments }));
  console.log(`✓ Wrote ${relative(root, out)}/moments.json: ${moments.map((m) => m.name).join(', ')}`);
}

main().catch((error: Error) => {
  console.error(`✗ ${error.message}`);
  process.exitCode = 1;
});
