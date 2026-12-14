/**
 * The side panel as HTML strings, built from data alone so it can be tested without a browser.
 * Every value from the data is escaped. Links to other entities are buttons with data-open="<id>".
 */
import { BASIS_LABELS, CONFIDENCE_LABELS, confidenceOf } from './confidence.js';
import { eventsAt, eventsWith, kindOf, type Claim, type Entity, type Event, type Evidence, type Period, type Person, type Place, type Position, type World } from './data.js';
import { formatRange } from './timeline.js';

export function escapeHtml(value: unknown): string {
  return String(value).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]!);
}

const KIND_LABELS = { place: 'Place', person: 'Person', event: 'Event', period: 'Period' } as const;

function entityLink(world: World, id: string): string {
  const target = world.entities.get(id);
  const name = target?.name ?? id;
  return `<button type="button" class="entity-link" data-open="${escapeHtml(id)}">${escapeHtml(name)}</button>`;
}

function safeUrl(url: string): string | undefined {
  return /^https?:\/\//i.test(url) ? url : undefined;
}

export function renderEvidence(world: World, evidence: Evidence): string {
  if (evidence.type === 'scripture') {
    const note = evidence.note ? ` <span class="note">${escapeHtml(evidence.note)}</span>` : '';
    return `<li class="evidence scripture"><span class="tag tag-scripture">Scripture</span> <cite>${escapeHtml(evidence.ref)}</cite>${note}</li>`;
  }
  const source = world.sources.get(evidence.source);
  const parts: string[] = ['<span class="tag tag-outside">Outside Scripture</span>'];
  if (evidence.quote) parts.push(`<q>${escapeHtml(evidence.quote)}</q>`);
  if (evidence.record) parts.push(`<span class="record">Record: ${escapeHtml(evidence.record)}</span>`);
  if (source) {
    const href = safeUrl(source.url);
    const title = href ? `<a href="${escapeHtml(href)}" target="_blank" rel="noopener">${escapeHtml(source.title)}</a>` : escapeHtml(source.title);
    const section = evidence.section ? `, ${escapeHtml(evidence.section)}` : '';
    parts.push(`<span class="source-ref">${title}${section}. ${escapeHtml(source.publisher)}. License: ${escapeHtml(source.license)}.</span>`);
    if (source.attribution) parts.push(`<span class="attribution">${escapeHtml(source.attribution)}</span>`);
  } else {
    parts.push(`<span class="source-ref unknown">Source "${escapeHtml(evidence.source)}" is not in the source registry.</span>`);
  }
  if (evidence.note) parts.push(`<span class="note">${escapeHtml(evidence.note)}</span>`);
  return `<li class="evidence source" data-source="${escapeHtml(evidence.source)}">${parts.join(' ')}</li>`;
}

export function renderPosition(world: World, position: Position, role: 'default' | 'only' | 'alternative'): string {
  const level = confidenceOf(position);
  const meta: string[] = [];
  if (position.time) meta.push(`<span class="time">${escapeHtml(formatRange(position.time))}</span>`);
  if (position.location) meta.push(`<span class="location">${position.location.lat.toFixed(4)}° N, ${position.location.lon.toFixed(4)}° E</span>`);
  const roleLabel = role === 'default' ? '<span class="role">Default position: used in scenes and maps</span>' : role === 'alternative' ? '<span class="role">Alternative position</span>' : '';
  return [
    `<div class="position ${role}" data-confidence="${level}">`,
    `<p class="position-head"><span class="badge confidence-${level}">${CONFIDENCE_LABELS[level]}</span> <span class="basis">${escapeHtml(BASIS_LABELS[position.basis] ?? position.basis)}</span>${roleLabel}</p>`,
    `<p class="claim-text">${escapeHtml(position.claim)}</p>`,
    meta.length ? `<p class="meta">${meta.join(' · ')}</p>` : '',
    `<ul class="evidence-list">${position.evidence.map((e) => renderEvidence(world, e)).join('')}</ul>`,
    '</div>',
  ].join('');
}

export function renderClaim(world: World, claim: Claim): string {
  const alternatives = claim.alternatives ?? [];
  const alts = alternatives.length
    ? `<div class="alternatives"><p class="alternatives-head">Other positions (${alternatives.length})</p>${alternatives.map((a) => renderPosition(world, a, 'alternative')).join('')}</div>`
    : '';
  return `<li class="claim" data-claim="${escapeHtml(claim.id)}">${renderPosition(world, claim, alternatives.length ? 'default' : 'only')}${alts}</li>`;
}

