import { readdir, readFile, stat } from 'node:fs/promises';
import { join } from 'node:path';
import { describe, expect, it } from 'bun:test';

const JOURNAL = join(import.meta.dir, '..', 'journal');
const ENTRY_NAME = /^\d{4}-\d{2}-\d{2}-[a-z0-9-]+\.md$/;
const PICTURE_NAME = /^\d{4}-\d{2}-\d{2}-[a-z0-9-]+\.jpg$/;
const MAX_PICTURES_PER_ENTRY = 3;
const MAX_PICTURE_BYTES = 250 * 1024;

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
    }
  });

  it('gives every picture alt text', async () => {
    for (const name of entries) {
      const text = await readFile(join(JOURNAL, name), 'utf8');
      expect([...text.matchAll(/!\[\s*\]\(/g)].length, name).toBe(0);
    }
  });
});
