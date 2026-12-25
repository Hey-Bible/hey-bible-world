import { createHash } from 'node:crypto';
import { mkdir, readFile, rm, writeFile } from 'node:fs/promises';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { stringify } from 'yaml';
import { describe, expect, it } from 'bun:test';
import { buildTerrain, tilesEndpoint, writeTerrain, type TerrainInputs } from '../src/terrain/build.js';
import { parseConfig, parseCorrections, type TerrainConfig } from '../src/terrain/config.js';
import { applyCorrections, type Correction } from '../src/terrain/corrections.js';
import { readGeoTiff } from '../src/terrain/geotiff.js';
import { blockAverage, mosaic, pyramid, sample, type BBox, type SourceTile } from '../src/terrain/grid.js';
import { loadTerrainInputs } from '../src/terrain/load.js';
import { locate } from '../src/terrain/places.js';
import { decodeTerrarium, encodeTerrarium, latToTileY, lonToTileX, tileRange, tileYToLat } from '../src/terrain/tiles.js';
import { sampleWith } from './helpers.js';
import { decodePng, writeTinyGeoTiff } from './terrain-fixture.js';

const REPO_ROOT = fileURLToPath(new URL('..', import.meta.url));

/*
 * The fixture: four 1 x 1 degree tiles covering 34-36E, 31-33N at 0.1 degree (11 x 11 pixels each,
 * pixel-is-point like SRTM, sharing their edge rows and columns). Elevation is a plane,
 * e = 100 * (lon - 34) / 0.1 + 10 * (lat - 31) / 0.1, so bilinear sampling and block averaging
 * reproduce it exactly anywhere and every expected value can be computed by hand.
 */
const PPD = 10;
const plane = (lon: number, lat: number) => 1000 * (lon - 34) + 100 * (lat - 31);

function fixtureTile(west: number, north: number, rasterType: 1 | 2 = 2, poke?: (values: Int16Array) => void): Uint8Array {
  const values = new Int16Array(11 * 11);
  for (let j = 0; j < 11; j++) {
    for (let i = 0; i < 11; i++) values[j * 11 + i] = Math.round(plane(west + i / PPD, north - j / PPD));
  }
  poke?.(values);
  const half = rasterType === 1 ? 0.05 : 0;
  return writeTinyGeoTiff({ width: 11, height: 11, res: 0.1, tieLon: west - half, tieLat: north + half, values, rasterType });
}

const TILE_CORNERS: [string, number, number][] = [
  ['n31e034.tif', 34, 32],
  ['n31e035.tif', 35, 32],
  ['n32e034.tif', 34, 33],
  ['n32e035.tif', 35, 33],
];

async function fixtureTiles(): Promise<SourceTile[]> {
  return Promise.all(TILE_CORNERS.map(([name, w, n]) => readGeoTiff(name, fixtureTile(w, n))));
}

const BBOX: BBox = { west: 34.5, south: 31.2, east: 35.6, north: 32.9 };

const CONFIG: TerrainConfig = {
  source: 'fixture-dem',
  tiles: TILE_CORNERS.map(([name]) => name),
  bbox: BBOX,
  heightmap: { step: 2 },
  web_tiles: { min_zoom: 6, max_zoom: 8, tile_size: 256, encoding: 'terrarium' },
};

const correction = (overrides: Partial<Correction>): Correction => ({
  id: 'test',
  name: 'Test',
  claim: 'A test correction.',
  basis: 'single-source',
  evidence: [{ type: 'source', source: 'fixture-dem', record: 'x' }],
  area: { bbox: { west: 35.0, south: 32.0, east: 35.2, north: 32.1 } },
  operation: { type: 'ignore' },
  ...overrides,
});

async function inputs(overrides: Partial<TerrainInputs> = {}): Promise<TerrainInputs> {
  return {
    config: CONFIG,
    configText: stringify(CONFIG),
    corrections: [],
    correctionsText: 'corrections: []\n',
    tiles: await fixtureTiles(),
    sourceFiles: [],
    attribution: 'Fixture.',
    places: [],
    ...overrides,
  };
}

