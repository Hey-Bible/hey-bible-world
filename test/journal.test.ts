import { readdir, readFile, stat } from 'node:fs/promises';
import { join } from 'node:path';
import { describe, expect, it } from 'bun:test';

const JOURNAL = join(import.meta.dir, '..', 'journal');
const ENTRY_NAME = /^\d{4}-\d{2}-\d{2}-[a-z0-9-]+\.md$/;
const PICTURE_NAME = /^\d{4}-\d{2}-\d{2}-[a-z0-9-]+\.jpg$/;
const MAX_PICTURES_PER_ENTRY = 3;
const MAX_PICTURE_BYTES = 250 * 1024;
const MAX_PICTURE_WIDTH = 1600;
const SECTION_ORDER = ['Asked', 'Built', 'Went wrong', 'Decided', 'Cost', 'Next'];

/** The pixel width in a JPEG's first start-of-frame marker, or undefined if `data` is not a JPEG. */
function jpegWidth(data: Uint8Array): number | undefined {
  if (data[0] !== 0xff || data[1] !== 0xd8) return undefined;
  let at = 2;
  while (at + 9 < data.length) {
    if (data[at] !== 0xff) return undefined;
    const marker = data[at + 1] ?? 0;
    if (marker === 0xff) {
      at += 1;
      continue;
    }
    const length = ((data[at + 2] ?? 0) << 8) | (data[at + 3] ?? 0);
    // SOF0–SOF15, leaving out DHT (C4), JPG (C8) and DAC (CC).
    if (marker >= 0xc0 && marker <= 0xcf && marker !== 0xc4 && marker !== 0xc8 && marker !== 0xcc) {
      return ((data[at + 7] ?? 0) << 8) | (data[at + 8] ?? 0);
    }
    at += 2 + length;
  }
  return undefined;
}

/** The targets of every Markdown link or image in `text` that points inside the journal folder. */
function localTargets(text: string, images: boolean): string[] {
  const pattern = images ? /!\[[^\]]*\]\(([^)\s]+)\)/g : /(?<!!)\[[^\]]*\]\(([^)\s]+)\)/g;
  return [...text.matchAll(pattern)]
    .map((match) => match[1] ?? '')
    .filter((target) => target !== '' && !/^[a-z]+:/.test(target) && !target.startsWith('../') && !target.startsWith('#'));
}

const files = await readdir(JOURNAL);
const entries = files.filter((name) => name.endsWith('.md') && name !== 'README.md').sort();
const pictures = (await readdir(join(JOURNAL, 'media'))).sort();
const index = await readFile(join(JOURNAL, 'README.md'), 'utf8');

describe('journal', () => {
  it('names every entry by its date', () => {
    expect(entries.filter((name) => !ENTRY_NAME.test(name))).toEqual([]);
  });

  it('lists every entry in the README table, once, in date order', () => {
    const listed = localTargets(index, false).filter((target) => target.endsWith('.md'));
    expect([...listed].sort()).toEqual(entries);
    expect(listed.map((name) => name.slice(0, 10))).toEqual(listed.map((name) => name.slice(0, 10)).sort());
  });

  it('starts every entry with a title and has no link to a missing entry', async () => {
    for (const name of entries) {
      const text = await readFile(join(JOURNAL, name), 'utf8');
      expect(text.startsWith('# '), name).toBe(true);
      const missing = localTargets(text, false).filter((target) => !files.includes(target.replace(/#.*$/, '')));
      expect(missing, name).toEqual([]);
    }
  });

  it('keeps pictures few, small and JPEG, and uses every one', async () => {
    expect(pictures.filter((name) => !PICTURE_NAME.test(name))).toEqual([]);
    const used = new Set<string>();
    for (const name of entries) {
      const shown = localTargets(await readFile(join(JOURNAL, name), 'utf8'), true);
      expect(shown.length, name).toBeLessThanOrEqual(MAX_PICTURES_PER_ENTRY);
      for (const target of shown) {
        expect(target.startsWith('media/'), `${name}: ${target}`).toBe(true);
        used.add(target.slice('media/'.length));
      }
    }
    expect([...used].sort()).toEqual(pictures);
    for (const name of pictures) {
      const { size } = await stat(join(JOURNAL, 'media', name));
      expect(size, name).toBeLessThanOrEqual(MAX_PICTURE_BYTES);
      const width = jpegWidth(await readFile(join(JOURNAL, 'media', name)));
      expect(width, name).toBeDefined();
      expect(width ?? Infinity, name).toBeLessThanOrEqual(MAX_PICTURE_WIDTH);
    }
  });

  it('keeps the sections of every entry in the README order', async () => {
    for (const name of entries) {
      const text = await readFile(join(JOURNAL, name), 'utf8');
      const headings = [...text.matchAll(/^## (.+)$/gm)].map((match) => match[1]?.trim() ?? '');
      expect(headings.filter((heading) => !SECTION_ORDER.includes(heading)), name).toEqual([]);
      expect(headings, name).toEqual(SECTION_ORDER.filter((section) => headings.includes(section)));
    }
  });

  it('gives every picture alt text', async () => {
    for (const name of entries) {
      const text = await readFile(join(JOURNAL, name), 'utf8');
      expect([...text.matchAll(/!\[\s*\]\(/g)].length, name).toBe(0);
    }
  });
});
