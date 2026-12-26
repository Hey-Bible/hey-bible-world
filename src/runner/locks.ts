import { randomUUID } from 'node:crypto';
import { mkdir, open, readdir, readFile, rename, rm, rmdir, stat, writeFile } from 'node:fs/promises';
import { hostname } from 'node:os';
import { join } from 'node:path';
import { ifExists } from '../files.js';

export interface LockInfo {
  key: string;
  token: string;
  pid: number;
  host: string;
  acquiredAt: string;
  expiresAt: string;
  /** Free-form details, such as the run id. */
  note?: string;
}

export interface LockOptions {
  /** A lock older than this is stale. */
  ttlMs: number;
  now?: () => number;
  /** Whether a process is still running. Injected for tests. */
  isAlive?: (pid: number) => boolean;
}

export interface Lock {
  info: LockInfo;
  /** Points the lock at another process, for example the worker that took over the job. */
  handOff(pid: number, note?: string): Promise<void>;
  release(): Promise<void>;
}

/** A breaker directory left by a crashed process is ignored after this long. */
const BREAKER_STALE_MS = 60_000;

export function processIsAlive(pid: number): boolean {
  try {
    process.kill(pid, 0);
    return true;
  } catch (error) {
    const { code } = error as NodeJS.ErrnoException;
    if (code === 'ESRCH') return false;
    if (code === 'EPERM') return true; // Running, as another user.
    throw error;
  }
}

/** Turns a job key into a safe file name. */
export function lockFileName(key: string): string {
  return `${key.replace(/[^A-Za-z0-9._-]/g, '_')}.lock`;
}

/**
 * File locks, one per job key, in one directory.
 *
 * A lock is a file created with O_EXCL, so only one caller can create it. A lock
 * is stale when it has expired or its process on this host has died. Breaking a
 * stale lock happens under a per-lock breaker directory (mkdir is atomic), and the
 * breaker re-reads the lock first, so a fresh lock taken by someone else in the
 * meantime is never removed.
 */
export class LockDir {
  private readonly ttlMs: number;
  private readonly now: () => number;
  private readonly isAlive: (pid: number) => boolean;

  constructor(
    readonly dir: string,
    options: LockOptions,
  ) {
    this.ttlMs = options.ttlMs;
    this.now = options.now ?? Date.now;
    this.isAlive = options.isAlive ?? processIsAlive;
  }

  private path(key: string): string {
    return join(this.dir, lockFileName(key));
  }

  isStale(info: LockInfo): boolean {
    if (Date.parse(info.expiresAt) <= this.now()) return true;
    return info.host === hostname() && !this.isAlive(info.pid);
  }

  async read(key: string): Promise<LockInfo | null> {
    return readLock(this.path(key));
  }

  /** Takes the lock for `key`, or returns null if a live lock holds it. */
  async acquire(key: string, note?: string): Promise<Lock | null> {
    await mkdir(this.dir, { recursive: true });
    const created = await this.tryCreate(key, note);
    if (created) return created;
    const existing = await this.read(key);
    if (existing && !this.isStale(existing)) return null;
    if (!(await this.breakIfStale(this.path(key), existing?.token ?? null))) return null;
    return this.tryCreate(key, note);
  }

  /** Takes over a lock another process acquired, given its token (for example a worker the tick started). */
  async adopt(key: string, token: string): Promise<Lock | null> {
    const info = await this.read(key);
    if (!info || info.token !== token) return null;
    return this.handle(this.path(key), info);
  }

  /** Every live lock. Stale locks are removed on the way. */
  async active(): Promise<LockInfo[]> {
    const names = (await ifExists(readdir(this.dir))) ?? [];
    const live: LockInfo[] = [];
    for (const name of names.filter((n) => n.endsWith('.lock')).sort()) {
      const path = join(this.dir, name);
      const info = await readLock(path);
      if (!info) continue;
      if (!this.isStale(info)) {
        live.push(info);
        continue;
      }
      await this.breakIfStale(path, info.token);
    }
    return live;
  }

  private async tryCreate(key: string, note?: string): Promise<Lock | null> {
    const path = this.path(key);
    const now = this.now();
    const info: LockInfo = {
      key,
      token: randomUUID(),
      pid: process.pid,
      host: hostname(),
      acquiredAt: new Date(now).toISOString(),
      expiresAt: new Date(now + this.ttlMs).toISOString(),
      ...(note ? { note } : {}),
    };
    let handle;
    try {
      handle = await open(path, 'wx');
    } catch (error) {
      if ((error as NodeJS.ErrnoException).code === 'EEXIST') return null;
      throw error;
    }
    try {
      await handle.writeFile(JSON.stringify(info));
    } finally {
      await handle.close();
    }
    return this.handle(path, info);
  }

  private handle(path: string, info: LockInfo): Lock {
    return {
      info,
      handOff: async (pid, note) => {
        const current = await readLock(path);
        if (current?.token !== info.token) throw new Error(`Lock ${info.key} is no longer ours.`);
        info.pid = pid;
        if (note) info.note = note;
        // Write then rename, so a reader never sees a half-written lock.
        const tmp = `${path}.${info.token}.tmp`;
        await writeFile(tmp, JSON.stringify(info));
        await rename(tmp, path);
      },
      release: async () => {
        const current = await readLock(path);
        if (current?.token === info.token) await rm(path, { force: true });
      },
    };
  }

  /**
   * Removes the lock file at `path` if it still has `token` and is still stale.
   * Returns true if the lock is gone afterwards and the caller may try to take it.
   */
  private async breakIfStale(path: string, token: string | null): Promise<boolean> {
    const breaker = `${path}.break`;
    try {
      await mkdir(breaker);
    } catch (error) {
      if ((error as NodeJS.ErrnoException).code !== 'EEXIST') throw error;
      // Someone else is breaking it. Clear a breaker left by a crash, and let this caller lose the round.
      const made = await ifExists(stat(breaker));
      if (made && this.now() - made.mtimeMs > BREAKER_STALE_MS) await ifExists(rmdir(breaker));
      return false;
    }
    try {
      const current = await readLock(path);
      if (current === null) return true;
      if (current.token !== token || !this.isStale(current)) return false;
      await rm(path, { force: true });
      return true;
    } finally {
      await ifExists(rmdir(breaker)); // Another caller may have cleared it as stale.
    }
  }
}

async function readLock(path: string): Promise<LockInfo | null> {
  const text = await ifExists(readFile(path, 'utf8'));
  if (text === undefined) return null;
  try {
    return JSON.parse(text) as LockInfo;
  } catch (error) {
    if (!(error instanceof SyntaxError)) throw error;
    return unreadableLock(path);
  }
}

/**
 * Stands in for a lock that was created but not yet written, or cut short by a crash. It expires
 * a minute after the file was last touched, so a lock being written this instant is never broken.
 */
async function unreadableLock(path: string): Promise<LockInfo | null> {
  const file = await ifExists(stat(path));
  if (!file) return null;
  return {
    key: '',
    token: `unreadable:${file.mtimeMs}`,
    pid: -1,
    host: '',
    acquiredAt: file.mtime.toISOString(),
    expiresAt: new Date(file.mtimeMs + BREAKER_STALE_MS).toISOString(),
  };
}
