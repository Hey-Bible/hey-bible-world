import { mkdir, mkdtemp, readdir, readFile, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';
import { prepareViewerData, type ViewerSources } from '../src/viewer/prepare.js';
import { indexWorld, type WorldBuild } from '../viewer/src/data.js';
import { renderPanel } from '../viewer/src/panel.js';

const ROOT = fileURLToPath(new URL('..', import.meta.url));
const FIXTURE = fileURLToPath(new URL('./fixtures/viewer/', import.meta.url));

/** A fake terrain build: tiles.json plus one empty file per zoom. */
async function fakeTerrain(): Promise<string> {
  const dir = await mkdtemp(join(tmpdir(), 'hbw-terrain-'));
  for (const z of [8, 9, 10]) {
    await mkdir(join(dir, 'tiles', String(z), '1'), { recursive: true });
    await writeFile(join(dir, 'tiles', String(z), '1', '2.png'), `z${z}`);
  }
  await writeFile(join(dir, 'tiles', 'tiles.json'), JSON.stringify({ tilejson: '3.0.0', tiles: ['{z}/{x}/{y}.png'], minzoom: 8, maxzoom: 10, bounds: [34.7, 31.4, 35.8, 33] }));
  return dir;
}

async function prepare(zooms: number[]) {
  const outDir = await mkdtemp(join(tmpdir(), 'hbw-viewer-'));
  const result = await prepareViewerData({ root: ROOT, dataRoot: FIXTURE, terrainDir: await fakeTerrain(), outDir, zooms });
  return { outDir, result };
}

describe('viewer data', () => {
  it('writes world.json, sources.json and the chosen tile zooms', async () => {
    const { outDir, result } = await prepare([10, 9]);
    expect(result).toEqual({ entities: 11, sources: 9, zooms: [9, 10] });
    expect((await readdir(join(outDir, 'terrain'))).sort()).toEqual(['10', '9', 'tiles.json']);
    const tiles = JSON.parse(await readFile(join(outDir, 'terrain', 'tiles.json'), 'utf8'));
    expect([tiles.minzoom, tiles.maxzoom]).toEqual([9, 10]);
    const sources: ViewerSources = JSON.parse(await readFile(join(outDir, 'sources.json'), 'utf8'));
    expect(sources.sources.map((s) => s.id)).not.toContain('stepbible-ttesv'); // rejected
    expect(Object.keys(sources.sources[0]!).sort()).toEqual(['attribution', 'id', 'license', 'publisher', 'title', 'url']);
  });

  it('refuses zooms the terrain build does not have', async () => {
    await expect(prepare([12])).rejects.toThrow(/zoom 12 is outside/);
  });

  it('renders Bethlehem from the built data with the cave tradition at low confidence', async () => {
    const { outDir } = await prepare([10]);
    const build: WorldBuild = JSON.parse(await readFile(join(outDir, 'world.json'), 'utf8'));
    const world = indexWorld(build, JSON.parse(await readFile(join(outDir, 'sources.json'), 'utf8')));
    const html = renderPanel(world, world.entities.get('place.bethlehem-judah')!);
    const alt = html.slice(html.indexOf('<div class="position alternative"'));
    expect(alt).toContain('Jesus was born in a cave near the village');
    expect(alt).toContain('Low confidence');
    expect(alt).toContain('Justin Martyr, Dialogue with Trypho (in Ante-Nicene Fathers, vol. 1)');
    expect(world.events.map((e) => e.id)).toContain('event.journey-to-bethlehem');
  });
});
