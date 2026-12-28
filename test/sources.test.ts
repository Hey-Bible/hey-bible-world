import { createHash } from 'node:crypto';
import { mkdir, mkdtemp, readFile, writeFile } from 'node:fs/promises';
import { createServer, type Server } from 'node:http';
import type { AddressInfo } from 'node:net';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { stringify } from 'yaml';
import { afterAll, beforeAll, describe, expect, it } from 'bun:test';
import { renderAttribution } from '../src/sources/attribution.js';
import { fetchSources } from '../src/sources/fetch.js';
import { loadRegistry, type Registry, type Source } from '../src/sources/registry.js';

const REPO_ROOT = fileURLToPath(new URL('..', import.meta.url));

async function rootWithRegistry(registry: unknown): Promise<string> {
  const root = await mkdtemp(join(tmpdir(), 'hbw-src-'));
  await mkdir(join(root, 'sources'));
  await writeFile(join(root, 'sources', 'registry.yaml'), stringify(registry));
  return root;
}

const sha = (text: string) => createHash('sha256').update(text).digest('hex');

function imported(overrides: Partial<Source> = {}): Source {
  return {
    id: 'sample',
    title: 'Sample',
    publisher: 'Someone',
    url: 'https://example.org/',
    status: 'imported',
    license: 'CC-BY-4.0',
    license_verified: 'README at commit abc123',
    attribution: 'Sample data, CC BY 4.0.',
    used_for: 'Testing.',
    files: [{ name: 'a.txt', url: 'https://example.org/a.txt', sha256: sha('hello'), bytes: 5 }],
    ...overrides,
  };
}

describe('the real registry', () => {
  it('is valid, and every imported source has a compatible license and pinned files', async () => {
    const registry = await loadRegistry(REPO_ROOT);
    const importedSources = registry.sources.filter((s) => s.status === 'imported');
    expect(importedSources.length).toBeGreaterThan(0);
    for (const source of importedSources) {
      expect(['CC0-1.0', 'CC-BY-4.0', 'CC-BY-SA-4.0', 'public-domain']).toContain(source.license);
      expect(source.files?.length).toBeGreaterThan(0);
    }
  });

  it('matches the committed ATTRIBUTION.md', async () => {
    const registry = await loadRegistry(REPO_ROOT);
    expect(await readFile(join(REPO_ROOT, 'ATTRIBUTION.md'), 'utf8')).toBe(renderAttribution(registry));
  });
});

describe('loadRegistry', () => {
  it('rejects an imported source with a NonCommercial license', async () => {
    const root = await rootWithRegistry({ sources: [imported({ license: 'CC-BY-NC-4.0' })] });
    await expect(loadRegistry(root)).rejects.toThrow('/sources/0/license: must be one of "CC0-1.0"');
  });

  it('requires a rejection reason, and no files, on a rejected source', async () => {
    const { attribution: _a, used_for: _u, ...base } = imported();
    const root = await rootWithRegistry({ sources: [{ ...base, status: 'rejected' }] });
    const error = await loadRegistry(root).catch((e: Error) => e.message);
    expect(error).toContain("must have required property 'rejected_reason'");
    expect(error).toContain('/sources/0: must NOT be valid');
  });

  it('requires where the license was verified', async () => {
    const { license_verified: _l, ...rest } = imported();
    const root = await rootWithRegistry({ sources: [rest] });
    await expect(loadRegistry(root)).rejects.toThrow("must have required property 'license_verified'");
  });

  it('rejects duplicate source ids and duplicate file names', async () => {
    const file = { name: 'a.txt', url: 'https://example.org/a.txt', sha256: sha('x'), bytes: 1 };
    const root = await rootWithRegistry({ sources: [imported(), imported({ files: [file, file] })] });
    const error = await loadRegistry(root).catch((e: Error) => e.message);
    expect(error).toContain('duplicate source id "sample"');
    expect(error).toContain('sample: duplicate file name "a.txt"');
  });
});

