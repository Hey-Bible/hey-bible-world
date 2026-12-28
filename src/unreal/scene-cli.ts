import { mkdir, writeFile } from 'node:fs/promises';
import { join } from 'node:path';
import { checkData } from '../check.js';
import type { SceneSpec } from '../scenes.js';
import { defaultLocation } from './area.js';
import { toMetres } from './country.js';

/**
 * Writes a checked scene spec as JSON for the model builder, with its viewpoint in metres east and
 * north of the origin of the journey: `bun run unreal:scene nativity/shepherds`.
 */
async function main(): Promise<number> {
  const root = process.cwd();
  const id = process.argv[2];
  if (!id) {
    console.error('Usage: bun run unreal:scene <story/scene>');
    return 2;
  }
  const { entities, scenes, problems } = await checkData(root);
  if (problems.length > 0) {
    for (const p of problems) console.error(`✗ ${p.path}: ${p.message}`);
    return 1;
  }
  const spec = scenes.map((s) => s.data as SceneSpec).find((s) => s.id === id);
  if (!spec) {
    console.error(`No scene called ${id}. There are: ${scenes.map((s) => (s.data as SceneSpec).id).join(', ')}`);
    return 1;
  }
  const place = entities.get(ORIGIN);
  if (!place) throw new Error(`No ${ORIGIN} in data/places/.`);
  const origin = defaultLocation(place.entity);

  const folder = join(root, 'build', 'unreal', id.split('/')[1]!);
  await mkdir(folder, { recursive: true });
  await writeFile(join(folder, 'scene.json'), JSON.stringify({ origin: ORIGIN, viewpoint_m: toMetres(origin, spec.staging.viewpoint), scene: spec }));
  console.log(`Wrote ${join(folder, 'scene.json')}`);
  return 0;
}

/** The place that x = 0, y = 0 of the journey stands for (unreal/journey.yaml). */
const ORIGIN = 'place.bethlehem-judah';

process.exitCode = await main();
