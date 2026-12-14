import { execFile } from 'node:child_process';

export interface CommandResult {
  code: number;
  stdout: string;
  stderr: string;
}

/** Runs a short command and collects its output. Injected so tests never run gh or git. */
export type CommandRunner = (cmd: string, args: string[], options?: { cwd?: string }) => Promise<CommandResult>;

export const runCommand: CommandRunner = (cmd, args, options = {}) =>
  new Promise((resolve, reject) => {
    execFile(cmd, args, { cwd: options.cwd, maxBuffer: 64 * 1024 * 1024 }, (error, stdout, stderr) => {
      if (error && typeof error.code !== 'number') {
        reject(new Error(`Could not run ${cmd}: ${error.message}`));
        return;
      }
      resolve({ code: error ? Number(error.code) : 0, stdout, stderr });
    });
  });

/** Runs a command and returns stdout, or throws with its stderr. */
export async function mustRun(run: CommandRunner, cmd: string, args: string[], options?: { cwd?: string }): Promise<string> {
  const result = await run(cmd, args, options);
  if (result.code !== 0) {
    throw new Error(`${cmd} ${args.join(' ')} exited with ${result.code}: ${result.stderr.trim() || result.stdout.trim()}`);
  }
  return result.stdout;
}
