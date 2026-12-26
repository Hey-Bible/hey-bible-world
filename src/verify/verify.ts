import { checkData } from '../check.js';
import { loadRegistry } from '../sources/registry.js';
import type { Entity } from '../types.js';
import { type BibleIndex, loadBibleIndex } from '../validate/bible.js';
import { type VerseRef, verseKey } from '../validate/refs.js';
import { SourceTexts } from '../validate/texts.js';
import { findVerses } from '../validate/validate.js';
import { changedPositions, entityAt, type PositionRef } from './changes.js';
import type { Judge, Judgement } from './judge.js';
import { verseTexts } from './verses.js';

interface Evidence {
  type: 'scripture' | 'source';
  ref?: string;
  source?: string;
  section?: string;
  quote?: string;
  record?: string;
}

interface Position {
  claim: string;
  basis?: string;
  evidence: Evidence[];
}

export interface VerifiedPosition extends PositionRef, Judgement {
  claim: string;
}

export interface VerifyResult {
  positions: VerifiedPosition[];
  ok: boolean;
  /** Set when the run could not start, for example because the data is structurally invalid. */
  error?: string;
}

export interface VerifyOptions {
  judge: Judge;
  /** Compare with this git ref and verify only new or changed positions. */
  base?: string;
  /** Verify every position instead. */
  all?: boolean;
  concurrency?: number;
  cacheDerived?: boolean;
}

function findPosition(entity: Entity, where: string): Position | undefined {
  const [claimId, alt] = where.split('/alternative ');
  const claim = (entity.claims as (Position & { id: string; alternatives?: Position[] })[]).find((c) => c.id === claimId);
  if (!claim) return undefined;
  return alt ? claim.alternatives?.[Number(alt) - 1] : claim;
}

/**
 * Whether the data presents a position as a view: an alternative, or a main claim that is
 * labelled disputed or traditional. The judge asks if such a view is attested, not if it is settled.
 */
const isView = (where: string, position: Position) => where.includes('/alternative ') || position.basis === 'divided' || position.basis === 'tradition';

/** How many verses before a passage are sent, so the judge can tell who "he" or "they" are. */
const CONTEXT_VERSES = 10;

/** The verses of the same chapter that lead up to a passage. */
function versesBefore(refs: VerseRef[]): VerseRef[] {
  const first = refs[0];
  if (!first) return [];
  const from = Math.max(1, first.verse - CONTEXT_VERSES);
  return Array.from({ length: Math.max(0, first.verse - from) }, (_, i) => ({ ...first, verse: from + i }));
}

interface EvidenceContext {
  bible: BibleIndex;
  texts: SourceTexts;
  verses: Map<string, string>;
}

/** A passage as text, with the verses before it marked as context. */
function describePassage(ref: string, { bible, verses }: EvidenceContext): string {
  const cited = findVerses(bible, ref);
  if (typeof cited === 'string') return `${ref}: (could not be resolved: ${cited})`;
  const lines = (list: VerseRef[]) => list.map((r) => `${r.chapter}:${r.verse} ${verses.get(verseKey(r)) ?? '(text unavailable)'}`).join('\n');
  const before = versesBefore(cited).filter((r) => verses.has(verseKey(r)));
  if (before.length === 0) return `${ref}\n${lines(cited)}`;
  return `${ref}\n${lines(cited)}\n\nContext, the verses just before (not cited):\n${lines(before)}`;
}

/** The quote and the record that a source citation names, as text. */
async function describeSource(sourceId: string, { section, quote, record }: Evidence, { texts }: EvidenceContext): Promise<string[]> {
  const source = texts.source(sourceId);
  const title = source ? `${source.title} (${source.publisher})` : sourceId;
  const out: string[] = [];
  if (quote) {
    const context = await texts.excerpt(sourceId, quote);
    out.push(`${title}${section ? `, section ${section}` : ''}, quoted:\n"${quote}"\n\nSurrounding text:\n${context ?? '(the quote was not found in the source)'}`);
  }
  if (record) {
    const found = await texts.record(sourceId, record);
    out.push(`${title}, record "${record}":\n${found?.text ?? '(record not found)'}`);
  }
  return out;
}

/** Resolves each piece of evidence to text the judge can read on its own. */
async function describeEvidence(evidence: Evidence[], context: EvidenceContext): Promise<string[]> {
  const out: string[] = [];
  for (const e of evidence) {
    if (e.ref) out.push(describePassage(e.ref, context));
    if (e.source) out.push(...(await describeSource(e.source, e, context)));
  }
  return out;
}

/** The keys of every verse the judge will be shown: the cited ones and those leading up to them. */
function versesToLoad(positions: Position[], bible: BibleIndex): Set<string> {
  const keys = new Set<string>();
  for (const { ref } of positions.flatMap((p) => p.evidence)) {
    if (!ref) continue;
    const cited = findVerses(bible, ref);
    if (typeof cited === 'string') continue; // describePassage tells the judge
    for (const verse of [...versesBefore(cited), ...cited]) keys.add(verseKey(verse));
  }
  return keys;
}

async function mapLimit<T, R>(items: T[], limit: number, fn: (item: T) => Promise<R>): Promise<R[]> {
  const results: R[] = new Array(items.length);
  let next = 0;
  await Promise.all(
    Array.from({ length: Math.min(limit, items.length) }, async () => {
      while (next < items.length) {
        const i = next++;
        results[i] = await fn(items[i] as T);
      }
    }),
  );
  return results;
}

/** Sends each new or changed position, with the text of its evidence, to the judge. */
export async function verify(root: string, options: VerifyOptions): Promise<VerifyResult> {
  const { entities, problems } = await checkData(root);
  if (problems.length > 0) {
    return { positions: [], ok: false, error: 'The data has structural problems. Fix the validate check first.' };
  }

  const targets: PositionRef[] = [];
  for (const { file, entity } of entities.values()) {
    const base = !options.all && options.base ? entityAt(root, options.base, file.path) : undefined;
    targets.push(...changedPositions(base, entity));
  }
  if (targets.length === 0) return { positions: [], ok: true };

  const registry = await loadRegistry(root);
  const bible = await loadBibleIndex(root, registry, { cacheDerived: options.cacheDerived ?? true });
  const texts = new SourceTexts(root, registry);

  const work = targets.flatMap((ref) => {
    const entity = entities.get(ref.entity)?.entity;
    const position = entity ? findPosition(entity, ref.where) : undefined;
    return entity && position ? [{ ref, entity, position }] : [];
  });

  const verses = await verseTexts(root, registry, versesToLoad(work.map((w) => w.position), bible));

  const positions = await mapLimit(work, options.concurrency ?? 3, async ({ ref, entity, position }) => {
    const evidence = await describeEvidence(position.evidence, { bible, texts, verses });
    const judgement = await options.judge({ subject: entity.name, claim: position.claim, isView: isView(ref.where, position), evidence });
    return { ...ref, claim: position.claim, ...judgement };
  });
  return { positions, ok: positions.every((p) => p.verdict === 'SUPPORTS') };
}