function links(world: World, title: string, ids: string[] | undefined): string {
  if (!ids?.length) return '';
  return `<section class="related"><h3>${escapeHtml(title)}</h3><p>${ids.map((id) => entityLink(world, id)).join(' ')}</p></section>`;
}

function related(world: World, entity: Entity): string {
  const kind = kindOf(entity.id);
  if (kind === 'event') {
    const e = entity as Event;
    return [
      `<section class="related"><h3>Passages</h3><p>${e.passages.map((p) => `<cite>${escapeHtml(p)}</cite>`).join(', ')}</p></section>`,
      links(world, 'Places', e.places),
      links(world, 'People', e.participants),
      e.period ? links(world, 'Period', [e.period]) : '',
      links(world, 'Follows', e.follows),
    ].join('');
  }
  if (kind === 'place') {
    const p = entity as Place;
    return links(world, 'Events here', eventsAt(world, p.id).map((e) => e.id)) + links(world, 'Within', p.within);
  }
  if (kind === 'person') {
    const p = entity as Person;
    const rel = p.relations?.length
      ? `<section class="related"><h3>Relations</h3><ul>${p.relations.map((r) => `<li>${escapeHtml(r.type)}: ${entityLink(world, r.person)}</li>`).join('')}</ul></section>`
      : '';
    return rel + links(world, 'Events', eventsWith(world, p.id).map((e) => e.id));
  }
  const period = entity as Period;
  return `<section class="related"><h3>Time</h3><p>${escapeHtml(formatRange(period.time))}</p></section>${links(world, 'Within', period.within)}`;
}

/** The whole panel for one entity. */
export function renderPanel(world: World, entity: Entity): string {
  const kind = kindOf(entity.id);
  const sub = 'kind' in entity && typeof entity.kind === 'string' ? ` · ${escapeHtml(entity.kind.replace(/-/g, ' '))}` : '';
  const names = entity.names_original?.length
    ? `<p class="original-names">${entity.names_original.map((n) => `<span lang="${n.lang === 'hebrew' ? 'he' : n.lang === 'greek' ? 'grc' : n.lang === 'aramaic' ? 'arc' : 'la'}">${escapeHtml(n.text)}</span>${n.transliteration ? ` (${escapeHtml(n.transliteration)})` : ''}${n.strongs ? ` <small>${escapeHtml(n.strongs)}</small>` : ''}`).join(' · ')}</p>`
    : '';
  const aliases = entity.aliases?.length ? `<p class="aliases">Also: ${entity.aliases.map(escapeHtml).join(', ')}</p>` : '';
  const summary = entity.summary ? `<p class="summary">${escapeHtml(entity.summary)}</p>` : '';
  return [
    `<article class="entity" data-entity="${escapeHtml(entity.id)}">`,
    `<header><p class="kind">${KIND_LABELS[kind]}${sub}</p><h2>${escapeHtml(entity.name)}</h2>${names}${aliases}${summary}</header>`,
    `<section class="claims"><h3>Claims</h3><ol>${entity.claims.map((c) => renderClaim(world, c)).join('')}</ol></section>`,
    related(world, entity),
    '</article>',
  ].join('');
}

/** Attribution for every source the viewer can cite, plus the terrain. */
export function renderCredits(world: World, terrainAttribution: string | undefined): string {
  const used = new Set<string>();
  for (const entity of world.entities.values()) {
    for (const claim of entity.claims) {
      for (const position of [claim, ...(claim.alternatives ?? [])]) {
        for (const e of position.evidence) if (e.type === 'source') used.add(e.source);
      }
    }
  }
  const items = [...used]
    .sort()
    .map((id) => world.sources.get(id))
    .filter((s) => s !== undefined)
    .map((s) => `<li>${escapeHtml(s.attribution ?? `${s.title}, ${s.publisher} (${s.license})`)}</li>`);
  if (terrainAttribution) items.unshift(`<li>${escapeHtml(terrainAttribution)}</li>`);
  return `<ul class="credits">${items.join('')}</ul>`;
}
