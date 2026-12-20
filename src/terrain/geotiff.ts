import { fromArrayBuffer } from 'geotiff';
import { toPixels, type SourceTile } from './grid.js';

const PIXEL_IS_AREA = 1;
const PIXEL_IS_POINT = 2;

/**
 * Reads a single-band, north-up GeoTIFF in WGS84 lon/lat (EPSG:4326) as a source tile.
 * Pixel-is-point files (SRTM) put the tiepoint on a pixel centre; pixel-is-area files put it
 * on a pixel corner, half a pixel away.
 */
export async function readGeoTiff(name: string, bytes: Uint8Array): Promise<SourceTile> {
  const buffer = bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength) as ArrayBuffer;
  const tiff = await fromArrayBuffer(buffer);
  const image = await tiff.getImage();
  if (image.getSamplesPerPixel() !== 1) throw new Error(`${name}: expected one band, found ${image.getSamplesPerPixel()}.`);

  const geoKeys = image.getGeoKeys() ?? {};
  const crs = geoKeys.GeographicTypeGeoKey;
  if (geoKeys.GTModelTypeGeoKey !== 2 || (crs !== undefined && crs !== 4326)) {
    throw new Error(`${name}: expected geographic WGS84 coordinates (EPSG:4326).`);
  }
  const tiepoint = image.getFileDirectory().getValue('ModelTiepoint') as ArrayLike<number> | undefined;
  if (!tiepoint || tiepoint.length !== 6 || tiepoint[0] !== 0 || tiepoint[1] !== 0) {
    throw new Error(`${name}: expected one tiepoint at raster position (0, 0).`);
  }
  const [resX, resY] = image.getResolution();
  if (resX === undefined || resY === undefined || resX <= 0 || resY >= 0 || Math.abs(resX + resY) > 1e-12) {
    throw new Error(`${name}: expected square, north-up pixels.`);
  }
  const ppd = Math.round(1 / resX);
  if (Math.abs(ppd * resX - 1) > 1e-9) throw new Error(`${name}: the pixel size ${resX} is not 1/n degree.`);

  const rasterType = geoKeys.GTRasterTypeGeoKey ?? PIXEL_IS_AREA;
  if (rasterType !== PIXEL_IS_AREA && rasterType !== PIXEL_IS_POINT) throw new Error(`${name}: unknown raster type ${rasterType}.`);
  const half = rasterType === PIXEL_IS_AREA ? resX / 2 : 0;
  const lon0 = tiepoint[3]! + half;
  const lat0 = tiepoint[4]! - half;

  const values = (await image.readRasters({ samples: [0], interleave: true })) as unknown as ArrayLike<number>;
  return {
    name,
    ppd,
    col0: toPixels(lon0, ppd, `${name}: first pixel longitude`),
    row0: toPixels(lat0, ppd, `${name}: first pixel latitude`),
    width: image.getWidth(),
    height: image.getHeight(),
    values,
    nodata: image.getGDALNoData(),
  };
}
