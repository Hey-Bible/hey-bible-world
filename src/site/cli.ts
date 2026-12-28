import { join } from 'node:path';
import { buildSite } from './build.js';

const root = process.cwd();

/** `bun run site:build [--url <address>]` writes the site to build/site. */
async function main(): Promise<void> {
  const flag = process.argv.indexOf('--url');
  const siteUrl = flag === -1 ? undefined : process.argv[flag + 1];
  if (flag !== -1 && !siteUrl) throw new Error('--url needs the address the site is served at.');

  const pages = await buildSite({ root, out: join(root, 'build', 'site'), ...(siteUrl ? { siteUrl } : {}) });
  console.log(`✓ Wrote ${pages.length} pages to build/site`);
}

main().catch((error: Error) => {
  console.error(`✗ ${error.message}`);
  process.exitCode = 1;
});
