// Browser smoke test for the viewer: terrain renders, the guided flight runs, and Bethlehem's
// panel lists its claims with confidence levels and alternatives.
//
//   npm run viewer:data -- --data test/fixtures/viewer && npm run viewer:build
//   npm run viewer:smoke -- [--url http://localhost:4173/] [--screenshots <dir>]
//
// Without --url it serves viewer/dist with `vite preview`. Needs a Playwright Chromium
// (npx playwright install chromium).
import { spawn } from 'node:child_process';
import { mkdir } from 'node:fs/promises';
import { join } from 'node:path';
import { chromium } from 'playwright';

const args = process.argv.slice(2);
const option = (name) => (args.includes(name) ? args[args.indexOf(name) + 1] : undefined);
const shots = option('--screenshots');
let url = option('--url');
let server;

function check(condition, message) {
  if (!condition) throw new Error(`✗ ${message}`);
  console.log(`✓ ${message}`);
}

async function startPreview() {
  server = spawn('npx', ['vite', 'preview', 'viewer', '--port', '4173', '--strictPort'], { stdio: ['ignore', 'pipe', 'inherit'] });
  await new Promise((resolve, reject) => {
    server.stdout.on('data', (d) => d.toString().includes('4173') && resolve());
    server.on('exit', (code) => reject(new Error(`vite preview exited with ${code}`)));
  });
  return 'http://localhost:4173/';
}

const browser = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
try {
  url ??= await startPreview();
  const page = await browser.newPage({ viewport: { width: 1400, height: 900 } });
  const errors = [];
  page.on('pageerror', (e) => errors.push(e.message));
  page.on('console', (m) => m.type() === 'error' && errors.push(m.text()));
  if (shots) await mkdir(shots, { recursive: true });

  await page.goto(url);
  await page.waitForFunction(() => document.body.dataset.state !== 'loading', null, { timeout: 120_000 });
  check((await page.evaluate(() => document.body.dataset.state)) === 'ready', 'viewer loaded');

  const stats = await page.evaluate(() => {
    const w = window.__world;
    return { triangles: w.triangles, bethlehem: w.heightAt(35.2024, 31.7054), nazareth: w.heightAt(35.2978, 32.7021), jerusalem: w.heightAt(35.2354, 31.778) };
  });
  console.log(`  terrain: ${stats.triangles} triangles; Bethlehem ${stats.bethlehem.toFixed(1)} m, Nazareth ${stats.nazareth.toFixed(1)} m, Jerusalem ${stats.jerusalem.toFixed(1)} m (z10 tiles)`);
  check(stats.triangles > 10_000, 'terrain mesh has triangles');
  check(Math.abs(stats.bethlehem - 783.4) < 15 && Math.abs(stats.nazareth - 350.5) < 15 && Math.abs(stats.jerusalem - 747.8) < 15, 'z10 tile heights match the terrain build within 15 m');

  // The canvas has drawn terrain colours, not just the background.
  const painted = await page.evaluate(() => {
    const c = document.querySelector('#stage canvas');
    const g = c.getContext('webgl2') ?? c.getContext('webgl');
    const px = new Uint8Array(4);
    let terrain = 0;
    for (let i = 1; i < 10; i++) {
      g.readPixels(Math.floor((c.width * i) / 10), Math.floor(c.height / 2), 1, 1, g.RGBA, g.UNSIGNED_BYTE, px);
      if (Math.abs(px[0] - 0xf6) + Math.abs(px[1] - 0xe7) + Math.abs(px[2] - 0xc8) > 12) terrain++;
    }
    return terrain;
  });
  check(painted >= 3, `terrain is drawn on the canvas (${painted}/9 samples differ from the sky)`);
  if (shots) await page.screenshot({ path: join(shots, '1-overview.png') });

  // Vertical exaggeration redraws the terrain.
  const before = await page.locator('#stage canvas').screenshot();
  await page.locator('#exaggeration').fill('5');
  await page.waitForTimeout(1500);
  const after = await page.locator('#stage canvas').screenshot();
  check((await page.locator('#exaggeration-value').textContent()) === '5.0×' && !before.equals(after), 'vertical exaggeration changes the terrain');
  await page.locator('#exaggeration').fill('2.5');

  await page.click('#fly');
  await page.waitForTimeout(6000);
  check((await page.evaluate(() => document.body.dataset.flight)) === 'flying', 'fly button starts the flight');
  if (shots) await page.screenshot({ path: join(shots, '2-flight.png') });
  await page.waitForFunction(() => document.body.dataset.flight === 'done', null, { timeout: 60_000 });
  check(true, 'flight reached Bethlehem');

  // Click the Bethlehem marker itself.
  await page.click('#panel-close');
  await page.locator('button.marker:not(.alternative)', { hasText: /^Bethlehem$/ }).click();
  const panel = page.locator('#panel');
  await panel.waitFor({ state: 'visible' });
  check((await panel.locator('h2').first().textContent()) === 'Bethlehem', 'clicking Bethlehem opens its panel');
  const cave = panel.locator('.position.alternative', { hasText: 'cave' });
  check((await cave.count()) === 1, 'the cave tradition is listed as an alternative');
  check((await cave.locator('.badge').textContent()) === 'Low confidence', 'the cave tradition is marked low confidence');
  check((await cave.locator('.source-ref').textContent()).includes('Justin Martyr'), 'the cave tradition cites Justin Martyr from the registry');
  check((await panel.locator('.badge').count()) >= 4, 'every claim shows a confidence badge');
  if (shots) await page.screenshot({ path: join(shots, '3-bethlehem-panel.png') });

  // Timeline: narrowing to AD years hides events dated only BC but keeps the census alternative.
  await page.evaluate(() => {
    const from = document.getElementById('timeline-from');
    from.value = from.max - 6;
    from.dispatchEvent(new Event('input'));
  });
  const listed = await page.locator('#events button.event').allTextContents();
  console.log(`  events listed for ${await page.locator('#timeline-range').textContent()}: ${listed.join(', ') || 'none'}`);
  check(!listed.includes('The return to Nazareth'), 'timeline filters events');

  check(errors.length === 0, `no page errors${errors.length ? `: ${errors.join('; ')}` : ''}`);
} finally {
  await browser.close();
  server?.kill();
}
