import { readdir, readFile } from 'node:fs/promises';
import { join } from 'node:path';
import type { SceneSpec, Shot } from '../scenes.js';
import { type Options, selectShots } from './command.js';
import { type RenderJob, sha256 } from './job.js';

/** What the Python side reports about the render, in report.json. */
export interface BlenderReport {
  blender: string;
  engine: string;
  device: string;
  frames: number;
  seconds: number;
}

export interface RenderManifest {
  format: 1;
  generator: string;
  scene: string;
  style: string;
  inputs: {
    spec: string;
    spec_sha256: string;
    terrain_digest: string;
    /** The exact job Blender read. */
    job_sha256: string;
    /** Hash of every file in blender/, so a change to the art is visible. */
    code_sha256: string;
    commit: string;
    /** True when the working tree had changes that the commit does not hold. */
    dirty: boolean;
  };
  staging: SceneSpec['staging'];
  positions: SceneSpec['positions'];
  resolution: { width: number; height: number; fps: number };
  render: BlenderReport;
  shots: { id: string; verses: string[]; seconds: number; key_frame: string }[];
  clip: { file: string; seconds: number } | null;
  outputs: Record<string, { sha256: string; bytes: number }>;
}

/** Blender's resolution_percentage truncates, and H.264 needs even sizes, so the scaled size is rounded down to even. */
export function scaledSize({ width, height }: { width: number; height: number }, scale: number): { width: number; height: number } {
  const even = (n: number) => Math.floor((n * scale) / 200) * 2;
  return { width: even(width), height: even(height) };
}

export const keyFramePath = (scene: SceneSpec, shot: Shot) => `key-frames/${scene.shots.indexOf(shot) + 1}-${shot.id}.png`;

export async function hashTree(dir: string): Promise<string> {
  const files = (await readdir(dir, { recursive: true, withFileTypes: true }))
    .filter((e) => e.isFile() && !e.parentPath.includes('__pycache__') && !e.name.startsWith('.'))
    .map((e) => join(e.parentPath, e.name))
    .sort();
  const lines = await Promise.all(files.map(async (f) => `${sha256(await readFile(f))}  ${f.slice(dir.length)}\n`));
  return sha256(lines.join(''));
}

export interface ManifestInputs {
  job: RenderJob;
  jobText: string;
  options: Options;
  report: BlenderReport;
  commit: string;
  dirty: boolean;
  codeSha256: string;
  /** File contents by path relative to the output folder. */
  outputs: Map<string, Buffer>;
}

export function buildManifest(inputs: ManifestInputs): RenderManifest {
  const { job, options, outputs } = inputs;
  const { scene } = job;
  const shots = selectShots(scene, options.shots);
  const listed: RenderManifest['outputs'] = {};
  for (const path of [...outputs.keys()].sort()) {
    const body = outputs.get(path)!;
    listed[path] = { sha256: sha256(body), bytes: body.length };
  }
  return {
    format: 1,
    generator: `npm run render -- scenes/${scene.id}.yaml`,
    scene: scene.id,
    style: options.style,
    inputs: {
      spec: `scenes/${scene.id}.yaml`,
      spec_sha256: job.spec_sha256,
      terrain_digest: job.terrain.digest,
      job_sha256: sha256(inputs.jobText),
      code_sha256: inputs.codeSha256,
      commit: inputs.commit,
      dirty: inputs.dirty,
    },
    staging: scene.staging,
    positions: scene.positions,
    resolution: { ...scaledSize(scene.render, options.scale), fps: scene.render.fps },
    render: inputs.report,
    shots: shots.map((s) => ({ id: s.id, verses: s.verses, seconds: s.seconds, key_frame: keyFramePath(scene, s) })),
    clip: options.keyFramesOnly ? null : { file: 'clip.mp4', seconds: shots.reduce((n, s) => n + s.seconds, 0) },
    outputs: listed,
  };
}
