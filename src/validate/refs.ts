import { stepBook } from './books.js';

export interface VerseRef {
  book: string; // STEPBible abbreviation
  chapter: number;
  verse: number;
}

export interface Passage {
  text: string;
  start: VerseRef;
  end: VerseRef;
}

const PATTERN = /^(.+) (\d+):(\d+)(?:-(?:(\d+):)?(\d+))?$/;

/** Parses "Luke 2:4", "Luke 2:4-7" or "2 Samuel 12:24-13:1". Returns an error message instead of throwing. */
export function parsePassage(text: string): Passage | string {
  const match = PATTERN.exec(text);
  if (!match) return `"${text}" is not a passage reference like "Luke 2:4-7"`;
  const [, name, c1, v1, c2, v2] = match as unknown as [string, string, string, string, string | undefined, string | undefined];
  const book = stepBook(name);
  if (!book) return `"${name}" is not a book name we recognize (use the full English name, e.g. "Song of Solomon")`;
  const start = { book, chapter: Number(c1), verse: Number(v1) };
  const end = { book, chapter: c2 ? Number(c2) : start.chapter, verse: v2 ? Number(v2) : start.verse };
  if (end.chapter < start.chapter || (end.chapter === start.chapter && end.verse < start.verse)) {
    return `"${text}" ends before it starts`;
  }
  return { text, start, end };
}

export const verseKey = (ref: VerseRef): string => `${ref.book}.${ref.chapter}.${ref.verse}`;