describe('readGeoTiff', () => {
  it('reads a pixel-is-point tile with its first pixel centre on the tiepoint', async () => {
    const tile = await readGeoTiff('t', fixtureTile(35, 32));
    expect(tile).toMatchObject({ ppd: 10, col0: 350, row0: 320, width: 11, height: 11, nodata: -32768 });
    expect(tile.values[0]).toBe(plane(35, 32));
    expect(tile.values[11 + 2]).toBe(Math.round(plane(35.2, 31.9)));
  });

  it('shifts a pixel-is-area tiepoint by half a pixel to the first pixel centre', async () => {
    const tile = await readGeoTiff('t', fixtureTile(35, 32, 1));
    expect(tile).toMatchObject({ col0: 350, row0: 320 });
  });
});

describe('mosaic', () => {
  it('clips the four tiles to the bbox at their own resolution, across the tile seams', async () => {
    const grid = mosaic(await fixtureTiles(), BBOX);
    expect(grid).toMatchObject({ width: 12, height: 18, lon0: 34.5, lat0: 32.9, step: 0.1 });
    for (let j = 0; j < grid.height; j++) {
      for (let i = 0; i < grid.width; i++) {
        expect(grid.data[j * grid.width + i]).toBeCloseTo(plane(34.5 + i / 10, 32.9 - j / 10), 3);
      }
    }
  });

  it('refuses a bbox the tiles do not cover', async () => {
    const tiles = (await fixtureTiles()).filter((t) => t.name !== 'n31e035.tif');
    expect(() => mosaic(tiles, BBOX)).toThrow(/do not cover the bbox: 48 pixel/);
  });

  it('refuses voids (nodata) inside the bbox', async () => {
    const tiles = await fixtureTiles();
    tiles[0] = await readGeoTiff('n31e034.tif', fixtureTile(34, 32, 2, (v) => (v[5 * 11 + 7] = -32768)));
    expect(() => mosaic(tiles, BBOX)).toThrow(/1 nodata pixel/);
  });

  it('fills a nodata pixel on a seam from the neighbouring tile, whatever the tile order', async () => {
    const tiles = await fixtureTiles();
    // Row 0 of n31e034 is lat 32.0, which n32e034 also covers in its last row.
    tiles[0] = await readGeoTiff('n31e034.tif', fixtureTile(34, 32, 2, (v) => (v[7] = -32768)));
    const grid = mosaic(tiles, BBOX);
    expect(grid.data[9 * grid.width + 2]).toBeCloseTo(plane(34.7, 32.0), 3);
  });

  it('refuses a bbox edge between pixel centres', async () => {
    const tiles = await fixtureTiles();
    expect(() => mosaic(tiles, { ...BBOX, west: 34.55 })).toThrow(/bbox west \(34.55\) does not fall on a source pixel centre/);
  });
});

describe('sampling and averaging', () => {
  it('samples bilinearly, which reproduces a plane exactly', async () => {
    const grid = mosaic(await fixtureTiles(), BBOX);
    for (const [lon, lat] of [
      [35.2024, 31.7054],
      [34.5, 32.9],
      [35.6, 31.2],
      [35.03, 32.0],
    ] as const) {
      expect(sample(grid, lon, lat)).toBeCloseTo(plane(lon, lat), 2);
    }
  });

  it('averages blocks and moves the first pixel centre to the middle of its block', async () => {
    const grid = mosaic(await fixtureTiles(), BBOX);
    const half = blockAverage(grid, 2);
    expect(half).toMatchObject({ width: 6, height: 9, step: 0.2 });
    expect(half.lon0).toBeCloseTo(34.55, 9);
    expect(half.lat0).toBeCloseTo(32.85, 9);
    expect(half.data[0]).toBeCloseTo(plane(34.55, 32.85), 3);
    const levels = pyramid(grid, 5);
    expect(levels.map((l) => [l.width, l.height])).toEqual([
      [12, 18],
      [6, 9],
      [3, 4],
    ]);
  });
});

