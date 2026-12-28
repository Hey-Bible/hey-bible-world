import type { Country } from '../unreal/country.js';
import { toMetres } from '../unreal/country.js';
import type { Frame } from '../unreal/country.js';
import { PALETTE } from './config.js';
import type { Projection } from './geometry.js';

type Rgb = [number, number, number];
export const rgb = (hex: string): Rgb => [1, 3, 5].map((k) => parseInt(hex.slice(k, k + 2), 16)) as Rgb;

/** Flat colours by height, lowest first: the hot Jordan valley, the green coast and the pale hills. */
const BANDS: { below_m: number; colour: Rgb }[] = [
  { below_m: -200, colour: rgb('#E0C68C') },
  { below_m: 0, colour: rgb('#D8C993') },
  { below_m: 150, colour: rgb('#B9BE92') },
  { below_m: 350, colour: rgb('#C6C69B') },
  { below_m: 600, colour: rgb('#D6CFA9') },
  { below_m: 800, colour: rgb('#E2D7B8') },
  { below_m: Infinity, colour: rgb('#ECE2C9') },
];
export const bandAt = (height: number): Rgb => BANDS.find((b) => height < b.below_m)!.colour;

const WATER = rgb(PALETTE.water);
const SHORE = rgb(PALETTE.white);
const SHORE_PX = 4;

/** Averages over a square of `2 * reach + 1` cells, first along the rows and then along the columns. */
export function blur(values: Float32Array, width: number, height: number, reach: number): Float32Array {
  const pass = (from: Float32Array, lines: number, length: number, at: (line: number, k: number) => number) => {
    const out = new Float32Array(from.length);
    for (let line = 0; line < lines; line++) {
      let sum = 0;
      for (let k = -reach; k <= reach; k++) sum += from[at(line, Math.min(Math.max(k, 0), length - 1))]!;
      for (let k = 0; k < length; k++) {
        out[at(line, k)] = sum / (2 * reach + 1);
        sum += from[at(line, Math.min(k + reach + 1, length - 1))]! - from[at(line, Math.max(k - reach, 0))]!;
      }
    }
    return out;
  };
  const rows = pass(values, height, width, (j, i) => j * width + i);
  return pass(rows, width, height, (i, j) => j * width + i);
}

/** The land and water as flat stickers: colours by height, one step of shade, and a pale line along each shore. */
export function drawLand(country: Country, water: Uint8Array, map: Projection, origin: Frame, west: number, north: number): Uint8Array {
  const { width, height, metresPerPx } = map;
  const corner = toMetres(origin, { lon: west, lat: north });
  const raw = new Float32Array(width * height);
  const wet = new Uint8Array(width * height);
  for (let y = 0; y < height; y++) {
    const j = Math.round((country.north - (corner.y - y * metresPerPx)) / country.spacingM);
    for (let x = 0; x < width; x++) {
      const i = Math.round((corner.x + x * metresPerPx - country.west) / country.spacingM);
      if (i < 0 || j < 0 || i >= country.cols || j >= country.rows) throw new Error('The map shows more than the measured land.');
      raw[y * width + x] = country.heights[j * country.cols + i]!;
      wet[y * width + x] = water[j * country.cols + i]! > 0 ? 1 : 0;
    }
  }
  const forColour = blur(raw, width, height, 7);
  const forShade = blur(raw, width, height, 4);
  const nearWater = blur(Float32Array.from(wet), width, height, SHORE_PX);

  const pixels = new Uint8Array(width * height * 4);
  for (let y = 0; y < height; y++) {
    for (let x = 0; x < width; x++) {
      const k = y * width + x;
      pixels.set([...colourOf(k, x, y), 255], k * 4);
    }
  }
  return pixels;

  function colourOf(k: number, x: number, y: number): Rgb {
    if (wet[k]) return WATER;
    if (nearWater[k]! > 0.02) return SHORE;
    const east = forShade[y * width + Math.min(x + 1, width - 1)]! - forShade[y * width + Math.max(x - 1, 0)]!;
    const south = forShade[Math.min(y + 1, height - 1) * width + x]! - forShade[Math.max(y - 1, 0) * width + x]!;
    const away = (east + south) / (2 * metresPerPx); // the light comes from the north-west
    const shade = 1 + Math.min(Math.max(away, -0.35), 0.2) * 0.62;
    return bandAt(forColour[k]!).map((c) => Math.round(Math.min(c * shade, 255))) as Rgb;
  }
}
