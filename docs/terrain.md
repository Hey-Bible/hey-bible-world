# Terrain

`bun run terrain:build` turns pinned elevation data into terrain for the web viewer and for Blender, and places the data graph's places on it. The first slice covers first-century Galilee and Judea, from Nazareth to Bethlehem.

```sh
bun run sources:fetch srtm-gl1   # 4 tiles, about 39 MB, checked against their pinned hashes
bun run terrain:build            # writes build/terrain/ (about 62 MB), in a few seconds
```

`bun run terrain:build -- --data <dir>` reads places from `<dir>/data/places/` instead of this repository's, `--out <dir>` writes somewhere other than `build/terrain/`, and `--tiles-base-url <url>` sets where `tiles/` will be served from (see `tiles/tiles.json` below).

## Inputs

| File | What it holds |
|---|---|
| [`terrain/config.yaml`](../terrain/config.yaml) | The source, its tiles, the bbox, the heightmap resolution and the web tile zooms. Schema: [`terrain-config.schema.json`](../schema/terrain-config.schema.json). |
| [`terrain/corrections.yaml`](../terrain/corrections.yaml) | First-century corrections. Schema: [`terrain-corrections.schema.json`](../schema/terrain-corrections.schema.json). |
| `sources/cache/srtm-gl1/` | The elevation tiles, from [`sources/registry.yaml`](../sources/registry.yaml). The build refuses a tile whose hash does not match its pin. |
| `data/places/*.yaml` | Places with a `location` on a claim or an alternative. |

The bbox is 31.4–33.0N, 34.7–35.8E: Nazareth, the Sea of Galilee, the Jordan valley, Jerusalem, Bethlehem and the north end of the Dead Sea. Its edges must fall on source pixel centres (whole arc seconds for SRTM).

## Elevation source

We use **NASA SRTM GL1 v003** (1 arc second, about 30 m), which NASA and USGS distribute as public domain. The files are OpenTopography's GeoTIFF copies of the 1 x 1 degree tiles, because they download without a login. Heights are metres above the EGM96 geoid, so 0 is roughly sea level and the Dead Sea is below it.

The issue asked for **Copernicus GLO-30**. It is newer (TanDEM-X, 2011–2015) and more accurate, and it is free to use, but under its own Copernicus/ESA licence that requires the notice "© DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved". That licence is not on the registry's list of compatible licenses (CC0, CC BY, CC BY-SA, public domain), and whether derived tiles can be shared under CC BY-SA is a decision for a person, not an agent. Switching later means adding the tiles to the registry and changing `source` and `tiles` in the config; nothing else in the build depends on SRTM.

Both are surface models: in towns the heights include roofs, and SRTM shows the land as it was in February 2000.

## Outputs

Everything goes to `build/terrain/`, which git ignores. Uploading it to R2 is issue #12; `manifest.json` lists every file with its hash and size for that.

| File | What it is |
|---|---|
| `tiles/{z}/{x}/{y}.png` | Web Mercator XYZ tiles, 256 px, zooms 8–12, **Terrarium** encoded: `elevation = R * 256 + G + B / 256 - 32768` metres. MapLibre (`encoding: "terrarium"`) and three.js loaders read this directly. Every pixel is opaque: pixels outside the bbox repeat the nearest edge elevation, and `bounds` in `tiles.json` marks the coverage. (Transparent pixels would decode to -32768 m in browsers that read them through a canvas.) |
| `tiles/tiles.json` | TileJSON 3.0 for the tiles. TileJSON requires absolute tile URLs, and MapLibre resolves a relative one against the page, not against `tiles.json`. So build with `--tiles-base-url https://host/path/tiles` to use it as a MapLibre `url`. Without that flag, `tiles` is the relative `{z}/{x}/{y}.png`, and a viewer has to pass absolute `tiles` itself instead of `url`. |
| `heightmap.png` | 16-bit greyscale heightmap for Blender, north up, 2 x 2 source pixels averaged (about 60 m). Values stretch linearly from the minimum to the maximum elevation. |
| `heightmap.json` | The heightmap's bbox, pixel size in degrees and metres, elevation range, how to decode a value, and Blender settings: plane size in metres, Displace strength and midlevel, and z offset. |
| `places.json` | Each place's positions: elevation, heightmap pixel and UV, and the web tile and pixel at the highest zoom. |
| `manifest.json` | Hashes of the inputs (config, corrections, source tiles) and of every output, a report of each correction, and one `digest` over all outputs. |

### Reproducibility

The build uses no clocks or randomness, writes PNGs with no timestamps and fixed compression settings, and rounds every number it writes to JSON. Two runs give byte-identical files and the same `digest`. Tests check this on a synthetic fixture. zlib is part of Node, so a different Node version could in principle compress the PNGs differently; the decoded pixels would still be identical.

### Into Blender

1. Add a plane, scale it to `blender.plane_size_m` (1 unit = 1 m) and subdivide it.
2. Add a Displace modifier with an image texture of `heightmap.png`, colour space Non-Color, coordinates UV.
3. Set Strength to `blender.displace_strength_m` and Midlevel to 0, then move the object to z = `blender.z_offset_m`.

The plane size uses an equirectangular approximation at the centre latitude, so east-west distances are off by up to about 1% at the north and south edges.

## First-century corrections

Modern elevation data shows modern features: reservoirs, quarries, highway cuts and embankments, and lake levels that have since changed. A correction records one such feature as data, with evidence and a basis like any claim, and says what the build does about it:

- `flatten-to`: set the area to one elevation (`elevation_m`), for example a lake back to an earlier level.
- `boundary-mean`: set the area to the mean of the pixels just outside it, for example to fill a quarry pit.
- `ignore`: change nothing. Records a feature we know about and chose to leave, with the reason in the claim.

An area is a `bbox` or a `polygon` of `[lon, lat]` points; a pixel is inside when its centre is. Corrections apply in order, before the tiles and heightmap are made, and `manifest.json` reports how many pixels each one touched and their elevation range before and after.

```yaml
corrections:
  - id: example-reservoir
    name: Example reservoir
    claim: The reservoir dates from the 20th century; in the first century this was the valley floor.
    basis: single-source
    evidence:
      - { type: source, source: some-registered-source, section: "p. 12", quote: "…" }
    area: { polygon: [[35.10, 32.00], [35.12, 32.00], [35.12, 32.02], [35.10, 32.02]] }
    operation: { type: flatten-to, elevation_m: 120 }
```

The file ships **empty**. Following the issue, anything uncertain stays uncorrected, and every candidate below still needs a registered source for what the first-century surface was:

- **The Dead Sea.** Its level in the data (about -415 m) is the level of 2000. The Roman-period level was different, and estimates vary.
- **The Sea of Galilee.** Its modern level is managed by a dam at its outlet.
- **Highway cuts, quarries and the larger modern towns**, which matter at scene scale more than at map scale.

## Placement

For each place, the default `location` of a claim comes first, then the locations of its alternatives, so a viewer can show both. A position outside the bbox is listed with `inside: false`. Heightmap `x` and `y` are pixel coordinates with pixel centres on whole numbers; `u` and `v` run from 0 to 1 from the west and north edges of the image, clamped to that range. `v` is image space (0 is north); Blender's UV origin is bottom-left, so use `1 - v` there.

From a real build, with hand-picked coordinates (the data graph has no places yet): Jerusalem (Temple Mount, 31.778N 35.2354E) is at 748 m, Bethlehem (31.7054N 35.2024E) at 783 m and Nazareth (32.7021N 35.2978E) at 351 m.