describe('corrections', () => {
  it('flattens the pixels inside a bbox and leaves the rest alone', async () => {
    const grid = mosaic(await fixtureTiles(), BBOX);
    const before = Float32Array.from(grid.data);
    const [report] = applyCorrections(grid, [correction({ operation: { type: 'flatten-to', elevation_m: -5 } })]);
    // lon 35.0, 35.1, 35.2 x lat 32.1, 32.0 = 6 pixels.
    expect(report).toEqual({
      id: 'test',
      operation: 'flatten-to',
      pixels: 6,
      before: { min: 1100, max: 1310 },
      after: { min: -5, max: -5 },
    });
    let changed = 0;
    for (let k = 0; k < before.length; k++) if (grid.data[k] !== before[k]) changed++;
    expect(changed).toBe(6);
    expect(sample(grid, 35.1, 32.05)).toBe(-5);
  });

  it('fills a polygon with the mean of the pixels around it', async () => {
    const grid = mosaic(await fixtureTiles(), BBOX);
    // A diamond around the single pixel centre (35.1, 32.0). Its four neighbours average to the
    // plane's value at the centre.
    const area = { polygon: [[35.05, 32.0], [35.1, 32.05], [35.15, 32.0], [35.1, 31.95]] as [number, number][] };
    const [report] = applyCorrections(grid, [correction({ area, operation: { type: 'boundary-mean' } })]);
    expect(report!.pixels).toBe(1);
    expect(report!.after!.min).toBeCloseTo(plane(35.1, 32.0), 3);
  });

  it('changes nothing for an ignore entry, but still reports the area', async () => {
    const grid = mosaic(await fixtureTiles(), BBOX);
    const before = Float32Array.from(grid.data);
    const [report] = applyCorrections(grid, [correction({})]);
    expect(report!.pixels).toBe(6);
    expect(report!.after).toEqual(report!.before);
    expect(grid.data).toEqual(before);
  });

  it('validates the corrections file against its schema', () => {
    const valid = stringify({ corrections: [correction({ operation: { type: 'flatten-to', elevation_m: -390 } })] });
    expect(parseCorrections(valid)).toHaveLength(1);
    expect(() => parseCorrections(stringify({ corrections: [correction({ evidence: [] })] }))).toThrow(/evidence/);
    expect(() => parseCorrections(stringify({ corrections: [{ ...correction({}), operation: { type: 'raise' } }] }))).toThrow(
      /operation/,
    );
    expect(() => parseCorrections(stringify({ corrections: [{ ...correction({}), confidence: 'high' }] }))).toThrow(/confidence/);
    expect(() => parseCorrections(stringify({ corrections: [correction({}), correction({})] }))).toThrow(/duplicate correction id "test"/);
  });

  it('accepts the committed terrain/config.yaml and terrain/corrections.yaml', async () => {
    const config = parseConfig(await readFile(join(REPO_ROOT, 'terrain', 'config.yaml'), 'utf8'));
    expect(config.source).toBe('srtm-gl1');
    parseCorrections(await readFile(join(REPO_ROOT, 'terrain', 'corrections.yaml'), 'utf8'));
  });
});

