import { createHash } from 'node:crypto';
import { createReadStream } from 'node:fs';
import { mkdir, readFile, rename, writeFile } from 'node:fs/promises';
import { dirname, join } from 'node:path';
import { createInterface } from 'node:readline';
import { ifExists } from '../files.js';
import { cachePath, type Registry } from '../sources/registry.js';
import { type Passage, type VerseRef, verseKey } from './refs.js';

/**
 * Every verse in the Hebrew and Greek texts (English verse numbering), with the Strong's
 * numbers of its words. Built from STEPBible's TAHOT and TAGNT.
 */
export interface BibleIndex {
  /** "Luk.2.4" → Strong's numbers in the verse, normalized ("G965", "G2501G"). */
  verses: Map<string, Set<string>>;
  /** "Luk" → verse count per chapter (index 0 is chapter 1). */
  chapters: Map<string, number[]>;
}

export const BIBLE_SOURCES = ['stepbible-tagnt', 'stepbible-tahot'];

/**
 * Part of the derived index's cache key. Bump it whenever addLines or the stored JSON shape
 * changes, so a cached index built by older parsing code is not reused (CI caches sources/cache/).
 */
export const INDEX_FORMAT = 1;

/** The start of a word line in TAGNT and TAHOT: "Luk.2.4#01". */
export const VERSE_LINE = /^([1-3]?[A-Z][a-z]{1,2})\.(\d+)\.(\d+)(?:\([^)]*\))?#/;
const STRONGS = /([HG])0*(\d+)([A-Za-z]?)/g;

/** "G0965" → "G965", "H1035G" → "H1035G". */
export function normalizeStrongs(value: string): string {
  const match = /^([HG])0*(\d+)([A-Za-z]?)$/.exec(value);
  return match ? `${match[1]}${match[2]}${match[3] ?? ''}` : value;
}

/** True if a verse word tagged `tagged` counts as a mention of `wanted`. A bare number matches any suffix. */
export function strongsMatch(wanted: string, tagged: string): boolean {
  const w = normalizeStrongs(wanted);
  const t = normalizeStrongs(tagged);
  if (/[A-Za-z]$/.test(w)) return w.toUpperCase() === t.toUpperCase();
  return t.replace(/[A-Za-z]$/, '') === w;
}

/** Parses TAGNT/TAHOT lines into the index. The Strong's column is the 4th (Greek) or 5th (Hebrew). */
export function addLines(index: BibleIndex, lines: Iterable<string>, strongsColumn: number): void {
  for (const line of lines) {
    const match = VERSE_LINE.exec(line);
    if (!match) continue;
    const [, book, c, v] = match as unknown as [string, string, string, string];
    const key = `${book}.${c}.${v}`;
    let set = index.verses.get(key);
    if (!set) {
      set = new Set();
      index.verses.set(key, set);
      const counts = index.chapters.get(book) ?? [];
      const ci = Number(c) - 1;
      counts[ci] = Math.max(counts[ci] ?? 0, Number(v));
      index.chapters.set(book, counts);
    }
    const column = line.split('\t')[strongsColumn] ?? '';
    for (const m of column.matchAll(STRONGS)) set.add(`${m[1]}${m[2]}${m[3]}`);
  }
}

export function emptyIndex(): BibleIndex {
  return { verses: new Map(), chapters: new Map() };
}

async function readLines(path: string): Promise<string[]> {
  const lines: string[] = [];
  for await (const line of createInterface({ input: createReadStream(path, 'utf8'), crlfDelay: Infinity })) lines.push(line);
  return lines;
}

/** The index as saved by saveIndex, or undefined if it has not been saved yet or is damaged. */
async function readSavedIndex(path: string): Promise<BibleIndex | undefined> {
  const text = await ifExists(readFile(path, 'utf8'));
  if (text === undefined) return undefined;
  try {
    const raw = JSON.parse(text) as { verses: [string, string[]][]; chapters: [string, number[]][] };
    return { verses: new Map(raw.verses.map(([k, v]) => [k, new Set(v)])), chapters: new Map(raw.chapters) };
  } catch (error) {
    console.warn(`${path} is damaged and will be rebuilt: ${(error as Error).message}`);
    return undefined;
  }
}

/** Saves through a temporary file, so an interrupted run never leaves half an index behind. */
async function saveIndex(path: string, index: BibleIndex): Promise<void> {
  await mkdir(dirname(path), { recursive: true });
  const temporary = `${path}.${process.pid}.tmp`;
  await writeFile(temporary, JSON.stringify({ verses: [...index.verses].map(([k, v]) => [k, [...v]]), chapters: [...index.chapters] }));
  await rename(temporary, path);
}

/**
 * Loads the index from the cached STEPBible files, reusing a derived copy in
 * sources/cache/derived/ when the inputs have not changed.
 */
export async function loadBibleIndex(root: string, registry: Registry, { cacheDerived = true } = {}): Promise<BibleIndex> {
  const inputs = registry.sources
    .filter((s) => BIBLE_SOURCES.includes(s.id) && s.status === 'imported')
    .flatMap((s) => (s.files ?? []).map((f) => ({ source: s.id, path: join(root, cachePath(s, f)), sha: f.sha256 })));
  if (inputs.length === 0) throw new Error(`The registry has none of ${BIBLE_SOURCES.join(', ')}.`);

  const key = createHash('sha256').update([`v${INDEX_FORMAT}`, ...inputs.map((i) => i.sha)].join(',')).digest('hex').slice(0, 16);
  const derived = join(root, 'sources', 'cache', 'derived', `bible-index-${key}.json`);
  const saved = cacheDerived ? await readSavedIndex(derived) : undefined;
  if (saved) return saved;

  const index = emptyIndex();
  for (const input of inputs) {
    const lines = await ifExists(readLines(input.path));
    if (!lines) throw new Error(`${input.path} is missing. Run \`bun run sources:fetch\` first.`);
    addLines(index, lines, input.source === 'stepbible-tagnt' ? 3 : 4);
  }
  if (cacheDerived) await saveIndex(derived, index);
  return index;
}

/** Every verse in a passage, or an error naming the first verse that does not exist. */
export function expandPassage(index: BibleIndex, passage: Passage): VerseRef[] | string {
  const counts = index.chapters.get(passage.start.book);
  if (!counts) return `${passage.text}: the book is not in the index`;
  const verses: VerseRef[] = [];
  for (let c = passage.start.chapter; c <= passage.end.chapter; c++) {
    const max = counts[c - 1];
    if (!max) return `${passage.text}: chapter ${c} does not exist`;
    const from = c === passage.start.chapter ? passage.start.verse : 1;
    const to = c === passage.end.chapter ? passage.end.verse : max;
    for (let v = from; v <= to; v++) {
      const ref = { book: passage.start.book, chapter: c, verse: v };
      if (!index.verses.has(verseKey(ref))) return `${passage.text}: verse ${c}:${v} does not exist`;
      verses.push(ref);
    }
  }
  return verses;
}
