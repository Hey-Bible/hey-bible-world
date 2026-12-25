import { checkData } from '../check.js';
import { loadRegistry } from '../sources/registry.js';
import type { Entity } from '../types.js';
import { type BibleIndex, expandPassage, loadBibleIndex } from '../validate/bible.js';
import { parsePassage, verseKey, type VerseRef } from '../validate/refs.js';
import { SourceTexts } from '../validate/texts.js';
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

/** Resolves each piece of evidence to text the judge can read on its own. */
export async function describeEvidence(
  evidence: Evidence[],
  { bible, texts, verses }: { bible: BibleIndex; texts: SourceTexts; verses: Map<string, string> },
): Promise<string[]> {
  const out: string[] = [];
  for (const e of evidence) {
    if (e.type === 'scripture' && e.ref) {
      const passage = parsePassage(e.ref);
      const refs = typeof passage === 'string' ? passage : expandPassage(bible, passage);
      if (typeof refs === 'string') {
        out.push(`${e.ref}: (could not be resolved: ${refs})`);
        continue;
      }
      const lines = (list: VerseRef[]) => list.map((r) => `${r.chapter}:${r.verse} ${verses.get(verseKey(r)) ?? '(text unavailable)'}`).join('\n');
      const before = versesBefore(refs).filter((r) => verses.has(verseKey(r)));
      out.push(`${e.ref}\n${lines(refs)}${before.length > 0 ? `\n\nContext, the verses just before (not cited):\n${lines(before)}` : ''}`);
    } else if (e.type === 'source' && e.source) {
      const source = texts.source(e.source);
      const title = source ? `${source.title} (${source.publisher})` : e.source;
      const where = e.section ? `, section ${e.section}` : '';
      if (e.quote) {
        const context = await texts.excerpt(e.source, e.quote);
        out.push(`${title}${where}, quoted:\n"${e.quote}"\n\nSurrounding text:\n${context ?? '(the quote was not found in the source)'}`);
      }
      if (e.record) {
        const record = texts.supportsRecords(e.source) ? await texts.record(e.source, e.record) : undefined;
        out.push(`${title}, record "${e.record}":\n${record?.raw ?? '(record not found)'}`);
      }
    }
  }
  return out;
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

  const keys = new Set<string>();
  for (const { position } of work) {
    for (const e of position.evidence) {
      if (e.type !== 'scripture' || !e.ref) continue;
      const passage = parsePassage(e.ref);
      const refs = typeof passage === 'string' ? [] : expandPassage(bible, passage);
      if (typeof refs !== 'string') for (const r of [...versesBefore(refs), ...refs]) keys.add(verseKey(r));
    }
  }
  const verses = await verseTexts(root, registry, keys);

  const positions = await mapLimit(work, options.concurrency ?? 3, async ({ ref, entity, position }) => {
    const evidence = await describeEvidence(position.evidence, { bible, texts, verses });
    const judgement = await options.judge({ subject: entity.name, claim: position.claim, isView: isView(ref.where, position), evidence });
    return { ...ref, claim: position.claim, ...judgement };
  });
  return { positions, ok: positions.every((p) => p.verdict === 'SUPPORTS') };
}
