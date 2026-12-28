import { defaultLocation } from '../unreal/area.js';
import type { Point } from '../unreal/country.js';
import type { Journey, Road } from '../unreal/journey.js';
import type { Entity } from '../types.js';
import { PALETTE } from './config.js';
import type { Colour, MapConfig, MapJourney, RoadJourney, Side } from './config.js';
import { beside, curve, inside, onMap, projection, shorten, sparse } from './geometry.js';
import type { Projection } from './geometry.js';

const HEADER = 230;
/** The cards share the map's width, two to a row. Their height grows with the longest card. */
const CARD = { gap: 34, top: 122, row: 38, bottom: 26, least: 520 };
/** About how wide one letter of card text is, in pixels. */
const LETTER_PX = 14.1;
/** How far inside the edge of the map, in pixels, a line may start or end. */
const EDGE = 24;
/** How far apart, in pixels, two roads run where they share a stretch. */
const ROAD_GAP = 16;
const ICON_REACH = { village: 42, city: 58, dot: 16 };
/** How sure a journey is, in words a family can read. */
const SURE: Record<string, string> = {
  'scripture-explicit': 'The Bible tells this',
  'scholarly-consensus': 'Scholars agree',
  'scholarly-majority': 'Most scholars agree',
  tradition: 'An old tradition',
  'single-source': 'From one source',
  divided: 'Sources differ on the road',
};

export interface MapInputs {
  config: MapConfig;
  /** The 3D world's land, with its roads and river in metres from `origin`. */
  journey: Pick<Journey, 'river' | 'roads'>;
  origin: string;
  places: Entity[];
  events: Entity[];
  /** The land as a PNG, exactly as big as the map. */
  land: Buffer;
}

const escape = (text: string) => text.replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;');
const n = (value: number) => String(Math.round(value * 10) / 10);
const pathOf = (points: Point[]) => `M${points.map((p) => `${n(p.x)} ${n(p.y)}`).join('L')}`;

function find(entities: Entity[], id: string): Entity {
  const entity = entities.find((e) => e.id === id);
  if (!entity) throw new Error(`No "${id}" in data/.`);
  return entity;
}

/** Breaks text into lines of at most `most` letters. */
export function wrap(text: string, most: number): string[] {
  const lines = [''];
  for (const word of text.split(' ')) {
    const longer = `${lines.at(-1)} ${word}`.trim();
    if (longer.length <= most) lines[lines.length - 1] = longer;
    else lines.push(word);
  }
  return lines;
}

function words(text: string, x: number, y: number, size: number, more = ''): string {
  return `<text x="${n(x)}" y="${n(y)}" font-size="${size}" ${more}>${escape(text)}</text>`;
}

/** A name with a pale edge, so it can be read on any land. */
function label(text: string, at: Point, size: number, side: Side, reach: number): string {
  const x = side === 'right' ? at.x + reach : at.x - reach;
  const look = `text-anchor="${side === 'right' ? 'start' : 'end'}" font-weight="700" fill="${PALETTE.ink}" stroke="${PALETTE.white}" stroke-width="9" stroke-linejoin="round" paint-order="stroke"`;
  return words(text, x, at.y + size * 0.35, size, look);
}

/** A line with a pale edge, like a cut-out sticker. */
function sticker(points: Point[], colour: Colour, dotted: boolean): string {
  const d = pathOf(points);
  const dots = dotted ? ' stroke-dasharray="1 21"' : '';
  return `<path d="${d}" stroke="${PALETTE.white}" stroke-width="${dotted ? 22 : 19}"${dots}/><path d="${d}" stroke="${PALETTE[colour]}" stroke-width="${dotted ? 13 : 10}"${dots}/>`;
}