describe('fetchSources', () => {
  let server: Server;
  let base: string;
  const hits: Record<string, number> = {};
  let flakyFailuresLeft = 0;

  beforeAll(async () => {
    server = createServer((req, res) => {
      const path = req.url ?? '/';
      hits[path] = (hits[path] ?? 0) + 1;
      if (path === '/flaky.txt' && flakyFailuresLeft > 0) {
        flakyFailuresLeft--;
        res.writeHead(503).end();
      } else if (path === '/hello.txt' || path === '/flaky.txt') {
        res.writeHead(200).end('hello');
      } else if (path === '/changed.txt') {
        res.writeHead(200).end('hello, changed');
      } else {
        res.writeHead(404).end();
      }
    });
    await new Promise<void>((resolve) => server.listen(0, '127.0.0.1', resolve));
    base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
  });

  afterAll(() => new Promise<void>((resolve) => server.close(() => resolve())));

  const registryFor = (path: string, sourceOverrides: Partial<Source> = {}): Registry => ({
    sources: [imported({ files: [{ name: 'a.txt', url: `${base}${path}`, sha256: sha('hello'), bytes: 5 }], ...sourceOverrides })],
  });

  it('downloads a pinned file, then uses the cache on the next run', async () => {
    const root = await rootWithRegistry({ sources: [] });
    const registry = registryFor('/hello.txt');
    const first = await fetchSources(root, registry, { backoffMs: 1 });
    expect(first.downloaded).toEqual([join('sources', 'cache', 'sample', 'a.txt')]);
    expect(await readFile(join(root, 'sources', 'cache', 'sample', 'a.txt'), 'utf8')).toBe('hello');

    const before = hits['/hello.txt'];
    const second = await fetchSources(root, registry, { backoffMs: 1 });
    expect(second.cached).toHaveLength(1);
    expect(hits['/hello.txt']).toBe(before);
  });

  it('retries transient failures with backoff and reports each retry', async () => {
    const root = await rootWithRegistry({ sources: [] });
    flakyFailuresLeft = 2;
    const log: string[] = [];
    const report = await fetchSources(root, registryFor('/flaky.txt'), { backoffMs: 1, log: (l) => log.push(l) });
    expect(report.downloaded).toHaveLength(1);
    expect(log.filter((l) => l.includes('HTTP 503; retrying'))).toHaveLength(2);
  });

  it('gives up after the last attempt and says how many it made', async () => {
    const root = await rootWithRegistry({ sources: [] });
    flakyFailuresLeft = 10;
    await expect(fetchSources(root, registryFor('/flaky.txt'), { attempts: 3, backoffMs: 1 })).rejects.toThrow(
      'sample/a.txt: download failed after 3 attempt(s): HTTP 503',
    );
    flakyFailuresLeft = 0;
  });

  it('does not retry a 404', async () => {
    const root = await rootWithRegistry({ sources: [] });
    const before = hits['/missing.txt'] ?? 0;
    await expect(fetchSources(root, registryFor('/missing.txt'), { backoffMs: 1 })).rejects.toThrow('after 1 attempt(s): HTTP 404');
    expect(hits['/missing.txt']).toBe(before + 1);
  });

  it('refuses a file whose content no longer matches its pin, and does not cache it', async () => {
    const root = await rootWithRegistry({ sources: [] });
    await expect(fetchSources(root, registryFor('/changed.txt'), { backoffMs: 1 })).rejects.toThrow('The source has changed');
    await expect(readFile(join(root, 'sources', 'cache', 'sample', 'a.txt'))).rejects.toThrow();
  });

  it('fetches an optional source only when it is named', async () => {
    const root = await rootWithRegistry({ sources: [] });
    const registry = registryFor('/hello.txt', { optional: true });
    expect(await fetchSources(root, registry)).toEqual({ downloaded: [], cached: [] });
    const id = registry.sources[0]!.id;
    expect((await fetchSources(root, registry, { only: [id] })).downloaded).toHaveLength(1);
  });

  it('skips rejected sources, and rejects unknown ids in --only', async () => {
    const root = await rootWithRegistry({ sources: [] });
    const registry = registryFor('/hello.txt', { status: 'rejected' });
    expect(await fetchSources(root, registry)).toEqual({ downloaded: [], cached: [] });
    await expect(fetchSources(root, registryFor('/hello.txt'), { only: ['nope'] })).rejects.toThrow('Not imported sources in the registry: nope');
  });
});

describe('renderAttribution', () => {
  it('lists imported sources sorted by id, and leaves out rejected ones', () => {
    const text = renderAttribution({
      sources: [
        imported({ id: 'zeta', title: 'Zeta' }),
        imported({ id: 'alpha', title: 'Alpha', license: 'CC-BY-SA-4.0' }),
        { ...imported({ id: 'gone', title: 'Gone' }), status: 'rejected', rejected_reason: 'NC' },
      ],
    });
    expect(text.indexOf('## Alpha')).toBeLessThan(text.indexOf('## Zeta'));
    expect(text).toContain('- License: CC BY-SA 4.0');
    expect(text).not.toContain('Gone');
  });
});
