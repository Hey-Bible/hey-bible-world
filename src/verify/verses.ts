import { createReadStream } from 'node:fs';
import { join } from 'node:path';
import { createInterface } from 'node:readline';
import { cachePath, type Registry } from '../sources/registry.js';
import { BIBLE_SOURCES } from '../validate/bible.js';

const LINE = /^([1-3]?[A-Z][a-z]{1,2})\.(\d+)\.(\d+)(?:\([^)]*\))?#/;

/**
 * The text of the given verses ("Luk.2.4"), word by word in the original language with
 * STEPBible's English glosses, e.g. "Ἰωσὴφ (Iōsēph) [Joseph]".
 */
export async function verseTexts(root: string, registry: Registry, keys: Set<string>): Promise<Map<string, string>> {
  const words = new Map<string, string[]>();
  if (keys.size === 0) return new Map();
  for (const source of registry.sources.filter((s) => BIBLE_SOURCES.includes(s.id) && s.status === 'imported')) {
    // TAGNT: original in column 1, gloss in column 2. TAHOT: original in 1, transliteration in 2, gloss in 3.
    const gloss = source.id === 'stepbible-tagnt' ? 2 : 3;
    for (const file of source.files ?? []) {
      const lines = createInterface({ input: createReadStream(join(root, cachePath(source, file)), 'utf8'), crlfDelay: Infinity });
      for await (const line of lines) {
        const match = LINE.exec(line);
        if (!match) continue;
        const key = `${match[1]}.${match[2]}.${match[3]}`;
        if (!keys.has(key)) continue;
        const columns = line.split('\t');
        const list = words.get(key) ?? [];
        list.push(`${columns[1] ?? ''} [${(columns[gloss] ?? '').trim()}]`);
        words.set(key, list);
      }
    }
  }
  return new Map([...words].map(([k, v]) => [k, v.join(' ')]));
}