/** An arrow head whose tip is the end of the path. */
function arrow(points: Point[], colour: Colour): string {
  const tip = points.at(-1)!;
  const back = points.at(-3) ?? points[0]!;
  const turn = (Math.atan2(tip.y - back.y, tip.x - back.x) * 180) / Math.PI;
  return `<path d="M0 0L-34 -19L-26 0L-34 19Z" transform="translate(${n(tip.x)} ${n(tip.y)}) rotate(${n(turn)})" fill="${PALETTE[colour]}" stroke="${PALETTE.white}" stroke-width="7" stroke-linejoin="round" paint-order="stroke"/>`;
}

const HOUSE = (x: number, y: number, w: number, h: number) =>
  `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="2"/><rect x="${x + w * 0.38}" y="${y + h * 0.5}" width="${w * 0.24}" height="${h * 0.5}" fill="${PALETTE.brown}" stroke="none"/>`;
const ICONS = {
  village: HOUSE(-32, -8, 26, 24) + HOUSE(6, -6, 25, 22) + HOUSE(-14, -22, 28, 38),
  city: `<rect x="-46" y="-4" width="92" height="26" rx="2"/><rect x="-46" y="-16" width="16" height="38"/><rect x="30" y="-16" width="16" height="38"/>${HOUSE(-20, -36, 40, 58)}`,
};

function placeMark(icon: 'village' | 'city' | undefined, at: Point): string {
  const move = `transform="translate(${n(at.x)} ${n(at.y)})"`;
  if (!icon) return `<circle ${move} r="10" fill="${PALETTE.brown}" stroke="${PALETTE.white}" stroke-width="5"/>`;
  const drawing = ICONS[icon];
  return `<g ${move} stroke-linejoin="round"><g fill="${PALETTE.white}" stroke="${PALETTE.white}" stroke-width="16">${drawing.replaceAll(`stroke="none"`, '')}</g><g fill="${PALETTE.house}" stroke="${PALETTE.ink}" stroke-width="3">${drawing}</g></g>`;
}

function numberMark(number: number, colour: Colour, at: Point): string {
  return `<circle cx="${n(at.x)}" cy="${n(at.y)}" r="25" fill="${PALETTE[colour]}" stroke="${PALETTE.white}" stroke-width="7"/>${words(String(number), at.x, at.y + 11, 32, `text-anchor="middle" font-weight="700" fill="${PALETTE.white}"`)}`;
}

/** The lines of one journey, already on the map. Both ends of a drawn line stop beside the pictures of its places. */
function journeyLines(journey: MapJourney, number: number, input: MapInputs, map: Projection): string {
  if ('roads' in journey) {
    return journey.roads
      .map((id, k) => {
        const { path } = roadOf(input.journey.roads, id);
        const middle = shorten(sparse(path.map(map.ofMetres), 8), ICON_REACH.village, ICON_REACH.village + 4);
        const line = beside(middle, (0.5 - k / Math.max(journey.roads.length - 1, 1)) * ROAD_GAP);
        const colour = colourOf(journey, id);
        return sticker(line, colour, false) + arrow(line, colour) + numberMark(number, colour, line[Math.floor(line.length * 0.36)]!);
      })
      .join('');
  }
  const { from, to, bend, edge } = journey.line;
  const pixel = (id: string) => map.ofPlace(defaultLocation(find(input.places, id)));
  const nameOf = (id: string) => find(input.places, id).name;
  const [start, end] = [pixel(from), pixel(to)];
  const startsHere = inside(start, map, EDGE);
  const reached = startsHere ? onMap(start, end, map, EDGE) : onMap(end, start, map, EDGE);
  const far = edge && reached.outside ? { point: map.ofPlace(edge), outside: true } : reached;
  const [a, b] = startsHere ? [start, far.point] : [far.point, end];
  const reach = ICON_REACH.village + 6;
  const line = shorten(curve(a, b, bend), startsHere ? reach : 0, startsHere && far.outside ? 0 : reach);
  return sticker(line, journey.colour, true) + arrow(line, journey.colour) + numberMark(number, journey.colour, line[Math.floor(line.length / 2)]!) + offMap(startsHere ? `to ${nameOf(to)}` : `from ${nameOf(from)}`, far);
}

