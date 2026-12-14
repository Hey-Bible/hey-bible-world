/**
 * The data the viewer loads: the data build (build/world.json, from `npm run build:data`) and the
 * source registry. Types follow schema/*.schema.json; everything here reads whatever entities the
 * build contains and does not assume any particular place or event exists.
 */

export type Basis = 'scripture-explicit' | 'scholarly-consensus' | 'scholarly-majority' | 'tradition' | 'single-source' | 'divided';

export interface LatLon {
  lat: number;
  lon: number;
}

export interface TimeRange {
  from: number;
  to: number;
  approximate?: boolean;
}

export type Evidence =
  | { type: 'scripture'; ref: string; note?: string }
  | { type: 'source'; source: string; section?: string; quote?: string; record?: string; note?: string };

export interface Position {
  claim: string;
  basis: Basis;
  evidence: Evidence[];
  location?: LatLon;
  time?: TimeRange;
  /** Set by a future data build that records the validator's level; otherwise derived from basis. */
  confidence?: string;
}

export interface Claim extends Position {
  id: string;
  alternatives?: Position[];
}

export interface OriginalName {
  lang: string;
  text: string;
  transliteration?: string;
  strongs?: string;
}

export interface EntityBase {
  id: string;
  name: string;
  names_original?: OriginalName[];
  aliases?: string[];
  summary?: string;
  claims: Claim[];
}

export interface Place extends EntityBase {
  kind?: string;
  within?: string[];
}

export interface Person extends EntityBase {
  kind?: 'individual' | 'group';
  sex?: string;
  lifespan?: TimeRange;
  relations?: { type: string; person: string; claim?: string }[];
}

export interface Event extends EntityBase {
  passages: string[];
  participants?: string[];
  places?: string[];
  period?: string;
  follows?: string[];
}

export interface Period extends EntityBase {
  time: TimeRange;
  within?: string[];
}

export type Entity = Place | Person | Event | Period;
export type EntityKind = 'place' | 'person' | 'event' | 'period';

export interface WorldBuild {
  format: number;
  entities: Record<string, Entity>;
}

export interface Source {
  id: string;
  title: string;
  publisher: string;
  url: string;
  license: string;
  attribution?: string;
}

/** One point to draw for a place: a claim's default location, or an alternative's. */
export interface PlaceLocation extends LatLon {
  claimId: string;
  /** Index into the claim's alternatives; undefined for the claim's own (default) location. */
  alternative?: number;
  text: string;
  basis: Basis;
}

export interface World {
  entities: Map<string, Entity>;
  places: Place[];
  people: Person[];
  events: Event[];
  periods: Period[];
  sources: Map<string, Source>;
}

export function kindOf(id: string): EntityKind {
  const prefix = id.slice(0, id.indexOf('.'));
  if (prefix === 'place' || prefix === 'person' || prefix === 'event' || prefix === 'period') return prefix;
  throw new Error(`unknown entity id "${id}"`);
}

const byName = (a: EntityBase, b: EntityBase) => a.name.localeCompare(b.name) || (a.id < b.id ? -1 : 1);

/** Indexes a data build and the registry. Unknown formats are refused rather than half-read. */
export function indexWorld(build: WorldBuild, sources: { sources: Source[] }): World {
  if (build.format !== 1) throw new Error(`world.json format ${String(build.format)} is not supported (expected 1)`);
  const entities = new Map(Object.entries(build.entities));
  const all = [...entities.values()];
  const of = <T extends Entity>(kind: EntityKind) => all.filter((e) => kindOf(e.id) === kind).sort(byName) as T[];
  return {
    entities,
    places: of<Place>('place'),
    people: of<Person>('person'),
    events: of<Event>('event'),
    periods: of<Period>('period'),
    sources: new Map(sources.sources.map((s) => [s.id, s])),
  };
}

/**
 * Every location recorded for a place, defaults first. The first default is where the marker goes;
 * alternatives are drawn as secondary markers so a visitor can see that other positions exist.
 */
export function placeLocations(place: Place): PlaceLocation[] {
  const defaults: PlaceLocation[] = [];
  const alternatives: PlaceLocation[] = [];
  for (const claim of place.claims) {
    if (claim.location) defaults.push({ ...claim.location, claimId: claim.id, text: claim.claim, basis: claim.basis });
    claim.alternatives?.forEach((alt, alternative) => {
      if (alt.location) alternatives.push({ ...alt.location, claimId: claim.id, alternative, text: alt.claim, basis: alt.basis });
    });
  }
  return [...defaults, ...alternatives];
}

/** The place's main marker position, or undefined when no claim locates it. */
export function primaryLocation(place: Place): PlaceLocation | undefined {
  return placeLocations(place).find((l) => l.alternative === undefined);
}

/** Every time range on an entity's claims and their alternatives. */
export function timeRanges(entity: EntityBase): TimeRange[] {
  const ranges: TimeRange[] = [];
  for (const claim of entity.claims) {
    if (claim.time) ranges.push(claim.time);
    for (const alt of claim.alternatives ?? []) if (alt.time) ranges.push(alt.time);
  }
  if ('time' in entity && entity.time) ranges.push(entity.time as TimeRange);
  return ranges;
}

/** Events that happen at a place. */
export function eventsAt(world: World, placeId: string): Event[] {
  return world.events.filter((e) => e.places?.includes(placeId));
}

/** Events a person takes part in. */
export function eventsWith(world: World, personId: string): Event[] {
  return world.events.filter((e) => e.participants?.includes(personId));
}

/** Finds the first place whose id is in `ids`, then the first whose name or alias matches `names`. */
export function findPlace(world: World, ids: string[], names: string[]): Place | undefined {
  for (const id of ids) {
    const found = world.entities.get(id);
    if (found && kindOf(found.id) === 'place') return found as Place;
  }
  const wanted = names.map((n) => n.toLowerCase());
  return world.places.find((p) => [p.name, ...(p.aliases ?? [])].some((n) => wanted.includes(n.toLowerCase())));
}

async function fetchJson<T>(url: string): Promise<T> {
  const response = await fetch(url);
  if (!response.ok) throw new Error(`${url}: HTTP ${response.status}`);
  return (await response.json()) as T;
}

/** Loads world.json and sources.json from the viewer's data folder. */
export async function loadWorld(base: string): Promise<World> {
  const [build, sources] = await Promise.all([
    fetchJson<WorldBuild>(`${base}world.json`),
    fetchJson<{ sources: Source[] }>(`${base}sources.json`),
  ]);
  return indexWorld(build, sources);
}