describe('web tiles', () => {
  it('round-trips Terrarium encoding to 1/256 m', () => {
    const rgba = new Uint8Array(4);
    for (const e of [-428, -0.3, 0, 783.42, 1246]) {
      encodeTerrarium(e, rgba, 0);
      expect(Math.abs(decodeTerrarium(rgba[0]!, rgba[1]!, rgba[2]!) - e)).toBeLessThanOrEqual(1 / 512);
    }
  });

  it('finds the XYZ tiles that cover the bbox', () => {
    expect(lonToTileX(-180, 3)).toBe(0);
    expect(lonToTileX(0, 3)).toBe(4);
    expect(latToTileY(0, 3)).toBeCloseTo(4, 12);
    expect(latToTileY(85.0511287798, 0)).toBeCloseTo(0, 9);
    // Jerusalem: x = 2448.90, y = 1666.33 at zoom 12 (checked with an independent Python script).
    expect(Math.floor(lonToTileX(35.2354, 12))).toBe(2448);
    expect(Math.floor(latToTileY(31.778, 12))).toBe(1666);
    expect(tileYToLat(latToTileY(31.778, 12), 12)).toBeCloseTo(31.778, 9);
    expect(tileRange({ west: 34.7, south: 31.4, east: 35.8, north: 33.0 }, 8)).toEqual({ z: 8, minX: 152, maxX: 153, minY: 103, maxY: 104 });
  });
});

describe('buildTerrain', () => {
  it('writes the same bytes on every run', async () => {
    const first = buildTerrain(await inputs());
    const second = buildTerrain(await inputs());
    expect([...second.files.keys()].sort()).toEqual([...first.files.keys()].sort());
    for (const [path, body] of first.files) expect(second.files.get(path)!.equals(body), path).toBe(true);
    expect(second.manifest.digest).toBe(first.manifest.digest);
  });

  it('lists every output in the manifest with its hash', async () => {
    const { files, manifest } = buildTerrain(await inputs());
    expect(Object.keys(manifest.outputs)).toEqual([...files.keys()].filter((p) => p !== 'manifest.json').sort());
    for (const [path, entry] of Object.entries(manifest.outputs)) {
      expect(createHash('sha256').update(files.get(path)!).digest('hex')).toBe(entry.sha256);
    }
    expect(files.has('tiles/tiles.json')).toBe(true);
    expect(manifest.web_tiles.zooms.map((z) => z.z)).toEqual([6, 7, 8]);
  });

  it('writes absolute tile endpoints in tiles.json when given a base URL', async () => {
    const tilejson = (b: ReturnType<typeof buildTerrain>) => JSON.parse(b.files.get('tiles/tiles.json')!.toString());
    expect(tilejson(buildTerrain(await inputs())).tiles).toEqual(['{z}/{x}/{y}.png']);
    const built = buildTerrain(await inputs(), { tilesBaseUrl: 'https://cdn.example/terrain/tiles/' });
    expect(tilejson(built).tiles).toEqual(['https://cdn.example/terrain/tiles/{z}/{x}/{y}.png']);
  });

  it('refuses a tiles base URL that is not an absolute http(s) URL', () => {
    expect(() => tilesEndpoint('/terrain/tiles')).toThrow('is not an absolute URL');
    expect(() => tilesEndpoint('file:///tmp/tiles')).toThrow('must be an http or https URL');
    expect(() => tilesEndpoint('https://cdn.example/tiles?v=1')).toThrow('must not have a query or fragment');
    expect(() => tilesEndpoint('https://cdn.example/tiles?')).toThrow('must not have a query or fragment');
    expect(() => tilesEndpoint('https://cdn.example/tiles#')).toThrow('must not have a query or fragment');
    expect(() => tilesEndpoint('https://user:pw@cdn.example/tiles')).toThrow('must not have credentials');
  });

  it('percent-encodes the tiles base URL path', () => {
    expect(tilesEndpoint('https://cdn.example/my tiles/')).toBe('https://cdn.example/my%20tiles/{z}/{x}/{y}.png');
    expect(tilesEndpoint('https://cdn.example')).toBe('https://cdn.example/{z}/{x}/{y}.png');
  });

  it('changes the outputs, and records it, when a correction changes the terrain', async () => {
    const base = buildTerrain(await inputs());
    const corrected = buildTerrain(await inputs({ corrections: [correction({ operation: { type: 'flatten-to', elevation_m: 0 } })] }));
    expect(corrected.manifest.digest).not.toBe(base.manifest.digest);
    expect(corrected.manifest.corrections).toEqual([expect.objectContaining({ id: 'test', pixels: 6 })]);
    const ignored = buildTerrain(await inputs({ corrections: [correction({})] }));
    expect(ignored.manifest.outputs['heightmap.png']).toEqual(base.manifest.outputs['heightmap.png']);
  });

  it('writes a 16-bit heightmap whose sidecar decodes it back to metres', async () => {
    const { files } = buildTerrain(await inputs());
    const sidecar = JSON.parse(files.get('heightmap.json')!.toString());
    const png = decodePng(files.get('heightmap.png')!);
    expect(png).toMatchObject({ width: 6, height: 9, bitDepth: 16, colorType: 0 });
    expect(sidecar).toMatchObject({ width: 6, height: 9, pixel_size_deg: 0.2 });
    const { min, max } = sidecar.elevation_m;
    // Pixel (2, 4) averages 2 x 2 source pixels centred on (34.95, 32.05).
    const value = png.pixels.readUInt16BE((4 * 6 + 2) * 2);
    expect(min + (value / 65535) * (max - min)).toBeCloseTo(plane(34.95, 32.05), 1);
    expect(sidecar.blender.displace_strength_m).toBeCloseTo(max - min, 2);
  });

  it('writes opaque Terrarium tiles that decode to the terrain, and repeat the edge elevation outside the bbox', async () => {
    const { files } = buildTerrain(await inputs());
    const z = 8;
    const x = Math.floor(lonToTileX(35.2, z));
    const y = Math.floor(latToTileY(32.0, z));
    const tile = decodePng(files.get(`tiles/${z}/${x}/${y}.png`)!);
    expect(tile).toMatchObject({ width: 256, height: 256, bitDepth: 8, colorType: 6 });
    const px = Math.floor((lonToTileX(35.2, z) - x) * 256);
    const py = Math.floor((latToTileY(32.0, z) - y) * 256);
    const o = (py * 256 + px) * 4;
    expect(tile.pixels[o + 3]).toBe(255);
    // Within a pixel of the point: the plane rises 1 m per 0.001 degree of longitude.
    expect(Math.abs(decodeTerrarium(tile.pixels[o]!, tile.pixels[o + 1]!, tile.pixels[o + 2]!) - plane(35.2, 32.0))).toBeLessThan(5);
    // The tile's last column is east of 35.6.
    expect(Math.floor(lonToTileX(35.6, z))).toBe(x);
    const e = (py * 256 + 255) * 4;
    expect(tile.pixels[e + 3]).toBe(255);
    for (let k = 3; k < tile.pixels.length; k += 4) expect(tile.pixels[k]).toBe(255);
    expect(Math.abs(decodeTerrarium(tile.pixels[e]!, tile.pixels[e + 1]!, tile.pixels[e + 2]!) - plane(35.6, 32.0))).toBeLessThan(5);
  });
});