/** Names the place that an arrow over the edge of the map points to. */
function offMap(text: string, far: { point: Point; outside: boolean }): string {
  if (!far.outside) return '';
  return label(text, { x: far.point.x + 66, y: far.point.y }, 34, 'right', 0);
}

function roadOf(roads: Road[], id: string): Road {
  const road = roads.find((r) => r.id === id);
  if (!road) throw new Error(`No road "${id}" in unreal/journey.yaml.`);
  return road;
}

function colourOf(journey: RoadJourney, id: string): Colour {
  const colour = journey.colours[id];
  if (!colour) throw new Error(`The road "${id}" has no colour in the map's config.`);
  return colour;
}

interface CardBox {
  x: number;
  y: number;
  width: number;
  height: number;
}

/** How many letters of card text fit on one line of a card this wide. */
const lettersIn = (width: number) => Math.floor((width - 60) / LETTER_PX);

/** The lines at the foot of a card: how sure the journey is, then a key for each road. */
const footRows = (journey: MapJourney) => ('roads' in journey ? 1 + journey.roads.length : 1);

/** How tall a card must be to hold its text and its foot without either running into the other. */
function cardHeight(journey: MapJourney, width: number): number {
  const text = wrap(journey.text, lettersIn(width)).length;
  return CARD.top + (text - 1) * CARD.row + 40 + (footRows(journey) - 1) * CARD.row + CARD.bottom;
}

function card(journey: MapJourney, number: number, input: MapInputs, box: CardBox): string {
  const { x, y, width, height } = box;
  const event = find(input.events, journey.event);
  const claim = (event.claims as { id: string; basis: string }[]).find((c) => c.id === journey.claim);
  if (!claim) throw new Error(`${journey.event} has no claim "${journey.claim}".`);
  const sure = SURE[claim.basis];
  if (!sure) throw new Error(`No words for the basis "${claim.basis}".`);
  const colour = 'roads' in journey ? colourOf(journey, journey.roads[0]!) : journey.colour;
  const verses = (event.passages as string[]).join(', ');
  /** The baseline of foot row `k`, counted from the top of the foot. */
  const foot = (k: number) => y + height - CARD.bottom - (footRows(journey) - 1 - k) * CARD.row;

  const lines = [
    `<rect x="${x}" y="${y}" width="${width}" height="${height}" rx="26" fill="${PALETTE.white}" stroke="${PALETTE.stone}" stroke-width="3"/>`,
    numberMark(number, colour, { x: x + 52, y: y + 54 }),
    words(journey.title, x + 96, y + 67, 42, 'font-weight="700"'),
    words(verses, x + width - 30, y + 65, 27, `text-anchor="end" fill="${PALETTE.brown}"`),
    ...wrap(journey.text, lettersIn(width)).map((line, k) => words(line, x + 30, y + CARD.top + k * CARD.row, 29)),
  ];
  if (!('roads' in journey)) return [...lines, words(`${sure}. The way is not known.`, x + 30, foot(0), 27, `font-weight="700" fill="${PALETTE[colour]}"`)].join('');
  const keys = journey.roads.map((id, k) => {
    const road = roadOf(input.journey.roads, id);
    const at = foot(1 + k);
    return `<path d="M${x + 32} ${at - 9}h52" stroke="${PALETTE[colourOf(journey, id)]}" stroke-width="10"/>${words(`${road.name}, about ${Math.round(road.km)} km`, x + 100, at, 27, 'font-weight="700"')}`;
  });
  return [...lines, words(`${sure}.`, x + 30, foot(0), 27, `font-weight="700" fill="${PALETTE.brown}"`), ...keys].join('');
}

