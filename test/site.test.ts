import { mkdtemp, readdir, readFile, rm, stat } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { afterAll, describe, expect, it } from 'bun:test';
import { ifExists } from '../src/files.js';
import { buildSite, loadEntries, parseEntry, parseProgress, REPO_URL, siteTarget } from '../src/site/build.js';

const ROOT = join(import.meta.dir, '..');
const out = await mkdtemp(join(tmpdir(), 'hey-bible-world-site-'));
const pages = await buildSite({ root: ROOT, out, siteUrl: 'https://example.test/world' });
const entries = await loadEntries(ROOT);
const html = new Map(await Promise.all(pages.map(async (path) => [path, await readFile(join(out, path), 'utf8')] as const)));
const home = html.get('index.html') ?? '';

afterAll(async () => {
  await rm(out, { recursive: true });
});

/** Every `href` and `src` in a page that points inside the site, as a path from the site root. */
function localTargets(path: string, text: string): string[] {
  return [...text.matchAll(/\b(?:href|src)="([^"]+)"/g)]
    .map((match) => match[1] ?? '')
    .filter((target) => !/^[a-z][a-z0-9+.-]*:/i.test(target) && !target.startsWith('#'))
    .map((target) => join(dirname(path), target.replace(/#.*$/, '')));
}

describe('siteTarget', () => {
  it('leaves addresses and anchors alone', () => {
    expect(siteTarget('https://automate.it.com/app/x')).toBe('https://automate.it.com/app/x');
    expect(siteTarget('mailto:someone@example.test')).toBe('mailto:someone@example.test');
    expect(siteTarget('#cost')).toBe('#cost');
  });

  it('turns a neighboring entry into its page and keeps the anchor', () => {
    expect(siteTarget('2026-12-13-data-foundation.md')).toBe('2026-12-13-data-foundation.html');
    expect(siteTarget('2026-12-13-data-foundation.md#cost')).toBe('2026-12-13-data-foundation.html#cost');
  });

  it('sends a link to the journal index to the list on the home page', () => {
    expect(siteTarget('README.md')).toBe('../#journal');
  });

  it('sends a link to a section of the journal index to the repository, which is where that section is shown', () => {
    expect(siteTarget('README.md#writing-an-entry')).toBe(`${REPO_URL}/blob/main/journal/README.md#writing-an-entry`);
  });

  it('sends a link that leaves the journal folder to the repository', () => {
    expect(siteTarget('../docs/unreal.md')).toBe(`${REPO_URL}/blob/main/docs/unreal.md`);
    expect(siteTarget('../MANIFESTO.md#principles')).toBe(`${REPO_URL}/blob/main/MANIFESTO.md#principles`);
  });

  it('keeps a picture where it is', () => {
    expect(siteTarget('media/2026-12-28-journey-map.jpg')).toBe('media/2026-12-28-journey-map.jpg');
  });
});

describe('parseEntry', () => {
  const entry = parseEntry(
    '2026-12-30-magi.md',
    '# The wise men & the star\n\n2026-12-30 · [pull request 40](https://example.test/40)\n\n## Asked\n\n- a list comes first\n\nBuild the *visit* of the wise men.\n\n![Three riders under a star](media/2026-12-30-magi.jpg)\n\nSee [the birth](2026-12-28-birth-scene.md) and [the docs](../docs/unreal.md).\n',
  );

  it('reads the date and the title', () => {
    expect(entry).toMatchObject({ slug: '2026-12-30-magi', date: '2026-12-30', title: 'The wise men & the star' });
  });

  it('takes the first paragraph of the first section as the summary, as plain text', () => {
    expect(entry.summary).toBe('Build the visit of the wise men.');
  });

  it('finds the first picture', () => {
    expect(entry.picture).toEqual({ alt: 'Three riders under a star', src: 'media/2026-12-30-magi.jpg' });
  });

  it('points links at the site and the repository', () => {
    expect(entry.html).toContain('href="2026-12-28-birth-scene.html"');
    expect(entry.html).toContain(`href="${REPO_URL}/blob/main/docs/unreal.md"`);
    expect(entry.html).toContain('href="https://example.test/40"');
  });

  it('refuses a file with no title', () => {
    expect(() => parseEntry('2026-12-30-magi.md', 'No title here\n')).toThrow('journal/2026-12-30-magi.md must start with a "# Title" line.');
  });
});

describe('parseProgress', () => {
  const part = (extra: string) => `milestone: The Nativity\nnow: Faces\nparts:\n  - name: Data\n    goal: All of it\n    note: Half of it\n${extra}`;

  it('reads a part and its entry', () => {
    const progress = parseProgress(part('    status: in-progress\n    entry: 2026-12-13-data\n'), ['2026-12-13-data']);
    expect(progress.parts).toEqual([{ name: 'Data', goal: 'All of it', note: 'Half of it', status: 'in-progress', entry: '2026-12-13-data' }]);
  });

  it('refuses a status the site cannot draw', () => {
    expect(() => parseProgress(part('    status: nearly\n'), [])).toThrow('site/progress.yaml is not valid');
  });

  it('refuses a key it does not know', () => {
    expect(() => parseProgress(part('    status: done\n    percent: 80\n'), [])).toThrow('site/progress.yaml is not valid');
  });

  it('refuses an entry that does not exist', () => {
    expect(() => parseProgress(part('    status: done\n    entry: 2026-01-01-nothing\n'), ['2026-12-13-data'])).toThrow(
      'site/progress.yaml names journal entries that do not exist: 2026-01-01-nothing.',
    );
  });
});

describe('the built site', () => {
  it('has a home page and one page for every journal entry', () => {
    expect(pages).toEqual(['index.html', ...entries.map((entry) => `journal/${entry.slug}.html`)]);
  });

  it('has no link or picture that points at a missing file', async () => {
    const broken: string[] = [];
    for (const [path, text] of html) {
      for (const target of localTargets(path, text)) {
        const found = await ifExists(stat(join(out, target)));
        if (found === undefined) broken.push(`${path} -> ${target}`);
      }
    }
    expect(broken).toEqual([]);
  });

  it('has no link to a section that its page does not have', () => {
    const broken: string[] = [];
    for (const [path, text] of html) {
      for (const [, target = ''] of text.matchAll(/\bhref="([^":]*#[^"]+)"/g)) {
        const hash = target.indexOf('#');
        const file = target.slice(0, hash);
        const linked = file === '' ? path : join(dirname(path), file).replace(/^\.?\/?$/, 'index.html');
        if (!html.get(linked)?.includes(` id="${target.slice(hash + 1)}"`)) broken.push(`${path} -> ${target}`);
      }
    }
    expect(broken).toEqual([]);
  });

  it('links no Markdown file inside the site', () => {
    const markdownLinks = [...html].flatMap(([path, text]) => localTargets(path, text).filter((target) => target.endsWith('.md')).map((target) => `${path} -> ${target}`));
    expect(markdownLinks).toEqual([]);
  });

  it('copies every journal picture', async () => {
    expect((await readdir(join(out, 'journal', 'media'))).sort()).toEqual((await readdir(join(ROOT, 'journal', 'media'))).sort());
  });

  it('gives every picture alt text', () => {
    const bare = [...html].flatMap(([path, text]) => [...text.matchAll(/<img [^>]*>/g)].filter((match) => !/ alt="[^"]+"/.test(match[0])).map(() => path));
    expect(bare).toEqual([]);
  });

  it('lists the journal newest first', () => {
    const order = [...home.matchAll(/<h3><a href="journal\/([^"]+)\.html">/g)].map((match) => match[1]);
    expect(order).toEqual(entries.map((entry) => entry.slug).reverse());
  });

  it('shows the progress in site/progress.yaml', async () => {
    const progress = parseProgress(await readFile(join(ROOT, 'site', 'progress.yaml'), 'utf8'), entries.map((entry) => entry.slug));
    const done = progress.parts.filter((part) => part.status === 'done').length;
    expect(home).toContain(`aria-label="${done} of ${progress.parts.length} parts done"`);
    for (const part of progress.parts) expect(home).toContain(`<h3>${part.name}</h3><span class="pill ${part.status}">`);
  });

  it('counts the people, places and events from the data', async () => {
    for (const kind of ['people', 'places', 'events']) {
      const count = (await readdir(join(ROOT, 'data', kind))).filter((name) => name.endsWith('.yaml')).length;
      expect(home).toContain(`<li><b>${count}</b> ${kind}</li>`);
    }
    expect(home).toContain(`<li><b>${entries.length}</b> journal entries</li>`);
  });

  it('gives each page a sharing preview at the address it was built for', () => {
    expect(home).toContain('<meta property="og:url" content="https://example.test/world/">');
    const birth = html.get('journal/2026-12-28-birth-scene.html') ?? '';
    expect(birth).toContain('<link rel="canonical" href="https://example.test/world/journal/2026-12-28-birth-scene.html">');
    expect(birth).toContain('<meta property="og:image" content="https://example.test/world/journal/media/2026-12-28-birth-manger.jpg">');
  });
});