describe('placement', () => {
  const NAZARETH = { lon: 35.2978, lat: 32.7021 };
  const JERUSALEM = { lon: 35.2354, lat: 31.778 };
  const BETHLEHEM = { lon: 35.2024, lat: 31.7054 };

  it('puts a known point on the expected heightmap pixel, tile and elevation', async () => {
    const grid = mosaic(await fixtureTiles(), BBOX);
    const frame = { bbox: BBOX, grid, heightmap: grid, tileZoom: 12, tileSize: 256 };
    // (35.1, 32.0) is pixel (6, 9): 6 columns east of 34.5 and 9 rows south of 32.9.
    expect(locate(frame, 35.1, 32.0)).toMatchObject({
      inside: true,
      elevation_m: 1200,
      heightmap: { x: 6, y: 9, u: 0.541667, v: 0.527778 },
    });
    expect(locate(frame, 34.0, 32.0)).toMatchObject({ inside: false, elevation_m: null, heightmap: null });
  });

  it('clamps u and v to the heightmap image for a point on the bbox edge the heightmap drops', async () => {
    const grid = mosaic(await fixtureTiles(), BBOX);
    // 13 x 18 source pixels average to 6 x 9: the 13th column, at 35.7, is dropped.
    const heightmap = blockAverage(mosaic(await fixtureTiles(), { ...BBOX, east: 35.7 }), 2);
    const frame = { bbox: { ...BBOX, east: 35.7 }, grid, heightmap, tileZoom: 12, tileSize: 256 };
    const p = locate(frame, 35.7, 31.2);
    expect(p.inside).toBe(true);
    // x = 5.75 would give u = 6.25 / 6 without the clamp.
    expect(p.heightmap).toMatchObject({ x: 5.75, u: 1 });
  });

  it('places Nazareth, Jerusalem and Bethlehem inside the real bbox, in the right order', async () => {
    const config = parseConfig(await readFile(join(REPO_ROOT, 'terrain', 'config.yaml'), 'utf8'));
    // The fixture tiles cover the real bbox (its edges are on the 0.1 degree grid too).
    const grid = mosaic(await fixtureTiles(), config.bbox);
    const frame = { bbox: config.bbox, grid, heightmap: grid, tileZoom: config.web_tiles.max_zoom, tileSize: 256 };
    const [n, j, b] = [NAZARETH, JERUSALEM, BETHLEHEM].map((p) => locate(frame, p.lon, p.lat));
    for (const p of [n, j, b]) expect(p!.inside).toBe(true);
    // x = (lon - 34.7) / 0.1, y = (33.0 - lat) / 0.1.
    expect(b!.heightmap).toMatchObject({ x: 5.02, y: 12.95 });
    expect(j!.heightmap).toMatchObject({ x: 5.35, y: 12.22 });
    expect(n!.heightmap).toMatchObject({ x: 5.98, y: 2.98 });
    // Nazareth is about 100 km north of Jerusalem, and Bethlehem about 9 km south of it.
    expect(j!.heightmap!.y - n!.heightmap!.y).toBeCloseTo((NAZARETH.lat - JERUSALEM.lat) * 10, 1);
    expect(b!.heightmap!.y).toBeGreaterThan(j!.heightmap!.y);
    expect(j!.tile).toMatchObject({ z: 12, x: 2448, y: 1666 });
  });

  it('builds places.json from the data graph, with the default position and the alternatives', async () => {
    const root = await sampleWith({
      'data/places/nazareth.yaml': stringify({
        id: 'place.nazareth',
        name: 'Nazareth',
        kind: 'settlement',
        claims: [
          {
            id: 'location',
            claim: 'Test',
            basis: 'scholarly-consensus',
            location: NAZARETH,
            evidence: [{ type: 'scripture', ref: 'Luke 2:4' }],
            alternatives: [{ claim: 'Elsewhere', basis: 'single-source', location: { lat: 40, lon: 20 }, evidence: [{ type: 'scripture', ref: 'Luke 2:4' }] }],
          },
        ],
      }),
    });
    await writeFixtureRepo(root);
    const { files } = buildTerrain(await loadTerrainInputs(root));
    const { places } = JSON.parse(files.get('places.json')!.toString());
    expect(places.map((p: { id: string }) => p.id)).toEqual(['place.bethlehem-judah', 'place.nazareth']);
    expect(places[0].positions).toEqual([
      expect.objectContaining({ claim: 'location', inside: true, elevation_m: Number(plane(BETHLEHEM.lon, BETHLEHEM.lat).toFixed(1)) }),
    ]);
    expect(places[1].positions).toEqual([
      expect.objectContaining({ claim: 'location', inside: true }),
      expect.objectContaining({ claim: 'location', alternative: 0, inside: false, elevation_m: null }),
    ]);
  });
});

