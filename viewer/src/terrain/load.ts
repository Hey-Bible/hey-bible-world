import { tileRange } from '../../../src/terrain/tiles.js';
import { addTile, boundsOf, createMosaic, tileUrls, type Mosaic, type TileJson } from './mosaic.js';

async function decodePng(url: string, tileSize: number): Promise<Uint8ClampedArray> {
  const response = await fetch(url);
  if (!response.ok) throw new Error(`${url}: HTTP ${response.status}`);
  // No premultiplication or colour conversion: the RGB values are elevations, not colours.
  const bitmap = await createImageBitmap(await response.blob(), { premultiplyAlpha: 'none', colorSpaceConversion: 'none' });
  const canvas = new OffscreenCanvas(tileSize, tileSize);
  const ctx = canvas.getContext('2d', { willReadFrequently: true });
  if (!ctx) throw new Error('2D canvas is not available');
  ctx.drawImage(bitmap, 0, 0);
  bitmap.close();
  return ctx.getImageData(0, 0, tileSize, tileSize).data;
}

/** Fetches every Terrarium tile at the TileJSON's highest zoom and stitches them into one mosaic. */
export async function loadTerrain(tileJsonUrl: string, onProgress?: (done: number, total: number) => void): Promise<{ tileJson: TileJson; mosaic: Mosaic }> {
  const absolute = new URL(tileJsonUrl, document.baseURI).href;
  const response = await fetch(absolute);
  if (!response.ok) throw new Error(`${absolute}: HTTP ${response.status}. Run npm run viewer:data first.`);
  const tileJson = (await response.json()) as TileJson;
  if (tileJson.encoding && tileJson.encoding !== 'terrarium') throw new Error(`unsupported terrain encoding "${tileJson.encoding}"`);
  const z = tileJson.maxzoom;
  const tileSize = tileJson.tileSize ?? 256;
  const mosaic = createMosaic(tileRange(boundsOf(tileJson), z), tileSize);
  const tiles = tileUrls(tileJson, absolute, z);
  let done = 0;
  await Promise.all(
    tiles.map(async (t) => {
      addTile(mosaic, t.x, t.y, await decodePng(t.url, tileSize));
      onProgress?.(++done, tiles.length);
    }),
  );
  return { tileJson, mosaic };
}
