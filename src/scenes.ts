import { readdir, readFile } from 'node:fs/promises';
import { join, relative, sep } from 'node:path';
import { parse, YAMLParseError } from 'yaml';
import { compileSchema, describeErrors } from './schema.js';
import type { Entity, Problem } from './types.js';
import { type BibleIndex, expandPassage } from './validate/bible.js';
import { parsePassage, type Passage, type VerseRef } from './validate/refs.js';
import { distanceKm } from './validate/validate.js';

export type Point = [number, number];
export type Point3 = [number, number, number];
export type Cue = [number, number];

export interface CameraState {
  at: Point3;
  look_at: Point3;
  lens_mm: number;
}

export interface FigureMember {
  id: string;
  look: string;
  pose: string;
  at: Point;
  from?: Point;
  via?: Point;
  joins?: true;
  gift?: 'gold' | 'frankincense' | 'myrrh';
  facing_deg: number;
}

export type CastEntry =
  | { entity: string; depict: 'figures'; members: FigureMember[] }
  | { entity: string; depict: 'light'; id: string; claims: string[]; at: Point };

export type Prop =
  | {
      id: string;
      kind:
        | 'sheep'
        | 'donkey'
        | 'ox'
        | 'campfire'
        | 'olive-tree'
        | 'rock'
        | 'house-with-cave'
        | 'wooden-shelter'
        | 'manger'
        | 'oil-lamp'
        | 'house-with-room'
        | 'star';
      placements: { at: Point; facing_deg?: number; scale?: number; pose?: string }[];
    }
  | { id: string; kind: 'village'; claim: string; houses: number; scale: number };

export interface Shot {
  id: string;
  verses: string[];
  seconds: number;
  key_frame_at: number;
  action?: string;
  shows: string[];
  camera: { from: CameraState; to?: CameraState };
  cues: { glory: Cue; host: Cue; awe: Cue; arrival?: Cue; worship?: Cue; giving?: Cue; praise?: Cue; joining?: Cue; thanks?: Cue; asking?: Cue; amazed?: Cue; turning?: Cue; pleading?: Cue; answer?: Cue; telling?: Cue; signing?: Cue; writing?: Cue; silenced?: Cue };
}

export interface SceneSpec {
  id: string;
  name: string;
  summary?: string;
  event: string;
  also?: string[];
  verses: string[];
  place: string;
  time_of_day: 'dawn' | 'day' | 'dusk' | 'night';
  staging: {
    viewpoint: {
      lat: number;
      lon: number;
      heading_deg: number;
      basis: 'staging-choice' | 'located-claim';
      claim?: string;
      reason: string;
    };
    choices: { id: string; choice: string; reason: string }[];
  };
  positions: { claim: string; position: string; effect: string }[];
  cast: CastEntry[];
  props?: Prop[];
  shots: Shot[];
  render: { width: number; height: number; fps: number };
}

export interface LoadedScene {
  /** Path relative to the repository root, with forward slashes. */
  path: string;
  data: unknown;
}

/**
 * Entities that must never be drawn as a figure (MANIFESTO.md, "We depict God with reverence and
 * restraint"). God the Father and the Holy Spirit have no entity yet; their likely ids are listed
 * so that a spec cannot get there first. The angel of the Lord is described in the data as light.
 */
export const NEVER_FIGURES: ReadonlySet<string> = new Set([
  'person.angel-of-the-lord',
  'person.god',
  'person.god-the-father',
  'person.the-lord',
  'person.holy-spirit',
]);

