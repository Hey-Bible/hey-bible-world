import { execFileSync } from 'node:child_process';
import { mkdtemp, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { parse } from 'yaml';
import { beforeAll, describe, expect, it } from 'vitest';
import { readFile } from 'node:fs/promises';
import { checkData } from '../src/check.js';
import { blenderCommand, ffmpegCommand, parseArgs, remoteCommands, selectShots } from '../src/render/command.js';
import { buildJob, cropPatch, type Heightmap, loadTerrain, offsetM, sha256 } from '../src/render/job.js';
import { buildManifest, hashTree, scaledSize } from '../src/render/manifest.js';
import type { SceneSpec } from '../src/scenes.js';
import { buildHeightmap } from '../src/terrain/heightmap.js';
import { decodeGray16, encodeGray16, encodeRgba8 } from '../src/terrain/png.js';
import type { Entity } from '../src/types.js';

const ROOT = new URL('..', import.meta.url).pathname;
const SPEC = 'scenes/nativity/shepherds.yaml';
const paths = { code: '/repo/blender', job: '/repo/build/job.json', out: '/repo/build/out' };

let scene: SceneSpec;
let specText: string;
let entities: Map<string, Entity>;
let heightmap: Heightmap;
let png: Buffer;

beforeAll(async () => {
  specText = await readFile(join(ROOT, SPEC), 'utf8');
  scene = parse(specText) as SceneSpec;
  entities = new Map([...(await checkData(ROOT)).entities].map(([id, e]) => [id, e.entity]));
  // A small synthetic terrain around Bethlehem that rises 1 m per pixel to the east.
  const width = 120;
  const height = 100;
  const data = Float32Array.from({ length: width * height }, (_, k) => k % width);
  const built = buildHeightmap({ width, height, lon0: 35.19, lat0: 31.73, step: 1 / 1800, data }, 1);
  png = built.png;
  heightmap = { sidecar: built.sidecar, values: decodeGray16(png).values };
});

describe('parseArgs', () => {
  it('has defaults, and takes the binaries from the environment', () => {
    expect(parseArgs([SPEC])).toMatchObject({ spec: SPEC, style: 'storybook-sticker', scale: 100, shots: [], keyFramesOnly: false, ffmpeg: 'ffmpeg' });
    expect(parseArgs([SPEC], { BLENDER: '/b', FFMPEG: '/f' })).toMatchObject({ blender: '/b', ffmpeg: '/f' });
  });

  it('rejects mistakes', () => {
    expect(() => parseArgs([])).toThrow('Name a scene spec');
    expect(() => parseArgs([SPEC, SPEC])).toThrow('one scene at a time');
    expect(() => parseArgs([SPEC, '--sclae', '50'])).toThrow('Unknown option --sclae');
    expect(() => parseArgs([SPEC, '--shot'])).toThrow('--shot needs a value');
    expect(() => parseArgs([SPEC, '--scale', 'big'])).toThrow('--scale');
    expect(() => parseArgs([SPEC, '--style', '../x'])).toThrow('--style');
  });

  it('refuses anything that a remote shell could act on', () => {
    const remote = (...extra: string[]) => () => parseArgs([SPEC, '--host', 'mini', ...extra]);
    expect(remote()).not.toThrow();
    for (const dir of ['a b', 'a;rm', '$HOME', '/etc', '../up', '~']) expect(remote('--remote-dir', dir)).toThrow('--remote-dir');
    expect(remote('--blender', '/Applications/My Blender')).toThrow('--blender');
    expect(() => parseArgs([SPEC, '--host', '-oProxyCommand=x'])).toThrow('--host');
  });
});

describe('commands', () => {
  it('runs Blender with no window, no user settings and errors that fail the command', () => {
    const { file, args } = blenderCommand(parseArgs([SPEC, '--shot', 'watch', '--scale', '50', '--key-frames', '--blender', '/b']), paths);
    expect(file).toBe('/b');
    expect(args).toEqual([
      '--background', '--factory-startup', '-noaudio', '--python-exit-code', '1', '--python', '/repo/blender/render_scene.py', '--',
      '--job', paths.job, '--out', paths.out, '--style', 'storybook-sticker', '--scale', '50', '--shot', 'watch', '--key-frames',
    ]);
  });

  it('sends only the code and the job to another machine, and stays in one folder there', () => {
    const { send, render, fetch } = remoteCommands(parseArgs([SPEC, '--host', 'mini', '--remote-dir', 'work/dev', '--blender', '/b']), paths);
    expect(send.map((c) => [c.file, ...c.args].join(' '))).toEqual([
      'ssh -o BatchMode=yes mini mkdir -p work/dev/blender && rm -rf work/dev/out',
      'rsync -a --delete --exclude __pycache__ /repo/blender/ mini:work/dev/blender/',
      'rsync -a /repo/build/job.json mini:work/dev/job.json',
    ]);
    expect(render.args.slice(0, 3)).toEqual(['-o', 'BatchMode=yes', 'mini']);
    expect(render.args[3]).toMatch(/^\/b --background .*--python work\/dev\/blender\/render_scene\.py -- --job work\/dev\/job\.json --out work\/dev\/out /);
    expect(fetch).toEqual({ file: 'rsync', args: ['-a', 'mini:work/dev/out/', '/repo/build/out/'] });
  });

  it('makes a clip that browsers play, at the spec\'s frame rate', () => {
    const { args } = ffmpegCommand('ffmpeg', 24, '/out/frames', '/out/clip.mp4');
    expect(args.join(' ')).toContain('-framerate 24 -i /out/frames/%05d.png');
    expect(args.join(' ')).toContain('-pix_fmt yuv420p');
    expect(args.at(-1)).toBe('/out/clip.mp4');
  });

  it('selects shots in the order of the scene', () => {
    expect(selectShots(scene, ['good-news', 'watch']).map((s) => s.id)).toEqual(['watch', 'good-news']);
    expect(() => selectShots(scene, ['nope'])).toThrow('no shot "nope"');
  });
});

describe('the job', () => {
  it('decodes the heightmap that the terrain build writes', () => {
    const values = Uint16Array.from([0, 1, 256, 65535, 40000, 7]);
    expect(decodeGray16(encodeGray16(3, 2, values))).toEqual({ width: 3, height: 2, values });
    expect(() => decodeGray16(encodeRgba8(1, 1, new Uint8Array(4)))).toThrow('16-bit greyscale');
    expect(() => decodeGray16(Buffer.from('hello, world'))).toThrow('Not a PNG');
  });

  it('crops the land around the viewpoint and keeps the viewpoint\'s place in it', () => {
    const { sidecar } = heightmap;
    const lon = sidecar.first_pixel_center.lon + 60 * sidecar.pixel_size_deg;
    const lat = sidecar.first_pixel_center.lat - 50 * sidecar.pixel_size_deg;
    const patch = cropPatch(heightmap, lat, lon, 500);
    expect(patch.cell_m.y).toBeCloseTo(61.8, 1);
    expect(patch.cell_m.x).toBeCloseTo(61.8 * Math.cos((lat * Math.PI) / 180), 1);
    expect(patch.elevation_m).toHaveLength(patch.width * patch.height);
    const at = Math.round(patch.origin.y) * patch.width + Math.round(patch.origin.x);
    expect(patch.elevation_m[at]).toBeCloseTo(60, 1);
    expect(() => cropPatch(heightmap, 40, 35)).toThrow('outside the terrain');
  });

  it('measures offsets in metres', () => {
    const { east_m, north_m } = offsetM({ lat: 31.7, lon: 35.2 }, { lat: 31.71, lon: 35.19 });
    expect(north_m).toBeCloseTo(1112, 0);
    expect(east_m).toBeCloseTo(-946, 0);
  });

  it('resolves the village from the position the scene takes, and is the same every time', () => {
    const job = buildJob(scene, specText, entities, heightmap, 'digest');
    expect(job.spec_sha256).toBe(sha256(specText));
    expect(Object.keys(job.places)).toEqual(['bethlehem']);
    expect(Math.hypot(job.places.bethlehem!.east_m, job.places.bethlehem!.north_m)).toBeGreaterThan(1200);
    expect(JSON.stringify(buildJob(scene, specText, entities, heightmap, 'digest'))).toBe(JSON.stringify(job));
  });

  it('refuses terrain that is missing or does not match its manifest', async () => {
    const dir = await mkdtemp(join(tmpdir(), 'hbw-terrain-'));
    await expect(loadTerrain(dir)).rejects.toThrow('terrain:build');
    const manifest = (hash: string) => JSON.stringify({ digest: 'd', outputs: { 'heightmap.png': { sha256: hash } } });
    await writeFile(join(dir, 'heightmap.png'), png);
    await writeFile(join(dir, 'heightmap.json'), JSON.stringify(heightmap.sidecar));
    await writeFile(join(dir, 'manifest.json'), manifest('0'));
    await expect(loadTerrain(dir)).rejects.toThrow('does not match');
    await writeFile(join(dir, 'manifest.json'), manifest(sha256(png)));
    expect((await loadTerrain(dir)).digest).toBe('d');
  });
});

describe('the manifest', () => {
  const report = { blender: '5.3.1', engine: 'BLENDER_EEVEE', device: 'METAL', frames: 4, seconds: 9 };
  const manifest = (...args: string[]) => {
    const job = buildJob(scene, specText, entities, heightmap, 'digest');
    const outputs = new Map([['key-frames/1-watch.png', Buffer.from('b')], ['clip.mp4', Buffer.from('a')]]);
    return buildManifest({ job, jobText: 'job', options: parseArgs([SPEC, ...args]), report, commit: 'abc', dirty: false, codeSha256: 'c', outputs });
  };

  it('records the inputs, the Blender version, the staging choices and a hash for every file', () => {
    const m = manifest();
    expect(m.inputs).toEqual({
      spec: SPEC, spec_sha256: sha256(specText), terrain_digest: 'digest', job_sha256: sha256('job'), code_sha256: 'c', commit: 'abc', dirty: false,
    });
    expect(m.render.blender).toBe('5.3.1');
    expect(m.staging.viewpoint.basis).toBe('staging-choice');
    expect(m.positions).toEqual(scene.positions);
    expect(m.outputs).toEqual({
      'clip.mp4': { sha256: sha256('a'), bytes: 1 },
      'key-frames/1-watch.png': { sha256: sha256('b'), bytes: 1 },
    });
    expect(m.clip).toEqual({ file: 'clip.mp4', seconds: 17 });
    expect(m.shots.map((s) => s.key_frame)).toEqual([
      'key-frames/1-watch.png', 'key-frames/2-glory.png', 'key-frames/3-good-news.png', 'key-frames/4-heavenly-host.png',
    ]);
  });

  it('covers only what was rendered', () => {
    const m = manifest('--shot', 'good-news', '--key-frames', '--scale', '50');
    expect(m.shots.map((s) => s.key_frame)).toEqual(['key-frames/3-good-news.png']);
    expect(m.clip).toBeNull();
    expect(m.resolution).toEqual({ width: 960, height: 540, fps: 24 });
  });

  it('keeps sizes even for H.264', () => {
    expect(scaledSize({ width: 1920, height: 1080 }, 33)).toEqual({ width: 632, height: 356 });
  });

  it('hashes the renderer\'s code by content and path', async () => {
    const a = await mkdtemp(join(tmpdir(), 'hbw-code-'));
    const b = await mkdtemp(join(tmpdir(), 'hbw-code-'));
    await writeFile(join(a, 'x.py'), '1');
    await writeFile(join(b, 'x.py'), '1');
    expect(await hashTree(a)).toBe(await hashTree(b));
    await writeFile(join(b, 'x.py'), '2');
    expect(await hashTree(a)).not.toBe(await hashTree(b));
  });
});

describe('the Python renderer', () => {
  it('passes its own tests, which need Python but not Blender', () => {
    const run = () => execFileSync('python3', ['-B', '-m', 'unittest', 'discover', '-s', 'blender/tests'], { cwd: ROOT, stdio: 'pipe' });
    expect(run).not.toThrow();
  }, 30_000);
});