/** Writes a registry, cached tiles and terrain config for the fixture into a sample root. */
async function writeFixtureRepo(root: string): Promise<void> {
  const files = TILE_CORNERS.map(([name, w, n]) => ({ name, bytes: fixtureTile(w, n) }));
  await mkdir(join(root, 'sources', 'cache', 'fixture-dem'), { recursive: true });
  for (const f of files) await writeFile(join(root, 'sources', 'cache', 'fixture-dem', f.name), f.bytes);
  await writeFile(
    join(root, 'sources', 'registry.yaml'),
    stringify({
      sources: [
        {
          id: 'fixture-dem',
          title: 'Fixture DEM',
          publisher: 'Tests',
          url: 'https://example.org/',
          status: 'imported',
          license: 'public-domain',
          license_verified: 'Synthetic test data',
          attribution: 'Fixture.',
          used_for: 'Tests.',
          files: files.map((f) => ({
            name: f.name,
            url: `https://example.org/${f.name}`,
            sha256: createHash('sha256').update(f.bytes).digest('hex'),
            bytes: f.bytes.length,
          })),
        },
      ],
    }),
  );
  await mkdir(join(root, 'terrain'), { recursive: true });
  await writeFile(join(root, 'terrain', 'config.yaml'), stringify(CONFIG));
  await writeFile(join(root, 'terrain', 'corrections.yaml'), 'corrections: []\n');
}