/** Reads every spec at `<root>/scenes/<story>/<scene>.yaml`. */
export async function loadScenes(root: string): Promise<{ scenes: LoadedScene[]; problems: Problem[] }> {
  const scenes: LoadedScene[] = [];
  const problems: Problem[] = [];
  let names: string[];
  try {
    names = (await readdir(join(root, 'scenes'), { recursive: true, withFileTypes: true }))
      .filter((e) => e.isFile() && !e.name.startsWith('.'))
      .map((e) => relative(root, join(e.parentPath, e.name)).split(sep).join('/'))
      .sort();
  } catch (error) {
    if ((error as NodeJS.ErrnoException).code !== 'ENOENT') throw error;
    return { scenes, problems }; // No scenes folder means no scenes yet.
  }
  for (const path of names) {
    if (path.endsWith('.md')) continue;
    if (!path.endsWith('.yaml')) {
      problems.push({ path, message: 'Scene specs must use the .yaml extension.' });
      continue;
    }
    try {
      scenes.push({ path, data: parse(await readFile(join(root, path), 'utf8')) as unknown });
    } catch (error) {
      if (!(error instanceof YAMLParseError)) throw error;
      problems.push({ path, message: `Not valid YAML: ${error.message}` });
    }
  }
  return { scenes, problems };
}

interface PositionData {
  claim: string;
  location?: { lat: number; lon: number };
}
interface ClaimData extends PositionData {
  id: string;
  alternatives?: PositionData[];
}

/** Finds "place.x#claim" at "default" or "alternative 2". Returns an error message when it does not exist. */
export function resolvePosition(entities: ReadonlyMap<string, Entity>, ref: string, position = 'default'): PositionData | string {
  const [id, claimId] = ref.split('#') as [string, string];
  const entity = entities.get(id);
  if (!entity) return `refers to "${id}", which does not exist`;
  const claim = (entity.claims as ClaimData[]).find((c) => c.id === claimId);
  if (!claim) return `refers to claim "${ref}", which does not exist`;
  if (position === 'default') return claim;
  const alternative = claim.alternatives?.[Number(position.replace('alternative ', '')) - 1];
  return alternative ?? `"${ref}" has no ${position} (it has ${claim.alternatives?.length ?? 0})`;
}

const order = (a: VerseRef, b: VerseRef) => a.chapter - b.chapter || a.verse - b.verse;
const contains = (outer: Passage, inner: Passage) =>
  outer.start.book === inner.start.book && order(outer.start, inner.start) <= 0 && order(inner.end, outer.end) <= 0;

/** How far a viewpoint may be from the claim it says it rests on. */
const MAX_VIEWPOINT_KM = 0.1;
/** The poses of the people who are built around the child's way from one person to another. */
const HANDOVER_POSES = new Set(['carrying-child', 'taking-child', 'in-arms', 'carrying-birds', 'giving-thanks']);

/** The poses of the people who are built around the boy among the teachers. */
const RING_POSES = new Set(['asking', 'teaching', 'marvelling', 'finding']);

/** The poses of those to whom an angel brings a message: Mary at her work, and Zechariah at the altar of incense. */
const HEARERS = new Set(['hearing', 'burning-incense']);

/** The poses of a guest and of the one who goes to meet her. */
const VISIT_POSES = new Set(['visiting', 'welcoming']);

/** The poses of the people who are built around the child who gets his name, and around the tablet. */
const NAMING_POSES = new Set(['cradling', 'cradled', 'writing', 'bringing-tablet', 'signing', 'rejoicing']);

/**
 * Checks that every `verses` entry parses and falls inside one of the `allowed` passages. Whether the
 * verses exist needs the Bible index: see missingVerses.
 */
function checkVerses(verses: string[], allowed: string[], where: string, say: (message: string) => void): void {
  const outer = allowed.map(parsePassage).filter((p) => typeof p !== 'string');
  for (const verse of verses) {
    const passage = parsePassage(verse);
    if (typeof passage === 'string') say(passage);
    else if (!outer.some((o) => contains(o, passage))) say(`${verse} is outside ${where} (${allowed.join(', ')})`);
  }
}

/** The verses of a scene that passed its checks, but are not in the Bible. */
export function missingVerses(scene: LoadedScene, bible: BibleIndex): Problem[] {
  const spec = scene.data as SceneSpec;
  const problems: Problem[] = [];
  for (const verse of new Set([...spec.verses, ...spec.shots.flatMap((s) => s.verses)])) {
    const passage = parsePassage(verse);
    const found = typeof passage === 'string' ? passage : expandPassage(bible, passage);
    if (typeof found === 'string') problems.push({ path: scene.path, message: found });
  }
  return problems;
}

