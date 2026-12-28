/** A box in WGS84 degrees. */
export interface BBox {
  west: number;
  south: number;
  east: number;
  north: number;
}

/**
 * A regular lon/lat grid of elevations in metres, north-up. Pixel (0, 0) is the north-west
 * pixel and its centre is at (lon0, lat0); pixel (i, j) is centred at
 * (lon0 + i * step, lat0 - j * step).
 */
export interface Grid {
  width: number;
  height: number;
  lon0: number;
  lat0: number;
  /** Pixel spacing in degrees, the same in both directions. */
  step: number;
  data: Float32Array;
}

/** One source tile: a grid of raw values, which may contain a nodata value. */
export interface SourceTile {
  name: string;
  /** Pixels per degree, e.g. 3600 for 1 arc second data. */
  ppd: number;
  /** The source column and row of pixel (0, 0), counted in pixels from lon 0 and lat 0. */
  col0: number;
  row0: number;
  width: number;
  height: number;
  values: ArrayLike<number>;
  nodata: number | null;
}

const EPS = 1e-6;

/** Converts degrees to a whole number of pixels, or throws if it is not on the pixel grid. */
export function toPixels(degrees: number, ppd: number, what: string): number {
  const pixels = degrees * ppd;
  const rounded = Math.round(pixels);
  if (Math.abs(pixels - rounded) > EPS * ppd) {
    throw new Error(`${what} (${degrees}) does not fall on a source pixel centre (1/${ppd} degree grid).`);
  }
  return rounded;
}

/**
 * Mosaics the tiles and clips them to the bbox, at the tiles' own resolution. Pixels where
 * tiles overlap take the first tile's valid value, so a nodata pixel on a seam is filled from
 * the neighbouring tile. Throws if any pixel inside the bbox has no data,
 * because a void would silently become a cliff in every output.
 */
export function mosaic(tiles: SourceTile[], bbox: BBox): Grid {
  if (tiles.length === 0) throw new Error('No source tiles to mosaic.');
  const ppd = tiles[0]!.ppd;
  for (const tile of tiles) {
    if (tile.ppd !== ppd) throw new Error(`${tile.name}: resolution 1/${tile.ppd} degree differs from 1/${ppd}.`);
  }
  if (!(bbox.west < bbox.east && bbox.south < bbox.north)) throw new Error('The bbox is empty or inverted.');
  const west = toPixels(bbox.west, ppd, 'bbox west');
  const east = toPixels(bbox.east, ppd, 'bbox east');
  const north = toPixels(bbox.north, ppd, 'bbox north');
  const south = toPixels(bbox.south, ppd, 'bbox south');
  const width = east - west + 1;
  const height = north - south + 1;
  const data = new Float32Array(width * height).fill(Number.NaN);
  const covered = new Uint8Array(width * height);
  const filled = new Uint8Array(width * height);

  for (const tile of tiles) {
    // Overlap of the tile with the bbox, in bbox pixel coordinates.
    const i0 = Math.max(0, tile.col0 - west);
    const i1 = Math.min(width, tile.col0 + tile.width - west);
    const j0 = Math.max(0, north - tile.row0);
    const j1 = Math.min(height, north - tile.row0 + tile.height);
    for (let j = j0; j < j1; j++) {
      const tj = j - (north - tile.row0);
      for (let i = i0; i < i1; i++) {
        const k = j * width + i;
        if (filled[k]) continue;
        covered[k] = 1;
        const raw = tile.values[tj * tile.width + (i + west - tile.col0)]!;
        if (tile.nodata !== null && raw === tile.nodata) continue;
        data[k] = raw;
        filled[k] = 1;
      }
    }
  }
  let missing = 0;
  let voids = 0;
  for (let k = 0; k < filled.length; k++) {
    if (filled[k]) continue;
    if (covered[k]) voids++;
    else missing++;
  }
  if (missing > 0 || voids > 0) {
    throw new Error(
      `The tiles do not cover the bbox: ${missing} pixel(s) outside every tile and ${voids} nodata pixel(s). ` +
        'Add the missing tiles to terrain/config.yaml or shrink the bbox.',
    );
  }
  return { width, height, lon0: west / ppd, lat0: north / ppd, step: 1 / ppd, data };
}

/** Halves a grid by averaging 2 x 2 blocks. An odd last row or column is dropped. */
export function halve(grid: Grid): Grid {
  return blockAverage(grid, 2);
}

/** Averages step x step blocks. Leftover rows and columns on the east and south are dropped. */
export function blockAverage(grid: Grid, step: number): Grid {
  if (step === 1) return grid;
  const width = Math.floor(grid.width / step);
  const height = Math.floor(grid.height / step);
  if (width < 1 || height < 1) throw new Error(`The grid is too small to average in ${step} x ${step} blocks.`);
  const data = new Float32Array(width * height);
  const n = step * step;
  for (let j = 0; j < height; j++) {
    for (let i = 0; i < width; i++) {
      let sum = 0;
      for (let dj = 0; dj < step; dj++) {
        const row = (j * step + dj) * grid.width + i * step;
        for (let di = 0; di < step; di++) sum += grid.data[row + di]!;
      }
      data[j * width + i] = sum / n;
    }
  }
  const offset = ((step - 1) / 2) * grid.step;
  return { width, height, lon0: grid.lon0 + offset, lat0: grid.lat0 - offset, step: grid.step * step, data };
}

/** Level 0 is the grid itself; each next level halves the previous one. */
export function pyramid(grid: Grid, levels: number): Grid[] {
  const result = [grid];
  while (result.length < levels) {
    const last = result[result.length - 1]!;
    if (last.width < 4 || last.height < 4) break;
    result.push(halve(last));
  }
  return result;
}

/** The fractional pixel position of a point; integers are pixel centres. */
export function pixelOf(grid: Grid, lon: number, lat: number): { x: number; y: number } {
  return { x: (lon - grid.lon0) / grid.step, y: (grid.lat0 - lat) / grid.step };
}

/** Bilinear elevation at a point, clamped to the grid's edge pixels. */
export function sample(grid: Grid, lon: number, lat: number): number {
  const { x, y } = pixelOf(grid, lon, lat);
  const cx = Math.min(Math.max(x, 0), grid.width - 1);
  const cy = Math.min(Math.max(y, 0), grid.height - 1);
  const x0 = Math.min(Math.floor(cx), grid.width - 2 < 0 ? 0 : grid.width - 2);
  const y0 = Math.min(Math.floor(cy), grid.height - 2 < 0 ? 0 : grid.height - 2);
  const x1 = Math.min(x0 + 1, grid.width - 1);
  const y1 = Math.min(y0 + 1, grid.height - 1);
  const fx = cx - x0;
  const fy = cy - y0;
  const d = grid.data;
  const w = grid.width;
  const top = d[y0 * w + x0]! * (1 - fx) + d[y0 * w + x1]! * fx;
  const bottom = d[y1 * w + x0]! * (1 - fx) + d[y1 * w + x1]! * fx;
  return top * (1 - fy) + bottom * fy;
}

export function inside(bbox: BBox, lon: number, lat: number): boolean {
  return lon >= bbox.west && lon <= bbox.east && lat >= bbox.south && lat <= bbox.north;
}

export function minMax(grid: Grid): { min: number; max: number } {
  let min = Infinity;
  let max = -Infinity;
  for (const v of grid.data) {
    if (v < min) min = v;
    if (v > max) max = v;
  }
  return { min, max };
}
