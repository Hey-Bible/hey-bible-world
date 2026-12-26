import { mkdir, readdir, rename, rm } from 'node:fs/promises';
import { join } from 'node:path';
import { ifExists } from '../files.js';
import { mustRun, type CommandRunner } from './exec.js';

/** About three months of nightly copies. The host keeps its own backups for the last few days. */
const KEEP = 90;
const DUMP = /^queue-\d{4}-\d{2}-\d{2}\.dump$/;

/** Connection settings as environment variables, so the password never shows in the process list. */
export function pgEnv(connectionString: string): Record<string, string> {
  const url = new URL(connectionString);
  const sslMode = url.searchParams.get('sslmode');
  const sslRootCert = url.searchParams.get('sslrootcert');
  return {
    PGHOST: url.hostname,
    PGPORT: url.port || '5432',
    PGUSER: decodeURIComponent(url.username),
    PGPASSWORD: decodeURIComponent(url.password),
    PGDATABASE: decodeURIComponent(url.pathname.slice(1)) || 'postgres',
    ...(sslMode ? { PGSSLMODE: sslMode } : {}),
    ...(sslRootCert ? { PGSSLROOTCERT: sslRootCert } : {}),
  };
}

/** The dated backups in `dir`, oldest first. */
export async function listBackups(dir: string): Promise<string[]> {
  return ((await ifExists(readdir(dir))) ?? []).filter((name) => DUMP.test(name)).sort();
}

/** Copies the queue and the run history to a dated file with pg_dump, and removes copies past the last `KEEP`. */
export async function backUp(run: CommandRunner, pgDump: string, connectionString: string, dir: string, now: Date): Promise<string> {
  await mkdir(dir, { recursive: true, mode: 0o700 });
  const file = join(dir, `queue-${now.toISOString().slice(0, 10)}.dump`);
  // Renamed when complete, so a dump that was cut short never looks like a backup.
  const partial = `${file}.partial`;
  await mustRun(run, pgDump, ['--format=custom', '--schema=pgboss', '--schema=runner', `--file=${partial}`], { env: { ...process.env, ...pgEnv(connectionString) } });
  await rename(partial, file);
  for (const old of (await listBackups(dir)).slice(0, -KEEP)) await rm(join(dir, old));
  return file;
}
