import type { Entity } from '../types.js';
import { assess } from '../validate/rubric.js';
import type { Confidence, PositionLike } from '../validate/rubric.js';

/** What the app shows about a place: src/unreal/explore-cli.ts writes it, unreal/Source reads it. */
export interface PlaceCard {
  id: string;
  name: string;
  /** The name in Greek or Hebrew letters, or empty. */
  original: string;
  /** Metres east and north of the origin of the journey. */
  x: number;
  y: number;
  summary: string;
  claims: ClaimCard[];
  events: { name: string; passages: string }[];
}

export interface PositionCard {
  claim: string;
  confidence: Confidence;
  sources: string[];
}

export interface ClaimCard extends PositionCard {
  /** Other views, when the sources or scholars do not agree. */
  others: PositionCard[];
}

interface Evidence {
  type: 'scripture' | 'source';
  ref?: string;
  source?: string;
  section?: string;
  quote?: string;
}

interface Position extends PositionLike {
  claim: string;
  evidence: Evidence[];
  alternatives?: Position[];
}

/** One line for each source. Records of a dataset are named once, without their number. */
function sourceLines(evidence: Evidence[], titles: Map<string, string>): string[] {
  const lines = evidence.map((e) => {
    if (e.type === 'scripture') return e.ref ?? '';
    const title = titles.get(e.source ?? '');
    if (!title) throw new Error(`No source "${e.source}" in sources/registry.yaml.`);
    const where = e.section ? `${title}, “${e.section}”` : title;
    return e.quote ? `${where}: “${e.quote}”` : where;
  });
  return [...new Set(lines)];
}

function positionCard(position: Position, isMain: boolean, titles: Map<string, string>): PositionCard {
  return { claim: position.claim, confidence: assess(position, isMain).confidence, sources: sourceLines(position.evidence, titles) };
}

export function placeCard(place: Entity, at: { x: number; y: number }, events: Entity[], titles: Map<string, string>): PlaceCard {
  const names = (place.names_original ?? []) as { text: string }[];
  return {
    id: place.id,
    name: place.name,
    // The Hebrew text of Jerusalem holds an invisible joiner (U+034F), which fonts draw as a box.
    original: (names[0]?.text ?? '').replaceAll('\u034f', ''),
    x: at.x,
    y: at.y,
    summary: ((place.summary as string | undefined) ?? '').trim(),
    claims: (place.claims as Position[]).map((claim) => ({
      ...positionCard(claim, true, titles),
      others: (claim.alternatives ?? []).map((other) => positionCard(other, false, titles)),
    })),
    events: events
      .filter((event) => ((event.places ?? []) as string[]).includes(place.id))
      .map((event) => ({ name: event.name, passages: ((event.passages ?? []) as string[]).join('; ') })),
  };
}
