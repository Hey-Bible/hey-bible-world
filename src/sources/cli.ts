import { readFile, writeFile } from 'node:fs/promises';
import { join } from 'node:path';
import { ifExists } from '../files.js';
import { ATTRIBUTION_PATH, renderAttribution } from './attribution.js';
import { fetchSources } from './fetch.js';
import { loadRegistry } from './registry.js';

const root = process.cwd();
const [command, ...args] = process.argv.slice(2);

async function main(): Promise<number> {
  const registry = await loadRegistry(root);

  if (command === 'fetch') {
    const only = args.filter((a) => !a.startsWith('-'));
    const report = await fetchSources(root, registry, {
      only: only.length > 0 ? only : undefined,
      log: (line) => console.log(line),
    });
    console.log(`✓ ${report.downloaded.length} downloaded, ${report.cached.length} already cached.`);
    return 0;
  }

  if (command === 'attribution') {
    const expected = renderAttribution(registry);
    const path = join(root, ATTRIBUTION_PATH);
    if (args.includes('--check')) {
      const actual = await ifExists(readFile(path, 'utf8'));
      if (actual !== expected) {
        console.error(`✗ ${ATTRIBUTION_PATH} is out of date. Run \`bun run sources:attribution\` and commit the result.`);
        return 1;
      }
      console.log(`✓ ${ATTRIBUTION_PATH} matches the registry.`);
      return 0;
    }
    await writeFile(path, expected);
    console.log(`Wrote ${ATTRIBUTION_PATH}`);
    return 0;
  }

  if (command === 'check') {
    const imported = registry.sources.filter((s) => s.status === 'imported').length;
    console.log(`✓ ${registry.sources.length} sources in the registry (${imported} imported).`);
    return 0;
  }

  console.error('Usage: bun src/sources/cli.ts <check|fetch [source-id...]|attribution [--check]>');
  return 2;
}

main().then(
  (code) => {
    process.exitCode = code;
  },
  (error: Error) => {
    console.error(`✗ ${error.message}`);
    process.exitCode = 1;
  },
);
