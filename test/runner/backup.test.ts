import { mkdir, readdir, writeFile } from 'node:fs/promises';
import { join } from 'node:path';
import { describe, expect, it } from 'bun:test';
import { backUp, listBackups, pgEnv } from '../../src/runner/backup.js';
import type { CommandRunner } from '../../src/runner/exec.js';
import { tempDir } from './fakes.js';

const URL = 'postgres://queue.abc:p%40ss@db.example.test:5432/postgres?sslmode=require';
const at = new Date('2026-12-26T03:30:00Z');

describe('backUp', () => {
  it('dumps the queue and run history to a dated file without showing the password', async () => {
    const dir = join(await tempDir(), 'backups');
    let call: { args: string[]; env: NodeJS.ProcessEnv | undefined } | undefined;
    const run: CommandRunner = async (_cmd, args, options) => {
      call = { args, env: options?.env };
      await writeFile(args.find((a) => a.startsWith('--file='))!.slice('--file='.length), 'dump');
      return { code: 0, stdout: '', stderr: '' };
    };
    expect(await backUp(run, 'pg_dump', URL, dir, at)).toBe(join(dir, 'queue-2026-12-26.dump'));
    expect(await readdir(dir)).toEqual(['queue-2026-12-26.dump']);
    expect(call!.args).toContain('--schema=pgboss');
    expect(call!.args).toContain('--schema=runner');
    expect(call!.args.join(' ')).not.toContain('p@ss');
    expect(call!.env).toMatchObject({ PGHOST: 'db.example.test', PGUSER: 'queue.abc', PGPASSWORD: 'p@ss', PGSSLMODE: 'require' });
  });

  it('does not count a dump that failed as a backup', async () => {
    const dir = await tempDir();
    const run: CommandRunner = async () => ({ code: 1, stdout: '', stderr: 'server version mismatch' });
    await expect(backUp(run, 'pg_dump', URL, dir, at)).rejects.toThrow('server version mismatch');
    expect(await listBackups(dir)).toEqual([]);
  });

  it('keeps the newest 90 copies and touches nothing else', async () => {
    const dir = await tempDir();
    await mkdir(dir, { recursive: true });
    for (let i = 0; i < 95; i++) await writeFile(join(dir, `queue-${new Date(Date.UTC(2026, 0, 1 + i)).toISOString().slice(0, 10)}.dump`), '');
    await writeFile(join(dir, 'before-the-move.dump'), '');
    const run: CommandRunner = async (_cmd, args) => {
      await writeFile(args.find((a) => a.startsWith('--file='))!.slice('--file='.length), '');
      return { code: 0, stdout: '', stderr: '' };
    };
    await backUp(run, 'pg_dump', URL, dir, at);
    const left = await listBackups(dir);
    expect(left).toHaveLength(90);
    expect(left.at(-1)).toBe('queue-2026-12-26.dump');
    expect(await readdir(dir)).toContain('before-the-move.dump');
  });

  it('uses the default port and database when the connection string has none', () => {
    expect(pgEnv('postgres://u:p@localhost')).toEqual({ PGHOST: 'localhost', PGPORT: '5432', PGUSER: 'u', PGPASSWORD: 'p', PGDATABASE: 'postgres' });
  });
});
