import { readFile } from 'node:fs/promises';
import { join } from 'node:path';
import { parse } from 'yaml';
import { compileSchema, describeErrors } from '../schema.js';
import type { Correction } from './corrections.js';
import type { BBox } from './grid.js';

export interface TerrainConfig {
  source: string;
  tiles: string[];
  bbox: BBox;
  heightmap: { step: number };
  web_tiles: { min_zoom: number; max_zoom: number; tile_size: 256 | 512; encoding: 'terrarium' };
}

export const CONFIG_PATH = join('terrain', 'config.yaml');
export const CORRECTIONS_PATH = join('terrain', 'corrections.yaml');

function validate(schema: string, data: unknown, path: string): void {
  const check = compileSchema(schema);
  if (!check(data)) {
    throw new Error(`${path} is invalid:\n${describeErrors(check.errors).map((p) => `  ${p}`).join('\n')}`);
  }
}

export function parseConfig(text: string, path = CONFIG_PATH): TerrainConfig {
  const data: unknown = parse(text);
  validate('terrain-config.schema.json', data, path);
  const config = data as TerrainConfig;
  const { bbox, web_tiles: tiles } = config;
  const problems: string[] = [];
  if (!(bbox.west < bbox.east && bbox.south < bbox.north)) problems.push('bbox: west must be < east and south < north');
  if (tiles.min_zoom > tiles.max_zoom) problems.push('web_tiles: min_zoom must be <= max_zoom');
  if (problems.length > 0) throw new Error(`${path} is invalid:\n${problems.map((p) => `  ${p}`).join('\n')}`);
  return config;
}

export function parseCorrections(text: string, path = CORRECTIONS_PATH): Correction[] {
  compileSchema('terrain-config.schema.json'); // registers the bbox definition the corrections schema refers to
  const data: unknown = parse(text);
  validate('terrain-corrections.schema.json', data, path);
  const corrections = (data as { corrections: Correction[] }).corrections;
  const seen = new Set<string>();
  for (const c of corrections) {
    if (seen.has(c.id)) throw new Error(`${path} is invalid:\n  duplicate correction id "${c.id}"`);
    seen.add(c.id);
  }
  return corrections;
}

export async function loadConfig(root: string): Promise<{ config: TerrainConfig; text: string }> {
  const text = await readFile(join(root, CONFIG_PATH), 'utf8');
  return { config: parseConfig(text), text };
}

export async function loadCorrections(root: string): Promise<{ corrections: Correction[]; text: string }> {
  const text = await readFile(join(root, CORRECTIONS_PATH), 'utf8');
  return { corrections: parseCorrections(text), text };
}