/** The whole map as an SVG. Everything on it comes from the inputs, so the same inputs give the same file. */
export function buildMap(input: MapInputs): string {
  const { config } = input;
  const map = projection(defaultLocation(find(input.places, input.origin)), config.view, config.width_px);
  const cardWidth = Math.floor((map.width - 3 * CARD.gap) / 2);
  if (cardWidth < CARD.least) throw new Error(`width_px ${map.width} is too narrow for two cards of at least ${CARD.least} px side by side.`);
  const cardTall = Math.max(0, ...config.journeys.map((journey) => cardHeight(journey, cardWidth)));
  const rows = Math.ceil(config.journeys.length / 2);
  const footer = rows * (cardTall + CARD.gap) + CARD.gap + 60;
  const height = HEADER + map.height + footer;

  const waters = config.waters.map(({ name, at, turn_deg }) => {
    const p = map.ofPlace(at);
    return words(name, 0, 0, 30, `text-anchor="middle" font-style="italic" fill="${PALETTE.night}" transform="translate(${n(p.x)} ${n(p.y)}) rotate(${turn_deg ?? 0})"`);
  });
  const spots = config.places.map(({ place, icon, side }) => {
    const entity = find(input.places, place);
    return { icon, side, name: entity.name, at: map.ofPlace(defaultLocation(entity)) };
  });
  const cards = config.journeys.map((journey, k) =>
    card(journey, k + 1, input, {
      x: CARD.gap + (k % 2) * (cardWidth + CARD.gap),
      y: HEADER + map.height + CARD.gap + Math.floor(k / 2) * (cardTall + CARD.gap),
      width: cardWidth,
      height: cardTall,
    }),
  );
  const kmPx = 1000 / map.metresPerPx;

  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${map.width} ${height}" width="${map.width}" height="${height}" font-family="Avenir Next, Nunito, Verdana, sans-serif" fill="${PALETTE.ink}">
<title>${escape(config.title)}</title>
<rect width="${map.width}" height="${height}" fill="${PALETTE.cream}"/>
${words(config.title, map.width / 2, 112, 74, 'text-anchor="middle" font-weight="700"')}
${words(config.subtitle, map.width / 2, 176, 38, `text-anchor="middle" fill="${PALETTE.brown}"`)}
<svg y="${HEADER}" width="${map.width}" height="${map.height}" viewBox="0 0 ${map.width} ${map.height}">
<image width="${map.width}" height="${map.height}" href="data:image/png;base64,${input.land.toString('base64')}"/>
<g fill="none" stroke-linecap="round" stroke-linejoin="round"><path d="${pathOf(sparse(input.journey.river.map(map.ofMetres), 4))}" stroke="${PALETTE.white}" stroke-width="13"/><path d="${pathOf(sparse(input.journey.river.map(map.ofMetres), 4))}" stroke="${PALETTE.water}" stroke-width="7"/></g>
${waters.join('\n')}
<g fill="none" stroke-linecap="round" stroke-linejoin="round">
${config.journeys.map((journey, k) => journeyLines(journey, k + 1, input, map)).join('\n')}
</g>
${spots.map((s) => placeMark(s.icon, s.at)).join('\n')}
${spots.map((s) => label(s.name, s.at, s.icon ? 44 : 30, s.side, ICON_REACH[s.icon ?? 'dot'] + 8)).join('\n')}
<path d="M40 56h${n(20 * kmPx)}" stroke="${PALETTE.ink}" stroke-width="8"/>${label('20 km', { x: 40 + 20 * kmPx, y: 56 }, 30, 'right', 16)}
</svg>
<g fill="${PALETTE.ink}">${cards.join('\n')}</g>
${words('Lines follow the easiest walk over the land. Dotted lines only join two places: nobody knows the way. Heights: NASA SRTM.', map.width / 2, height - 34, 27, `text-anchor="middle" fill="${PALETTE.brown}"`)}
</svg>
`;
}
