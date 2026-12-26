import { mkdir, readdir, writeFile } from 'node:fs/promises';
import { hostname } from 'node:os';
import { join } from 'node:path';
import { describe, expect, it } from 'bun:test';
import { LockDir, lockFileName, type LockInfo } from '../../src/runner/locks.js';
import { tempDir } from './fakes.js';

const HOUR = 3_600_000;

async function lockDir(options: { now?: () => number; isAlive?: (pid: number) => boolean } = {}) {
  return new LockDir(join(await tempDir(), 'locks'), { ttlMs: HOUR, ...options });
}

async function plantLock(dir: string, info: Partial<LockInfo> & { key: string }) {
  await mkdir(dir, { recursive: true });
  const full: LockInfo = {
    token: 'old-token',
    pid: 999_999,
    host: hostname(),
    acquiredAt: new Date(0).toISOString(),
    expiresAt: new Date(Date.now() + HOUR).toISOString(),
    ...info,
  };
  await writeFile(join(dir, lockFileName(info.key)), JSON.stringify(full));
}

describe('LockDir', () => {
  it('gives a lock to one caller at a time and frees it on release', async () => {
    const locks = await lockDir();
    const first = await locks.acquire('agent/issue-12');
    expect(first).not.toBeNull();
    expect(await locks.acquire('agent/issue-12')).toBeNull();
    expect(await locks.acquire('agent/issue-13')).not.toBeNull();
    await first!.release();
    expect(await locks.acquire('agent/issue-12')).not.toBeNull();
  });

  it('never gives the same lock to two concurrent callers', async () => {
    const locks = await lockDir();
    const results = await Promise.all(Array.from({ length: 25 }, () => locks.acquire('research:person.mary')));
    expect(results.filter(Boolean)).toHaveLength(1);
  });

  it('breaks a lock that has expired', async () => {
    let now = Date.now();
    const locks = await lockDir({ now: () => now });
    expect(await locks.acquire('k')).not.toBeNull();
    now += HOUR - 1;
    expect(await locks.acquire('k')).toBeNull();
    now += 2;
    const taken = await locks.acquire('k');
    expect(taken).not.toBeNull();
    expect((await locks.read('k'))?.token).toBe(taken!.info.token);
  });

  it('breaks a lock whose process on this host has died, before it expires', async () => {
    const locks = await lockDir({ isAlive: (pid) => pid !== 999_999 });
    await plantLock(locks.dir, { key: 'k', pid: 999_999 });
    expect(await locks.acquire('k')).not.toBeNull();
  });

  it('keeps a lock from another host until it expires, since its pid cannot be checked', async () => {
    const locks = await lockDir({ isAlive: () => false });
    await plantLock(locks.dir, { key: 'k', host: 'some-other-mac' });
    expect(await locks.acquire('k')).toBeNull();
  });

  it('gives a stale lock to exactly one of many concurrent callers', async () => {
    const locks = await lockDir({ isAlive: (pid) => pid === process.pid });
    await plantLock(locks.dir, { key: 'k', pid: 999_999 });
    const results = await Promise.all(Array.from({ length: 25 }, () => locks.acquire('k')));
    const winners = results.filter(Boolean);
    expect(winners).toHaveLength(1);
    expect((await locks.read('k'))?.token).toBe(winners[0]!.info.token);
  });

  it('lists live locks and clears stale ones', async () => {
    const locks = await lockDir({ isAlive: (pid) => pid === process.pid });
    await locks.acquire('live');
    await plantLock(locks.dir, { key: 'dead', pid: 999_999 });
    expect((await locks.active()).map((l) => l.key)).toEqual(['live']);
    expect(await readdir(locks.dir)).toEqual([lockFileName('live')]);
  });

  it('leaves a lock that is still being written alone, and breaks it once it is old', async () => {
    let now = Date.now();
    const locks = await lockDir({ now: () => now });
    await mkdir(locks.dir, { recursive: true });
    await writeFile(join(locks.dir, lockFileName('k')), '{"key":');
    expect(await locks.acquire('k')).toBeNull();
    now += 2 * 60_000;
    expect(await locks.acquire('k')).not.toBeNull();
  });

  it('fails rather than reporting no runs in progress when the lock folder cannot be read', async () => {
    const locks = await lockDir();
    await writeFile(locks.dir, 'a file, not a folder');
    await expect(locks.active()).rejects.toThrow('ENOTDIR');
  });

  it('hands a lock to another process, which adopts it by token', async () => {
    const locks = await lockDir({ isAlive: () => true });
    const lock = (await locks.acquire('k'))!;
    await lock.handOff(4242, 'run-1 issue:12');
    expect(await locks.read('k')).toMatchObject({ pid: 4242, note: 'run-1 issue:12' });
    expect(await locks.adopt('k', 'wrong-token')).toBeNull();
    const adopted = (await locks.adopt('k', lock.info.token))!;
    await adopted.release();
    expect(await locks.read('k')).toBeNull();
  });

  it('does not release a lock that someone else now holds', async () => {
    let now = Date.now();
    const locks = await lockDir({ now: () => now });
    const old = (await locks.acquire('k'))!;
    now += 2 * HOUR;
    const fresh = (await locks.acquire('k'))!;
    await old.release();
    expect((await locks.read('k'))?.token).toBe(fresh.info.token);
  });
});
