# Web viewer

`viewer/` is the explorable slice of the first milestone: first-century Galilee and Judea in the browser, from Nazareth to Bethlehem. It is a static site (Vite, TypeScript, three.js) that reads the terrain tiles and the data build at runtime.

![Overview of the terrain slice](images/viewer/1-overview.png)

## Run it

```sh
npm run sources:fetch srtm-gl1        # once: the elevation tiles (about 39 MB)
npm run terrain:build                 # build/terrain/
npm run viewer:data                   # data/ + registry + tiles into viewer/public/data/
npm run viewer:dev                    # http://localhost:5173/
```

`data/` has no Nativity entities yet, so for now point `viewer:data` at the viewer fixture:

```sh
npm run viewer:data -- --data test/fixtures/viewer
```

Options: `--data <root>` reads `<root>/data/` instead of this repository's, `--terrain <dir>` reads another terrain build, `--zooms 10,11` copies more tile zooms (the viewer meshes the highest one it is given; the default is 10).

## What it does

- **Terrain.** Fetches every Terrarium tile at one zoom (`tiles.json` from the terrain build), decodes it with no colour conversion, stitches the tiles into one height grid and builds one mesh from it, sampling every second pixel (about 250 m at zoom 10). Pixels outside the terrain bbox are transparent in the tiles and left out of the mesh. A slider sets vertical exaggeration (1–6×, default 2.5×).
- **Camera.** Map-style orbit, pan and zoom (mouse, touch or arrow keys). "Fly from Nazareth to Bethlehem" flies a straight line at a fixed height over the highest ground below and ahead, then hands back to the orbit controls over Bethlehem. The UI says that the line is a camera path and not a claim about the route.
- **Places.** Every place with a located claim gets a pin and a label. Alternative locations (from a claim's `alternatives`) get a smaller purple pin, so a visitor can see that other positions exist.
- **Panel.** Clicking a place, an event, or a linked person or place opens a side panel with every claim: its confidence level and basis, its evidence (Scripture references, or the source's title, section, quote or record, publisher, license and attribution from `sources/registry.yaml`, marked as outside Scripture), and its alternatives with their own levels and evidence. The default position is labelled as the one scenes and maps use.
- **Timeline.** Two sliders limit the event list to a window inside the Nativity period (10 BC to AD 7, set in `viewer/src/config.ts`). An event stays listed when any of its dated positions falls in the window, so filtering never hides one side of a disputed date. Undated events always show. Places with no listed event are dimmed.
- **Credits.** "Sources and credits" lists the terrain attribution and every source the loaded data cites.

## Confidence levels

Entries never state a confidence level; the validator assigns it from the basis (see [validation.md](validation.md)). The data build does not record the validator's level yet, so the viewer derives it with the same draft rubric (`viewer/src/confidence.ts`) and uses a `confidence` field on a claim instead when the build provides one.

## Layout

| Path | What it is |
|---|---|
| `src/viewer/` | `npm run viewer:data`: checks and compiles the data like `build:data`, writes `world.json`, `sources.json` (imported sources only) and copies the tiles. |
| `viewer/src/data.ts`, `timeline.ts`, `panel.ts`, `confidence.ts`, `flight.ts`, `terrain/mosaic.ts` | Pure logic, unit-tested in `viewer/test/`. The tile maths reuses `src/terrain/tiles.ts`. |
| `viewer/src/viewer.ts`, `terrain/mesh.ts`, `terrain/load.ts`, `main.ts` | three.js scene, tile loading and page wiring. |
| `viewer/src/theme.ts`, `theme.css` | The look: palette, toon shading, UI styling. Swap these two files to restyle; nothing else holds colours. |
| `viewer/e2e/smoke.mjs` | Browser smoke test (Playwright): `npm run viewer:smoke -- [--url <dev server>] [--screenshots <dir>]`. Needs `npx playwright install chromium`. |
| `viewer/wrangler.jsonc` | Cloudflare Workers static assets config. |

## Deploy

`npm run viewer:build` writes `viewer/dist/`, including whatever `viewer:data` put in `viewer/public/data/` (about 3 MB of tiles at zoom 10). It is plain static files, so Cloudflare Workers static assets or Pages can serve it as is:

```sh
cd viewer && npx wrangler deploy    # Workers static assets, using wrangler.jsonc
```

Nothing deploys automatically. Once the tiles live in R2 (#12), build with `VITE_TERRAIN_TILEJSON=https://…/tiles.json` (and `VITE_DATA_BASE` for the JSON) to load them from there instead of bundling them.
