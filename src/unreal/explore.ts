import type { SceneSpec } from '../scenes.js';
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

/** A scene that plays in the app, on the spot: what the Bible tells of it, and what the plan of the scene adds. */
export interface MomentCard {
  id: string;
  name: string;
  /** The place whose page offers it. */
  place: string;
  passages: string;
  summary: string;
  seen: { action: string; passages: string }[];
  claims: ClaimCard[];
  madeUp: { choice: string; reason: string }[];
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

function claimCards(entity: Entity, titles: Map<string, string>): ClaimCard[] {
  return (entity.claims as Position[]).map((claim) => ({
    ...positionCard(claim, true, titles),
    others: (claim.alternatives ?? []).map((other) => positionCard(other, false, titles)),
  }));
}

/** YAML folds long lines, and the app breaks them by itself. */
const oneLine = (text: string) => text.replace(/\s+/g, ' ').trim();

/** A plan points to its evidence by id, as in "(person.shepherds#number)". A visitor cannot follow that. */
const forVisitors = (text: string) => oneLine(text).replace(/ ?\([a-z]+\.[a-z0-9-]+#[a-z0-9-]+\)/g, '');

/** Where the scene stands on the map, unless a claim in the data gives the spot. */
function spotChoice({ basis, reason }: SceneSpec['staging']['viewpoint']): MomentCard['madeUp'] {
  return basis === 'staging-choice' ? [{ choice: 'The spot where the scene stands', reason: forVisitors(reason) }] : [];
}

export function momentCard(scene: SceneSpec, event: Entity, place: string, titles: Map<string, string>): MomentCard {
  return {
    id: scene.id,
    name: scene.name,
    place,
    passages: scene.verses.join('; '),
    summary: oneLine(scene.summary ?? ''),
    seen: scene.shots.flatMap((shot) => (shot.action ? [{ action: oneLine(shot.action), passages: shot.verses.join('; ') }] : [])),
    claims: claimCards(event, titles),
    madeUp: [
      ...spotChoice(scene.staging.viewpoint),
      ...scene.staging.choices.map(({ choice, reason }) => ({ choice: forVisitors(choice), reason: forVisitors(reason) })),
    ],
  };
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
    claims: claimCards(place, titles),
    events: events
      .filter((event) => ((event.places ?? []) as string[]).includes(place.id))
      .map((event) => ({ name: event.name, passages: ((event.passages ?? []) as string[]).join('; ') })),
  };
}
