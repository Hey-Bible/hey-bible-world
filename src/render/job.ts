import { createHash } from 'node:crypto';
import { readFile } from 'node:fs/promises';
import { join } from 'node:path';
import { resolvePosition, type SceneSpec } from '../scenes.js';
import type { HeightmapSidecar } from '../terrain/heightmap.js';
import { round } from '../terrain/heightmap.js';
import { decodeGray16 } from '../terrain/png.js';
import type { Entity } from '../types.js';

/** How much land around the viewpoint goes to Blender, in metres each way. */
export const PATCH_RADIUS_M = 12_000;
const M_PER_DEG = (Math.PI / 180) * 6371008.8;

export const sha256 = (data: string | Buffer) => createHash('sha256').update(data).digest('hex');

/** Elevations around the viewpoint, north-up, so that Blender needs no map projection or PNG decoder. */
export interface TerrainPatch {
  width: number;
  height: number;
  /** Size of one cell in metres, east-west and north-south, at the viewpoint's latitude. */
  cell_m: { x: number; y: number };
  /** The viewpoint's position in the patch, in cells from the centre of the north-west cell. */
  origin: { x: number; y: number };
  elevation_m: number[];
}

export interface Heightmap {
  sidecar: HeightmapSidecar;
  values: Uint16Array;
}

/** Everything Blender needs, resolved. The Python side reads this and nothing else. */
export interface RenderJob {
  format: 1;
  scene: SceneSpec;
  spec_sha256: string;
  terrain: { digest: string; patch: TerrainPatch };
  /** Offsets in metres from the viewpoint to places the props stand on, by prop id. */
  places: Record<string, { east_m: number; north_m: number }>;
}

export function cropPatch({ sidecar, values }: Heightmap, lat: number, lon: number, radiusM = PATCH_RADIUS_M): TerrainPatch {
  const step = sidecar.pixel_size_deg;
  const x = (lon - sidecar.first_pixel_center.lon) / step;
  const y = (sidecar.first_pixel_center.lat - lat) / step;
  if (x < 0 || y < 0 || x > sidecar.width - 1 || y > sidecar.height - 1) {
    throw new Error(`The viewpoint (${lat}, ${lon}) is outside the terrain. See the bbox in terrain/config.yaml.`);
  }
  const cell = { x: step * M_PER_DEG * Math.cos((lat * Math.PI) / 180), y: step * M_PER_DEG };
  const x0 = Math.max(0, Math.floor(x - radiusM / cell.x));
  const x1 = Math.min(sidecar.width - 1, Math.ceil(x + radiusM / cell.x));
  const y0 = Math.max(0, Math.floor(y - radiusM / cell.y));
  const y1 = Math.min(sidecar.height - 1, Math.ceil(y + radiusM / cell.y));
  const { min, max } = sidecar.elevation_m;
  const elevation: number[] = [];
  for (let j = y0; j <= y1; j++) {
    for (let i = x0; i <= x1; i++) elevation.push(round(min + (values[j * sidecar.width + i]! / 65535) * (max - min), 2));
  }
  return {
    width: x1 - x0 + 1,
    height: y1 - y0 + 1,
    cell_m: { x: round(cell.x, 4), y: round(cell.y, 4) },
    origin: { x: round(x - x0, 4), y: round(y - y0, 4) },
    elevation_m: elevation,
  };
}

/** Metres east and north from one point to another, on the same flat approximation as the patch. */
export function offsetM(from: { lat: number; lon: number }, to: { lat: number; lon: number }): { east_m: number; north_m: number } {
  return {
    east_m: round((to.lon - from.lon) * M_PER_DEG * Math.cos((from.lat * Math.PI) / 180), 1),
    north_m: round((to.lat - from.lat) * M_PER_DEG, 1),
  };
}

export function buildJob(
  scene: SceneSpec,
  specText: string,
  entities: ReadonlyMap<string, Entity>,
  heightmap: Heightmap,
  terrainDigest: string,
): RenderJob {
  const { viewpoint } = scene.staging;
  const places: RenderJob['places'] = {};
  for (const prop of scene.props ?? []) {
    if (prop.kind !== 'village') continue;
    const position = scene.positions.find((p) => p.claim === prop.claim)?.position;
    const found = resolvePosition(entities, prop.claim, position);
    if (typeof found === 'string' || !found.location) throw new Error(`props.${prop.id}: no location at ${prop.claim}`);
    places[prop.id] = offsetM(viewpoint, found.location);
  }
  return {
    format: 1,
    scene,
    spec_sha256: sha256(specText),
    terrain: { digest: terrainDigest, patch: cropPatch(heightmap, viewpoint.lat, viewpoint.lon) },
    places,
  };
}

/** Reads build/terrain/ and checks the heightmap against the hash in its manifest. */
export async function loadTerrain(dir: string): Promise<{ heightmap: Heightmap; digest: string }> {
  let files: [Buffer, string, string];
  try {
    files = [
      await readFile(join(dir, 'heightmap.png')),
      await readFile(join(dir, 'heightmap.json'), 'utf8'),
      await readFile(join(dir, 'manifest.json'), 'utf8'),
    ];
  } catch {
    throw new Error(`No terrain in ${dir}. Run \`npm run sources:fetch srtm-gl1 && npm run terrain:build\` first.`);
  }
  const [png, sidecar, manifestText] = files;
  const manifest = JSON.parse(manifestText) as { digest: string; outputs: Record<string, { sha256: string }> };
  if (manifest.outputs['heightmap.png']?.sha256 !== sha256(png)) {
    throw new Error(`${dir}/heightmap.png does not match manifest.json. Run \`npm run terrain:build\` again.`);
  }
  return { heightmap: { sidecar: JSON.parse(sidecar) as HeightmapSidecar, values: decodeGray16(png).values }, digest: manifest.digest };
}