describe('writeTerrain', () => {
  it('refuses to replace a directory that is not empty and is not an earlier terrain build', async () => {
    const root = await sampleWith();
    const build = buildTerrain(await inputs());
    await writeFile(join(root, 'keep.txt'), 'precious');
    await expect(writeTerrain(root, build)).rejects.toThrow(/refusing to replace it/);
    expect(await readFile(join(root, 'keep.txt'), 'utf8')).toBe('precious');
  });

  it('writes into a missing directory and replaces an earlier build', async () => {
    const root = await sampleWith();
    const out = join(root, 'out', 'terrain');
    const build = buildTerrain(await inputs());
    await writeTerrain(out, build);
    await writeFile(join(out, 'stale.txt'), 'old');
    await writeTerrain(out, build);
    await expect(readFile(join(out, 'stale.txt'))).rejects.toThrow();
    expect(JSON.parse(await readFile(join(out, 'manifest.json'), 'utf8')).digest).toBe(build.manifest.digest);
  });

  it('replaces a build written before the move to Bun', async () => {
    const root = await sampleWith();
    const out = join(root, 'terrain');
    await mkdir(out, { recursive: true });
    await writeFile(join(out, 'manifest.json'), JSON.stringify({ generator: 'npm run terrain:build' }));
    const build = buildTerrain(await inputs());
    await writeTerrain(out, build);
    expect(JSON.parse(await readFile(join(out, 'manifest.json'), 'utf8')).generator).toBe('bun run terrain:build');
  });
});

describe('loadTerrainInputs', () => {
  it('refuses a cached tile that does not match its pinned hash', async () => {
    const root = await sampleWith();
    await writeFixtureRepo(root);
    await writeFile(join(root, 'sources', 'cache', 'fixture-dem', 'n31e035.tif'), 'tampered');
    await expect(loadTerrainInputs(root)).rejects.toThrow(/n31e035.tif does not match its pinned hash/);
  });

  it('tells you to fetch a tile that is not cached', async () => {
    const root = await sampleWith();
    await writeFixtureRepo(root);
    await rm(join(root, 'sources', 'cache', 'fixture-dem', 'n32e035.tif'));
    await expect(loadTerrainInputs(root)).rejects.toThrow(/n32e035.tif is missing. Run `bun run sources:fetch fixture-dem`/);
  });

  it('refuses a tile that is not in the registry', async () => {
    const root = await sampleWith();
    await writeFixtureRepo(root);
    await writeFile(join(root, 'terrain', 'config.yaml'), stringify({ ...CONFIG, tiles: ['n31e034.tif', 'missing.tif'] }));
    await expect(loadTerrainInputs(root)).rejects.toThrow(/no file "missing.tif"/);
  });
});
