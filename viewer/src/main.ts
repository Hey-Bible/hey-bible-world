import './theme.css';
import { CONFIG } from './config.js';
import { findPlace, loadWorld, type World } from './data.js';
import { escapeHtml, renderCredits, renderPanel } from './panel.js';
import { filterEvents, formatYear, yearsBetween } from './timeline.js';
import { loadTerrain } from './terrain/load.js';
import { sampleHeight } from './terrain/mosaic.js';
import { STORYBOOK } from './theme.js';
import { createViewer, type Viewer } from './viewer.js';

const $ = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;
const status = $<HTMLDivElement>('status');

function setStatus(text: string | null): void {
  status.textContent = text ?? '';
  status.hidden = text === null;
}

function openEntity(world: World, viewer: Viewer, id: string, focus: boolean): void {
  const entity = world.entities.get(id);
  if (!entity) return;
  $('panel-body').innerHTML = renderPanel(world, entity);
  $('panel').hidden = false;
  $('panel').scrollTop = 0;
  viewer.highlight(id);
  if (focus) viewer.focusEntity(entity);
}

function setupTimeline(world: World, viewer: Viewer): void {
  const years = yearsBetween(CONFIG.timeline.from, CONFIG.timeline.to);
  const from = $<HTMLInputElement>('timeline-from');
  const to = $<HTMLInputElement>('timeline-to');
  for (const input of [from, to]) {
    input.min = '0';
    input.max = String(years.length - 1);
  }
  from.value = '0';
  to.value = String(years.length - 1);
  const list = $<HTMLOListElement>('events');

  const update = () => {
    let a = Number(from.value);
    let b = Number(to.value);
    if (a > b) [a, b] = [b, a];
    const window = { from: years[a]!, to: years[b]! };
    $('timeline-range').textContent = `${formatYear(window.from)} – ${formatYear(window.to)}`;
    const entries = filterEvents(world.events, window);
    list.innerHTML = entries
      .filter((e) => e.visible)
      .map((e) => {
        const when = e.undated ? 'undated' : e.ranges.map((r) => (r.from === r.to ? formatYear(r.from) : `${formatYear(r.from)}–${formatYear(r.to)}`)).join(' or ');
        return `<li><button type="button" class="event" data-open="${escapeHtml(e.event.id)}">${escapeHtml(e.event.name)}</button> <span class="when">${escapeHtml(when)}</span></li>`;
      })
      .join('') || '<li class="empty">No events in this range.</li>';
    viewer.setActivePlaces(new Set(entries.filter((e) => e.visible).flatMap((e) => e.event.places ?? [])));
  };
  from.addEventListener('input', update);
  to.addEventListener('input', update);
  update();
}

async function main(): Promise<void> {
  const [world, terrain] = await Promise.all([
    loadWorld(CONFIG.dataBase),
    loadTerrain(CONFIG.terrainTileJson, (done, total) => setStatus(`Loading terrain… ${done}/${total} tiles`)),
  ]);
  setStatus('Building terrain…');
  await new Promise((r) => requestAnimationFrame(r));

  const viewer = createViewer({
    stage: $('stage'),
    labels: $('labels'),
    mosaic: terrain.mosaic,
    tileJson: terrain.tileJson,
    world,
    theme: STORYBOOK,
    stride: CONFIG.meshStride,
    exaggeration: CONFIG.verticalExaggeration.default,
    onSelect: (id) => openEntity(world, viewer, id, false),
  });

  // Entity links anywhere on the page: markers, panel links and the event list.
  document.addEventListener('click', (event) => {
    const target = (event.target as HTMLElement).closest<HTMLElement>('[data-open]');
    if (target?.dataset.open) openEntity(world, viewer, target.dataset.open, !target.classList.contains('marker'));
  });
  $('panel-close').addEventListener('click', () => {
    $('panel').hidden = true;
    viewer.highlight(null);
  });

  const exaggeration = $<HTMLInputElement>('exaggeration');
  exaggeration.min = String(CONFIG.verticalExaggeration.min);
  exaggeration.max = String(CONFIG.verticalExaggeration.max);
  exaggeration.value = String(CONFIG.verticalExaggeration.default);
  const showExaggeration = () => ($('exaggeration-value').textContent = `${Number(exaggeration.value).toFixed(1)}×`);
  showExaggeration();
  exaggeration.addEventListener('input', () => {
    viewer.setExaggeration(Number(exaggeration.value));
    showExaggeration();
  });

  $('reset').addEventListener('click', () => viewer.resetView());
  $('credits-toggle').addEventListener('click', () => ($('credits').hidden = !$('credits').hidden));
  $('credits-close').addEventListener('click', () => ($('credits').hidden = true));
  $('credits-body').innerHTML = renderCredits(world, terrain.tileJson.attribution);

  const fly = $<HTMLButtonElement>('fly');
  const from = findPlace(world, CONFIG.journey.from.ids, CONFIG.journey.from.names);
  const to = findPlace(world, CONFIG.journey.to.ids, CONFIG.journey.to.names);
  if (from && to) {
    fly.disabled = false;
    fly.addEventListener('click', () => {
      document.body.dataset.flight = 'flying';
      fly.disabled = true;
      viewer.flyBetween(from, to, CONFIG.journey.seconds, () => {
        document.body.dataset.flight = 'done';
        fly.disabled = false;
        openEntity(world, viewer, to.id, false);
      });
    });
  } else {
    fly.title = 'The data build has no located Nazareth and Bethlehem yet.';
  }

  setupTimeline(world, viewer);
  setStatus(null);
  document.body.dataset.state = 'ready';

  // A small hook for the browser smoke test and for debugging in the console.
  (window as unknown as { __world: unknown }).__world = {
    entities: world.entities.size,
    heightAt: (lon: number, lat: number) => sampleHeight(terrain.mosaic, lon, lat),
    triangles: viewer.triangleCount(),
  };
}

main().catch((error: Error) => {
  console.error(error);
  document.body.dataset.state = 'error';
  setStatus(`Could not load the world: ${error.message}`);
});

