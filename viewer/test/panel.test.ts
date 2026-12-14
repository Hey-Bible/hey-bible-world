import { describe, expect, it } from 'vitest';
import type { Entity } from '../src/data.js';
import { escapeHtml, renderCredits, renderEvidence, renderPanel } from '../src/panel.js';
import { fixtureWorld } from './fixture.js';

const world = fixtureWorld();
const panel = (id: string) => renderPanel(world, world.entities.get(id)!);

describe('renderPanel', () => {
  it('shows each claim with its confidence and basis', () => {
    const html = panel('place.bethlehem-judah');
    expect(html).toContain('<h2>Bethlehem</h2>');
    expect(html).toContain('Place · settlement');
    expect(html).toMatch(/High confidence<\/span> <span class="basis">Scholarly consensus/);
    expect(html).toMatch(/Medium confidence<\/span> <span class="basis">Most scholars; a minority disagrees/);
  });

  it('marks the default position and lists alternatives with their own confidence', () => {
    const html = panel('place.bethlehem-judah');
    expect(html).toContain('Default position: used in scenes and maps');
    expect(html).toContain('Other positions (1)');
    const alt = html.slice(html.indexOf('<div class="position alternative"'));
    expect(alt).toContain('data-confidence="low"');
    expect(alt).toContain('Low confidence');
    expect(alt).toContain('Tradition');
    expect(alt).toContain('Born in a cave near the village');
    expect(alt).toContain('31.7043° N, 35.2078° E');
  });

  it('cites sources with registry attribution and escapes quotes', () => {
    const html = panel('place.bethlehem-judah');
    expect(html).toContain('<q>a certain cave &lt;near&gt; the village</q>');
    expect(html).toContain('Justin Martyr, Dialogue with Trypho</a>, 78. CCEL. License: public-domain.');
    expect(html).toContain('<span class="attribution">Justin Martyr, Dialogue with Trypho (public domain).</span>');
    expect(html).toContain('Outside Scripture');
  });

  it('labels scripture evidence', () => {
    expect(renderEvidence(world, { type: 'scripture', ref: 'Luke 2:7' })).toContain('<span class="tag tag-scripture">Scripture</span> <cite>Luke 2:7</cite>');
  });

  it('flags a source missing from the registry', () => {
    expect(renderEvidence(world, { type: 'source', source: 'nowhere', quote: 'x' })).toContain('is not in the source registry');
  });

  it('refuses non-http source links', () => {
    const w = fixtureWorld();
    w.sources.set('bad', { id: 'bad', title: 'Bad', publisher: 'P', url: 'javascript:alert(1)', license: 'CC0-1.0' });
    expect(renderEvidence(w, { type: 'source', source: 'bad', record: 'r' })).not.toContain('href');
  });

  it('links an event to its places and people, with dates and alternatives', () => {
    const html = panel('event.journey');
    expect(html).toContain('<cite>Luke 2:1-5</cite>');
    expect(html).toContain('data-open="place.nazareth">Nazareth</button>');
    expect(html).toContain('data-open="person.mary">Mary</button>');
    expect(html).toContain('Disputed');
    expect(html).toContain('c. 7–4 BC');
    expect(html).toContain('AD 6');
  });

  it('lists the events at a place', () => {
    const html = panel('place.nazareth');
    expect(html).toContain('Events here');
    expect(html).toContain('data-open="event.return"');
  });

  it('shows an unknown linked id as itself', () => {
    const e: Entity = { id: 'event.x', name: 'X', passages: ['Luke 1:1'], places: ['place.gone'], claims: [] };
    expect(renderPanel(world, e)).toContain('data-open="place.gone">place.gone</button>');
  });

  it('escapes names', () => {
    expect(escapeHtml(`<b a="1">'&`)).toBe('&lt;b a=&quot;1&quot;&gt;&#39;&amp;');
  });
});

describe('renderCredits', () => {
  it('credits the terrain and every cited source once', () => {
    const html = renderCredits(world, 'Elevation: SRTM, public domain.');
    expect(html.indexOf('SRTM')).toBeLessThan(html.indexOf('Justin'));
    expect(html.match(/<li>/g)).toHaveLength(3);
    expect(html).toContain('Bible Geocoding Data, OpenBible.info (CC-BY-4.0)');
  });
});
