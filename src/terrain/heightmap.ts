import { blockAverage, minMax, type BBox, type Grid } from './grid.js';
import { encodeGray16 } from './png.js';

/** Mean Earth radius (IUGG), for the approximate size of the plane in metres. */
const EARTH_RADIUS_M = 6371008.8;
const M_PER_DEG = (Math.PI / 180) * EARTH_RADIUS_M;

export interface HeightmapSidecar {
  format: 1;
  file: string;
  width: number;
  height: number;
  bit_depth: 16;
  /** The outer edges of the image: pixel centres plus half a pixel. */
  bbox: BBox;
  /** Centre of the north-west pixel. */
  first_pixel_center: { lon: number; lat: number };
  pixel_size_deg: number;
  /** Approximate size of one pixel at the centre latitude (equirectangular). */
  pixel_size_m: { x: number; y: number };
  elevation_m: { min: number; max: number };
  decode: string;
  vertical_datum: string;
  blender: {
    plane_size_m: { x: number; y: number };
    displace_strength_m: number;
    displace_midlevel: number;
    z_offset_m: number;
    vertical_exaggeration: number;
    note: string;
  };
}

/** Rounds to a fixed number of decimals so the JSON is stable. */
export const round = (v: number, decimals: number) => Number(v.toFixed(decimals));

/**
 * Averages the corrected grid in step x step blocks and encodes it as a 16-bit greyscale PNG,
 * stretched linearly from the minimum to the maximum elevation.
 */
export function buildHeightmap(grid: Grid, step: number): { grid: Grid; png: Buffer; sidecar: HeightmapSidecar } {
  const hm = blockAverage(grid, step);
  const { min, max } = minMax(hm);
  const span = max - min;
  const values = new Uint16Array(hm.width * hm.height);
  for (let k = 0; k < values.length; k++) values[k] = span > 0 ? Math.round(((hm.data[k]! - min) / span) * 65535) : 0;

  const half = hm.step / 2;
  const bbox = {
    west: round(hm.lon0 - half, 9),
    north: round(hm.lat0 + half, 9),
    east: round(hm.lon0 + (hm.width - 1) * hm.step + half, 9),
    south: round(hm.lat0 - (hm.height - 1) * hm.step - half, 9),
  };
  const centreLat = (bbox.north + bbox.south) / 2;
  const px = hm.step * M_PER_DEG * Math.cos((centreLat * Math.PI) / 180);
  const py = hm.step * M_PER_DEG;
  const minR = round(min, 2);
  const maxR = round(max, 2);
  const sidecar: HeightmapSidecar = {
    format: 1,
    file: 'heightmap.png',
    width: hm.width,
    height: hm.height,
    bit_depth: 16,
    bbox,
    first_pixel_center: { lon: round(hm.lon0, 9), lat: round(hm.lat0, 9) },
    pixel_size_deg: round(hm.step, 12),
    pixel_size_m: { x: round(px, 3), y: round(py, 3) },
    elevation_m: { min: minR, max: maxR },
    decode: 'elevation_m = elevation_m.min + value / 65535 * (elevation_m.max - elevation_m.min)',
    vertical_datum: 'EGM96 geoid (SRTM heights are metres above mean sea level)',
    blender: {
      plane_size_m: { x: round(px * hm.width, 1), y: round(py * hm.height, 1) },
      displace_strength_m: round(maxR - minR, 2),
      displace_midlevel: 0,
      z_offset_m: minR,
      vertical_exaggeration: 1,
      note:
        'Scale a plane to plane_size_m, subdivide it, add a Displace modifier with the heightmap as a ' +
        'Non-Color image texture (UV coordinates), Strength = displace_strength_m and Midlevel = 0, ' +
        'then move the object to z = z_offset_m. 1 Blender unit = 1 m. North is +Y.',
    },
  };
  return { grid: hm, png: encodeGray16(hm.width, hm.height, values), sidecar };
}
