import { type BibleIndex, expandPassage, strongsMatch } from './bible.js';
import { parsePassage, type VerseRef, verseKey } from './refs.js';
import { assess, type Basis, type Confidence } from './rubric.js';
import type { SourceTexts } from './texts.js';
import type { Entity } from '../types.js';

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
  basis: Basis;
  evidence: Evidence[];
  location?: { lat: number; lon: number };
  time?: { from: number; to: number };
}

interface Claim extends Position {
  id: string;
  alternatives?: Position[];
}

export interface Finding {
  entity: string;
  /** "claim-id", "claim-id/alternative 1", or undefined for the entity as a whole. */
  where?: string;
  message: string;
}

export interface AssessedClaim {
  entity: string;
  claim: string;
  text: string;
  confidence: Confidence;
  alternatives: { text: string; confidence: Confidence }[];
}

export interface ValidationResult {
  errors: Finding[];
  claims: AssessedClaim[];
}

export interface ValidationContext {
  bible: BibleIndex;
  texts: SourceTexts;
}

/** The area the project maps: Spain to Persia, the Black Sea to Ethiopia. */
export const MAP_AREA = { minLat: 5, maxLat: 50, minLon: -10, maxLon: 65 };
/** How far a location may be from the dataset record it cites. */
export const MAX_RECORD_DISTANCE_KM = 5;

export function distanceKm(a: [number, number], b: [number, number]): number {
  const rad = Math.PI / 180;
  const dLat = (b[0] - a[0]) * rad;
  const dLon = (b[1] - a[1]) * rad;
  const h = Math.sin(dLat / 2) ** 2 + Math.cos(a[0] * rad) * Math.cos(b[0] * rad) * Math.sin(dLon / 2) ** 2;
  return 2 * 6371 * Math.asin(Math.sqrt(h));
}

const overlaps = (a: { from: number; to: number }, b: { from: number; to: number }) => a.from <= b.to && b.from <= a.to;

/**
 * Runs every content check from docs/validation.md over entities that already passed the
 * structural checks, and assigns each claim's confidence from the rubric.
 */
export async function validateEntities(entities: Map<string, Entity>, context: ValidationContext): Promise<ValidationResult> {
  const errors: Finding[] = [];
  const claims: AssessedClaim[] = [];

  for (const entity of entities.values()) {
    const add = (message: string, where?: string) => errors.push({ entity: entity.id, where, message });
    const strongs = ((entity.names_original as { strongs?: string }[] | undefined) ?? []).flatMap((n) => (n.strongs ? [n.strongs] : []));

    // Entity-level fields that hold passages or time ranges.
    for (const passage of (entity.passages as string[] | undefined) ?? []) {
      const verses = findVerses(context.bible, passage);
      if (typeof verses === 'string') add(verses, 'passages');
    }
    for (const field of ['lifespan', 'time'] as const) {
      const range = entity[field] as { from: number; to: number } | undefined;
      if (range && range.from > range[`to`]) add(`${field} starts after it ends`, field);
    }

    for (const claim of entity.claims as Claim[]) {
      const positions: [Position, string, boolean][] = [
        [claim, claim.id, true],
        ...(claim.alternatives ?? []).map((p, i): [Position, string, boolean] => [p, `${claim.id}/alternative ${i + 1}`, false]),
      ];
      const assessed: { text: string; confidence: Confidence }[] = [];
      for (const [position, where, isMain] of positions) {
        const { confidence, problems } = assess({ ...position, alternatives: isMain ? claim.alternatives : undefined }, isMain);
        for (const p of problems) add(p, where);
        assessed.push({ text: position.claim, confidence });
        await checkPosition(position, where, strongs, context, add);
      }
      const [main, ...alternatives] = assessed as [{ text: string; confidence: Confidence }, ...{ text: string; confidence: Confidence }[]];
      claims.push({ entity: entity.id, claim: claim.id, text: main.text, confidence: main.confidence, alternatives });
    }
  }

  errors.push(...checkTimeline(entities));
  return { errors, claims };
}

/** The verses in a passage, or an error if it is malformed or names a verse that does not exist. */
export function findVerses(bible: BibleIndex, text: string): VerseRef[] | string {
  const passage = parsePassage(text);
  if (typeof passage === 'string') return passage;
  return expandPassage(bible, passage);
}

/** Whether any of the verses contains one of the Strong's numbers. */
function mentions(bible: BibleIndex, verses: VerseRef[], strongs: string[]): boolean {
  const tagged = verses.flatMap((v) => [...(bible.verses.get(verseKey(v)) ?? [])]);
  return tagged.some((t) => strongs.some((s) => strongsMatch(s, t)));
}