/** Checks one scene spec against its schema, its path and the data graph. */
export function checkScene(scene: LoadedScene, entities: ReadonlyMap<string, Entity>): Problem[] {
  const validate = compileSchema('scene.schema.json');
  if (!validate(scene.data)) return describeErrors(validate.errors).map((message) => ({ path: scene.path, message }));

  const spec = scene.data as SceneSpec;
  const problems: Problem[] = [];
  const say = (message: string) => problems.push({ path: scene.path, message });
  const claim = (ref: string, position?: string) => {
    const found = resolvePosition(entities, ref, position);
    if (typeof found === 'string') say(found);
    return typeof found === 'string' ? undefined : found;
  };

  if (scene.path !== `scenes/${spec.id}.yaml`) say(`the path must match the id: expected scenes/${spec.id}.yaml`);

  const eventIds = [spec.event, ...(spec.also ?? [])];
  for (const id of [...eventIds, spec.place, ...spec.cast.map((c) => c.entity)]) {
    if (!entities.has(id)) say(`refers to "${id}", which does not exist`);
  }
  type EventEntity = Entity & { passages: string[]; places?: string[]; participants?: string[] };
  const events = eventIds.flatMap((id) => (entities.get(id) as EventEntity | undefined) ?? []);
  if (events.length === eventIds.length) {
    const named = eventIds.join(' or ');
    checkVerses(spec.verses, events.flatMap((e) => e.passages), `the passages of ${named}`, say);
    if (entities.has(spec.place) && !events.some((e) => e.places?.includes(spec.place))) say(`${spec.place} is not one of the places of ${named}`);
    for (const { entity } of spec.cast) {
      if (entities.has(entity) && !events.some((e) => e.participants?.includes(entity))) say(`${entity} is not a participant in ${named}`);
    }
  }

  const { viewpoint, choices } = spec.staging;
  if (viewpoint.claim) {
    const found = claim(viewpoint.claim);
    if (found && !found.location) say(`the viewpoint rests on "${viewpoint.claim}", which gives no location`);
    const km = found?.location ? distanceKm([viewpoint.lat, viewpoint.lon], [found.location.lat, found.location.lon]) : 0;
    if (km > MAX_VIEWPOINT_KM) say(`the viewpoint rests on "${viewpoint.claim}", but is ${km.toFixed(1)} km from its location`);
  }

  const seenClaims = new Set<string>();
  for (const p of spec.positions) {
    claim(p.claim, p.position);
    if (seenClaims.has(p.claim)) say(`takes two positions on "${p.claim}"`);
    seenClaims.add(p.claim);
  }

  const ids: string[] = [];
  for (const c of spec.cast) {
    if (c.depict === 'figures') {
      if (NEVER_FIGURES.has(c.entity)) say(`${c.entity} must be depicted as light, never as a figure (see MANIFESTO.md)`);
      ids.push(...c.members.map((m) => m.id));
    } else {
      for (const ref of c.claims) claim(ref);
      ids.push(c.id);
    }
  }
  for (const prop of spec.props ?? []) {
    ids.push(prop.id);
    if (prop.kind !== 'village') continue;
    const used = spec.positions.find((p) => p.claim === prop.claim);
    const found = used ? resolvePosition(entities, prop.claim, used.position) : claim(prop.claim);
    if (!used) say(`props.${prop.id} uses "${prop.claim}", so positions must say which position the scene takes on it`);
    if (found && typeof found !== 'string' && !found.location) say(`"${prop.claim}" gives no location for props.${prop.id}`);
    if (prop.scale > 1 && !choices.some((c) => c.id === 'village-scale')) {
      say(`props.${prop.id} is drawn larger than life, so staging.choices needs a "village-scale" entry that says so`);
    }
  }

  const duplicates = (list: string[], what: string) => {
    for (const id of new Set(list.filter((v, i) => list.indexOf(v) !== i))) say(`duplicate ${what} id "${id}"`);
  };
  const members = spec.cast.flatMap((c) => (c.depict === 'figures' ? c.members : []));
  const needsCue = (cue: keyof Shot['cues'], who: FigureMember[], what: string) => {
    if (who.length > 0 && !spec.shots.some((s) => s.cues[cue])) say(`${who.map((m) => m.id).join(', ')} ${what}, but no shot has ${/^[aeiou]/.test(cue) ? 'an' : 'a'} ${cue} cue`);
  };
  needsCue('arrival', members.filter((m) => m.from && !m.joins), 'walk in');
  needsCue('joining', members.filter((m) => m.joins), 'join later');
  needsCue('giving', members.filter((m) => m.pose === 'taking-child'), 'take the child');
  needsCue('asking', members.filter((m) => m.pose === 'asking'), 'ask questions');
  needsCue('telling', members.filter((m) => m.pose === 'telling'), 'bring a message');
  // Everybody in one of these poses is built around the hand-over (unreal/Models/cast/handover.py), so it needs both its people.
  const handover = members.filter((m) => HANDOVER_POSES.has(m.pose));
  if (handover.length > 0 && !['carrying-child', 'taking-child'].every((pose) => handover.some((m) => m.pose === pose))) {
    say(`${handover.map((m) => `${m.id} is ${m.pose}`).join(', ')}, so someone must be carrying-child and someone taking-child`);
  }

  // Everybody in the ring looks at the boy, and he turns to the one who finds him (unreal/Models/cast/*_teachers.py).
  const ring = members.filter((m) => RING_POSES.has(m.pose));
  if (ring.length > 0 && !['asking', 'finding'].every((pose) => ring.some((m) => m.pose === pose))) {
    say(`${ring.map((m) => `${m.id} is ${m.pose}`).join(', ')}, so someone must be asking and someone finding`);
  }

  // The one who hears turns to the angel, who speaks to them (unreal/Models/cast/*_annunciation.py and *_incense.py).
  const message = members.filter((m) => m.pose === 'telling' || HEARERS.has(m.pose));
  if (message.length > 0 && !(message.some((m) => m.pose === 'telling') && message.some((m) => HEARERS.has(m.pose)))) {
    say(`${message.map((m) => `${m.id} is ${m.pose}`).join(', ')}, so someone must be telling, and someone hearing or burning-incense`);
  }
  const atAltar = members.filter((m) => m.pose === 'burning-incense');
  needsCue('giving', atAltar, 'put incense on the coals');
  needsCue('silenced', atAltar, 'lose their voice');

  // They take each other's hands (unreal/Models/cast/*_visitation.py).
  const visit = members.filter((m) => VISIT_POSES.has(m.pose));
  if (visit.length > 0 && ![...VISIT_POSES].every((pose) => visit.some((m) => m.pose === pose))) {
    say(`${visit.map((m) => `${m.id} is ${m.pose}`).join(', ')}, so someone must be visiting and someone welcoming`);
  }
  needsCue('giving', visit, 'take each other by the hand');

  // The tablet goes from one to the other, and everybody looks at the child (unreal/Models/cast/tablet.py and *_naming.py).
  const naming = members.filter((m) => NAMING_POSES.has(m.pose));
  if (naming.length > 0 && !['cradling', 'cradled', 'writing', 'bringing-tablet'].every((pose) => naming.some((m) => m.pose === pose))) {
    say(`${naming.map((m) => `${m.id} is ${m.pose}`).join(', ')}, so someone must be cradling, cradled, writing and bringing-tablet`);
  }
  needsCue('giving', naming.filter((m) => m.pose === 'bringing-tablet'), 'bring the tablet');
  needsCue('writing', naming.filter((m) => m.pose === 'writing'), 'write');

  duplicates(ids, 'cast or prop');
  duplicates(spec.shots.map((s) => s.id), 'shot');
  duplicates(choices.map((c) => c.id), 'staging choice');

  for (const shot of spec.shots) {
    checkVerses(shot.verses, spec.verses, 'the verses of the scene', (m) => say(`shots.${shot.id}: ${m}`));
    if (shot.key_frame_at >= shot.seconds) say(`shots.${shot.id}: key_frame_at must be less than seconds`);
    for (const id of shot.shows) if (!ids.includes(id)) say(`shots.${shot.id}: shows "${id}", which is not in the cast or props`);
  }
  return problems;
}
