import { execFileSync, spawn } from 'node:child_process';
import { mkdir, readFile, rm, writeFile } from 'node:fs/promises';
import { join, relative, resolve, sep } from 'node:path';
import { fileURLToPath } from 'node:url';
import { checkData } from '../check.js';
import type { SceneSpec } from '../scenes.js';
import { blenderCommand, type Command, ffmpegCommand, parseArgs, remoteCommands, selectShots, USAGE } from './command.js';
import { buildJob, loadTerrain } from './job.js';
import { type BlenderReport, buildManifest, hashTree, keyFramePath } from './manifest.js';

const root = process.cwd();
const code = fileURLToPath(new URL('../../blender', import.meta.url));

function run({ file, args }: Command, quiet = false): Promise<void> {
  return new Promise((done, fail) => {
    const child = spawn(file, args, { stdio: ['ignore', 'pipe', 'inherit'] });
    let tail = '';
    child.stdout.on('data', (chunk: Buffer) => {
      const text = chunk.toString();
      tail = (tail + text).slice(-4000);
      if (!quiet) for (const line of text.split('\n')) if (line.startsWith('[scene]')) console.log(`  ${line.slice(8)}`);
    });
    child.on('error', (error) => fail(new Error(`Could not run ${file}: ${error.message}`)));
    child.on('close', (status) => (status === 0 ? done() : fail(new Error(`${file} exited with ${status}.\n${tail}`))));
  });
}

const git = (...args: string[]) => execFileSync('git', args, { cwd: root, encoding: 'utf8' }).trim();

async function main(): Promise<number> {
  let options;
  try {
    options = parseArgs(process.argv.slice(2), process.env);
  } catch (error) {
    console.error(`✗ ${(error as Error).message}\n\n${USAGE}`);
    return 2;
  }

  // Nothing is drawn from data that fails its checks.
  const { entities, scenes, problems } = await checkData(root);
  if (problems.length > 0) {
    for (const p of problems) console.error(`✗ ${p.path}: ${p.message}`);
    return 1;
  }
  const path = relative(root, resolve(options.spec)).split(sep).join('/');
  const loaded = scenes.find((s) => s.path === path);
  if (!loaded) throw new Error(`${options.spec} is not a scene spec under scenes/.`);
  const scene = loaded.data as SceneSpec;
  const shots = selectShots(scene, options.shots);

  const { heightmap, digest } = await loadTerrain(resolve(options.terrain));
  const graph = new Map([...entities].map(([id, e]) => [id, e.entity]));
  const job = buildJob(scene, await readFile(join(root, path), 'utf8'), graph, heightmap, digest);
  const jobText = `${JSON.stringify(job)}\n`;

  const out = join(root, 'build', 'scenes', scene.id);
  await rm(out, { recursive: true, force: true });
  await mkdir(out, { recursive: true });
  const jobPath = join(out, 'job.json');
  await writeFile(jobPath, jobText);

  const paths = { code, job: jobPath, out };
  const started = Date.now();
  console.log(`Rendering ${scene.id} in ${options.style}${options.host ? ` on ${options.host}` : ''}`);
  if (options.host) {
    const remote = remoteCommands(options, paths);
    for (const command of remote.send) await run(command, true);
    await run(remote.render);
    await run(remote.fetch, true);
  } else {
    await run(blenderCommand(options, paths));
  }
  const report = JSON.parse(await readFile(join(out, 'report.json'), 'utf8')) as BlenderReport;
  if (!options.keyFramesOnly) await run(ffmpegCommand(options.ffmpeg, scene.render.fps, join(out, 'frames'), join(out, 'clip.mp4')));

  const files = shots.map((s) => keyFramePath(scene, s));
  if (!options.keyFramesOnly) files.push('clip.mp4');
  const outputs = new Map<string, Buffer>();
  for (const file of files) outputs.set(file, await readFile(join(out, file)));
  const manifest = buildManifest({
    job,
    jobText,
    options,
    report,
    commit: git('rev-parse', 'HEAD'),
    dirty: git('status', '--porcelain') !== '',
    codeSha256: await hashTree(code),
    outputs,
  });
  await writeFile(join(out, 'manifest.json'), `${JSON.stringify(manifest, null, 2)}\n`);
  // TODO(#12): upload build/scenes/ to R2. manifest.json lists the files to send with their hashes.

  console.log(`✓ ${report.frames} frames in ${Math.round(report.seconds)} s (${report.engine}, ${report.device}); ${Math.round((Date.now() - started) / 1000)} s in all`);
  for (const file of [...files, 'manifest.json']) console.log(`  ${relative(root, join(out, file))}`);
  return 0;
}

main().then(
  (status) => {
    process.exitCode = status;
  },
  (error: Error) => {
    console.error(`✗ ${error.message}`);
    process.exitCode = 1;
  },
);