/** What is wrong with a citation of a source, if anything. */
async function checkSource(evidence: Evidence, location: Position['location'], texts: SourceTexts): Promise<string[]> {
  if (!evidence.source) return [];
  const source = texts.source(evidence.source);
  if (!source) return [`source "${evidence.source}" is not in sources/registry.yaml`];
  if (source.status !== 'imported') {
    return [`source "${evidence.source}" was rejected (${source.rejected_reason ?? 'see the registry'}) and cannot be cited`];
  }

  const problems: string[] = [];
  if (evidence.quote && !(await texts.contains(source.id, evidence.quote))) {
    problems.push(`the quote was not found in ${source.id}: "${evidence.quote.slice(0, 80)}${evidence.quote.length > 80 ? '…' : ''}"`);
  }
  const recordProblem = await checkRecord(source.id, evidence.record, location, texts);
  if (recordProblem) problems.push(recordProblem);
  return problems;
}

/** Checks that a cited record exists and is near the position's location, when both have one. */
async function checkRecord(
  sourceId: string,
  id: string | undefined,
  location: Position['location'],
  texts: SourceTexts,
): Promise<string | undefined> {
  if (!id) return undefined;
  if (!texts.supportsRecords(sourceId)) return `${sourceId} cannot be cited by record; cite it with a quote`;
  const record = await texts.record(sourceId, id);
  if (!record) return `record "${id}" does not exist in ${sourceId}`;
  if (!location || !record.location) return undefined;
  const km = distanceKm([location.lat, location.lon], record.location);
  if (km <= MAX_RECORD_DISTANCE_KM) return undefined;
  return (
    `the location is ${km.toFixed(1)} km from ${sourceId} record "${id}" ` +
    `(${record.location[0]}, ${record.location[1]}); cite the record that matches, or record this as a different position`
  );
}

async function checkPosition(
  position: Position,
  where: string,
  strongs: string[],
  { bible, texts }: ValidationContext,
  add: (message: string, where?: string) => void,
): Promise<void> {
  let scriptureCited = false;
  let mentioned = false;

  for (const evidence of position.evidence) {
    if (evidence.type === 'source') {
      for (const problem of await checkSource(evidence, position.location, texts)) add(problem, where);
      continue;
    }
    if (!evidence.ref) continue;
    const verses = findVerses(bible, evidence.ref);
    if (typeof verses === 'string') {
      add(verses, where);
      continue;
    }
    scriptureCited = true;
    mentioned ||= mentions(bible, verses, strongs);
  }

  if (scriptureCited && strongs.length > 0 && !mentioned) {
    add(`none of the cited passages mention this entity (${strongs.join(', ')}); cite a passage that names it`, where);
  }

  if (position.location) {
    const { lat, lon } = position.location;
    if (lat < MAP_AREA.minLat || lat > MAP_AREA.maxLat || lon < MAP_AREA.minLon || lon > MAP_AREA.maxLon) {
      add(`location ${lat}, ${lon} is outside the map area; check that latitude and longitude are not swapped`, where);
    }
  }
  if (position.time && position.time.from > position.time.to) add('time starts after it ends', where);
}

/** The span an event happened in: the union of its main claims' time ranges. */
function eventTime(entity: Entity): { from: number; to: number } | undefined {
  const ranges = (entity.claims as Claim[]).flatMap((c) => (c.time ? [c.time] : []));
  if (ranges.length === 0) return undefined;
  return { from: Math.min(...ranges.map((r) => r.from)), to: Math.max(...ranges.map((r) => r.to)) };
}

function checkTimeline(entities: Map<string, Entity>): Finding[] {
  const findings: Finding[] = [];
  const lifespan = (id: string) => entities.get(id)?.lifespan as { from: number; to: number } | undefined;

  for (const entity of entities.values()) {
    // Parents are born before their children.
    for (const relation of (entity.relations as { type: string; person: string }[] | undefined) ?? []) {
      const mine = lifespan(entity.id);
      const theirs = lifespan(relation.person);
      if (!mine || !theirs) continue;
      if ((relation.type === 'father' || relation.type === 'mother') && theirs.from >= mine.from) {
        findings.push({ entity: entity.id, where: 'relations', message: `${relation.person} (${relation.type}) is not born before ${entity.id}` });
      }
      if (relation.type === 'child' && theirs.from <= mine.from) {
        findings.push({ entity: entity.id, where: 'relations', message: `${relation.person} (child) is not born after ${entity.id}` });
      }
    }

    if (!entity.id.startsWith('event.')) continue;
    const time = eventTime(entity);
    if (!time) continue;
    // Participants are alive during the event.
    for (const person of (entity.participants as string[] | undefined) ?? []) {
      const span = lifespan(person);
      if (span && !overlaps(span, time)) {
        findings.push({ entity: entity.id, where: 'participants', message: `${person} is not alive during this event (${time.from} to ${time.to})` });
      }
    }
    // An event cannot end before an event it follows begins.
    for (const earlier of (entity.follows as string[] | undefined) ?? []) {
      const other = entities.get(earlier);
      const otherTime = other ? eventTime(other) : undefined;
      if (otherTime && time.to < otherTime.from) {
        findings.push({ entity: entity.id, where: 'follows', message: `ends before ${earlier} begins, but is listed as following it` });
      }
    }
  }
  return findings;
}
