import { createHash } from 'node:crypto';
import { createReadStream } from 'node:fs';
import { mkdir, rename, rm, stat, writeFile } from 'node:fs/promises';
import { dirname, join } from 'node:path';
import { ifExists } from '../files.js';
import { cachePath, importedSources, type Registry, type Source, type SourceFile } from './registry.js';

export interface FetchOptions {
  /** Only these source ids. Default: every imported source. */
  only?: string[];
  /** Attempts per file for transient failures (network errors, 429 and 5xx). Default 4. */
  attempts?: number;
  /** Base delay for exponential backoff, in ms. Default 1000. */
  backoffMs?: number;
  log?: (line: string) => void;
  fetchImpl?: typeof fetch;
}

export interface FetchReport {
  downloaded: string[];
  cached: string[];
}

export async function sha256File(path: string): Promise<string> {
  const hash = createHash('sha256');
  for await (const chunk of createReadStream(path)) hash.update(chunk as Buffer);
  return hash.digest('hex');
}

async function isCached(path: string, file: SourceFile): Promise<boolean> {
  const info = await ifExists(stat(path));
  return info?.size === file.bytes && (await sha256File(path)) === file.sha256;
}

class TransientError extends Error {}

const sleep = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

async function download(url: string, fetchImpl: typeof fetch): Promise<Buffer> {
  let response: Response;
  try {
    response = await fetchImpl(url, { headers: { 'user-agent': 'hey-bible-world-sources' } });
  } catch (error) {
    throw new TransientError(`network error: ${(error as Error).message}`);
  }
  if (response.status === 429 || response.status >= 500) {
    throw new TransientError(`HTTP ${response.status}`);
  }
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  return Buffer.from(await response.arrayBuffer());
}

/**
 * Downloads every pinned file of the imported sources into sources/cache/, or of the `only` ones.
 * Optional sources are left out unless `only` names them. Skips files already there with the right hash. A file whose hash does not match the registry is an
 * error: the source changed, and someone has to look at what changed before re-pinning it.
 */
export async function fetchSources(root: string, registry: Registry, options: FetchOptions = {}): Promise<FetchReport> {
  const { attempts = 4, backoffMs = 1000, log = () => {}, fetchImpl = fetch } = options;
  const sources = importedSources(registry).filter((s) => (options.only ? options.only.includes(s.id) : !s.optional));
  if (options.only) {
    const known = new Set(sources.map((s) => s.id));
    const missing = options.only.filter((id) => !known.has(id));
    if (missing.length > 0) throw new Error(`Not imported sources in the registry: ${missing.join(', ')}`);
  }
  const report: FetchReport = { downloaded: [], cached: [] };

  for (const source of sources) {
    for (const file of source.files ?? []) {
      const relative = cachePath(source, file);
      const full = join(root, relative);
      if (await isCached(full, file)) {
        report.cached.push(relative);
        continue;
      }
      log(`Downloading ${source.id}/${file.name} (${(file.bytes / 1e6).toFixed(1)} MB)`);
      const body = await downloadWithRetry(source, file, { attempts, backoffMs, log, fetchImpl });
      const actual = createHash('sha256').update(body).digest('hex');
      if (actual !== file.sha256 || body.length !== file.bytes) {
        throw new Error(
          `${source.id}/${file.name}: the download does not match the registry ` +
            `(expected ${file.sha256}, ${file.bytes} bytes; got ${actual}, ${body.length} bytes). ` +
            'The source has changed. Review the change, then update the pin in sources/registry.yaml.',
        );
      }
      await mkdir(dirname(full), { recursive: true });
      const partial = `${full}.partial`;
      await writeFile(partial, body);
      await rename(partial, full);
      report.downloaded.push(relative);
    }
  }
  return report;
}

async function downloadWithRetry(
  source: Source,
  file: SourceFile,
  { attempts, backoffMs, log, fetchImpl }: Required<Pick<FetchOptions, 'attempts' | 'backoffMs' | 'log' | 'fetchImpl'>>,
): Promise<Buffer> {
  for (let attempt = 1; ; attempt++) {
    try {
      return await download(file.url, fetchImpl);
    } catch (error) {
      if (!(error instanceof TransientError) || attempt >= attempts) {
        throw new Error(`${source.id}/${file.name}: download failed after ${attempt} attempt(s): ${(error as Error).message}`);
      }
      const delay = backoffMs * 2 ** (attempt - 1);
      log(`  ${(error as Error).message}; retrying in ${delay} ms (attempt ${attempt + 1} of ${attempts})`);
      await sleep(delay);
    }
  }
}

/** Removes the cache for the given sources (or all of it). */
export async function clearCache(root: string, ids?: string[]): Promise<void> {
  if (!ids) return rm(join(root, 'sources', 'cache'), { recursive: true, force: true });
  for (const id of ids) await rm(join(root, 'sources', 'cache', id), { recursive: true, force: true });
}
