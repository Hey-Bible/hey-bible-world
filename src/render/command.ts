import type { SceneSpec, Shot } from '../scenes.js';

export interface Options {
  /** Path of the scene spec. */
  spec: string;
  style: string;
  blender: string;
  ffmpeg: string;
  /** Render on this machine over ssh. Undefined renders here. */
  host?: string;
  /** Where files go on the host, relative to its home folder. */
  remoteDir: string;
  /** Percentage of the spec's resolution, for drafts. */
  scale: number;
  keyFramesOnly: boolean;
  /** Only these shots. Empty means all of them. */
  shots: string[];
  terrain: string;
}

export interface Command {
  file: string;
  args: string[];
}

export const USAGE = `Usage: npm run render -- scenes/<story>/<scene>.yaml [options]

  --key-frames         render the stills only, with no clip
  --shot <id>          render only this shot (repeatable)
  --scale <percent>    percentage of the spec's resolution, for drafts (default 100)
  --style <name>       a module in blender/styles/ (default storybook-sticker)
  --host <ssh host>    run Blender on another machine over ssh
  --remote-dir <path>  folder on that machine, relative to its home (default hey-bible-world-render)
  --terrain <dir>      terrain build to use (default build/terrain)
  --blender <path>     Blender binary (default $BLENDER, then the macOS app)
  --ffmpeg <path>      ffmpeg binary (default $FFMPEG, then ffmpeg)`;

const SLUG = /^[a-z0-9]+(-[a-z0-9]+)*$/;
/** These reach a remote shell, so they may hold only characters that mean nothing to it. */
const SAFE_PATH = /^[A-Za-z0-9_./-]+$/;

export function parseArgs(args: string[], env: Record<string, string | undefined> = {}): Options {
  const options: Options = {
    spec: '',
    style: 'storybook-sticker',
    blender: env.BLENDER ?? '/Applications/Blender.app/Contents/MacOS/Blender',
    ffmpeg: env.FFMPEG ?? 'ffmpeg',
    remoteDir: 'hey-bible-world-render',
    scale: 100,
    keyFramesOnly: false,
    shots: [],
    terrain: 'build/terrain',
  };
  for (let i = 0; i < args.length; i++) {
    const arg = args[i]!;
    const value = () => {
      const next = args[++i];
      if (next === undefined || next.startsWith('--')) throw new Error(`${arg} needs a value.`);
      return next;
    };
    if (arg === '--key-frames') options.keyFramesOnly = true;
    else if (arg === '--shot') options.shots.push(value());
    else if (arg === '--scale') options.scale = Number(value());
    else if (arg === '--style') options.style = value();
    else if (arg === '--host') options.host = value();
    else if (arg === '--remote-dir') options.remoteDir = value();
    else if (arg === '--terrain') options.terrain = value();
    else if (arg === '--blender') options.blender = value();
    else if (arg === '--ffmpeg') options.ffmpeg = value();
    else if (arg.startsWith('-')) throw new Error(`Unknown option ${arg}.`);
    else if (options.spec) throw new Error('Render one scene at a time.');
    else options.spec = arg;
  }
  if (!options.spec) throw new Error('Name a scene spec.');
  if (!(Number.isInteger(options.scale) && options.scale >= 10 && options.scale <= 200)) throw new Error('--scale must be a whole number from 10 to 200.');
  if (!SLUG.test(options.style)) throw new Error('--style must be a name like storybook-sticker.');
  if (options.host !== undefined) {
    if (!/^[A-Za-z0-9][A-Za-z0-9_.@-]*$/.test(options.host)) throw new Error('--host must be a plain ssh host name.');
    if (!SAFE_PATH.test(options.remoteDir) || options.remoteDir.startsWith('/') || options.remoteDir.split('/').includes('..')) {
      throw new Error('--remote-dir must be a plain path inside the home folder.');
    }
    if (!SAFE_PATH.test(options.blender)) throw new Error('--blender must be a plain path when rendering on another machine.');
  }
  return options;
}

export interface BlenderPaths {
  /** The repository's blender/ folder. */
  code: string;
  job: string;
  out: string;
}

/**
 * The Blender command line. --factory-startup ignores the machine's own settings and add-ons, and
 * --python-exit-code makes a Python error fail the command, which Blender does not do by default.
 */
export function blenderCommand(options: Options, paths: BlenderPaths): Command {
  return {
    file: options.blender,
    args: [
      '--background',
      '--factory-startup',
      '-noaudio',
      '--python-exit-code',
      '1',
      '--python',
      `${paths.code}/render_scene.py`,
      '--',
      '--job',
      paths.job,
      '--out',
      paths.out,
      '--style',
      options.style,
      '--scale',
      String(options.scale),
      ...options.shots.flatMap((s) => ['--shot', s]),
      ...(options.keyFramesOnly ? ['--key-frames'] : []),
    ],
  };
}

/** The commands that render on another machine: send the code and the job, render, fetch the result. */
export function remoteCommands(options: Options, local: BlenderPaths): { send: Command[]; render: Command; fetch: Command } {
  const { host, remoteDir } = options;
  if (!host) throw new Error('No host to render on.');
  const ssh = (line: string): Command => ({ file: 'ssh', args: ['-o', 'BatchMode=yes', host, line] });
  const blender = blenderCommand(options, { code: `${remoteDir}/blender`, job: `${remoteDir}/job.json`, out: `${remoteDir}/out` });
  return {
    send: [
      ssh(`mkdir -p ${remoteDir}/blender && rm -rf ${remoteDir}/out`),
      { file: 'rsync', args: ['-a', '--delete', '--exclude', '__pycache__', `${local.code}/`, `${host}:${remoteDir}/blender/`] },
      { file: 'rsync', args: ['-a', local.job, `${host}:${remoteDir}/job.json`] },
    ],
    render: ssh([blender.file, ...blender.args].join(' ')),
    fetch: { file: 'rsync', args: ['-a', `${host}:${remoteDir}/out/`, `${local.out}/`] },
  };
}

/** Turns the numbered frames into an H.264 clip that plays in browsers. */
export function ffmpegCommand(ffmpeg: string, fps: number, framesDir: string, out: string): Command {
  return {
    file: ffmpeg,
    args: [
      '-y', '-loglevel', 'error',
      '-framerate', String(fps),
      '-i', `${framesDir}/%05d.png`,
      '-c:v', 'libx264', '-preset', 'slow', '-crf', '18',
      '-pix_fmt', 'yuv420p', '-movflags', '+faststart',
      '-map_metadata', '-1',
      out,
    ],
  };
}

export function selectShots(scene: SceneSpec, ids: string[]): Shot[] {
  for (const id of ids) if (!scene.shots.some((s) => s.id === id)) throw new Error(`The scene has no shot "${id}".`);
  return ids.length === 0 ? scene.shots : scene.shots.filter((s) => ids.includes(s.id));
}
