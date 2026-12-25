# Scenes

A scene is data: a YAML spec that points at the knowledge graph and says how we staged one event. A Python script run by Blender turns the spec and the [terrain](terrain.md) into pictures. The art style is a separate module, so a new look never touches the spec or the data.

![The shepherds' field, with the glory of the Lord shown as light](images/scenes/shepherds-2-glory.jpg)

```sh
npm run sources:fetch srtm-gl1 && npm run terrain:build   # once
npm run render -- scenes/nativity/shepherds.yaml
```

This needs Blender 5.3 and ffmpeg. It runs the data checks, renders with no window, and writes to `build/scenes/<story>/<scene>/`, which git ignores:

| File | What it is |
|---|---|
| `key-frames/1-watch.png`, … | One still per shot |
| `clip.mp4` | Every shot in order, H.264 |
| `frames/` | The clip's frames |
| `manifest.json` | Hashes of the spec, the terrain, the job and the renderer's code; the commit, and whether the tree had uncommitted changes; the Blender version; the staging choices and positions; and a hash for every output |
| `job.json` | Exactly what Blender read |

| Option | What it does |
|---|---|
| `--key-frames` | Stills only, in a few seconds |
| `--shot <id>` | Only this shot; repeat it for more |
| `--scale <percent>` | Smaller drafts |
| `--style <name>` | Another module in `blender/styles/` |
| `--host <ssh host>` | Runs Blender on another machine, for example `--host mini`. It copies `blender/` and the job to `--remote-dir` there, and copies the result back. |

Uploading renders to R2 is issue #12. Nothing is uploaded yet.

## The spec

The schema is [`schema/scene.schema.json`](../schema/scene.schema.json) and the first spec is [`scenes/nativity/shepherds.yaml`](../scenes/nativity/shepherds.yaml).

- **`event`, `verses`, `place`, `cast`** refer to entities by id.
- **`positions`** says which position the scene takes on each question it touches: `default`, or `alternative 1` and so on, numbered as the validator's report numbers them.
- **`staging`** holds what we made up. `viewpoint` has `basis: staging-choice` when we picked the spot, or `located-claim` with the claim that gives it. `choices` lists everything else that a viewer could mistake for a fact, with the reason.
- **`props`** and **`shots`** place things in stage coordinates: metres right of and forward from the viewpoint, with `heading_deg` as forward. Camera heights are above the ground at that point. `cues` set how much of the glory, the host and the people's reaction is showing at the start and end of a shot.

`npm run check`, and so `npm run validate` and every render, fails a spec when:

- an entity, claim or position does not exist, or the scene takes two positions on one question
- the place or a cast member is not part of the event, or a verse falls outside the event's passages
- the viewpoint claims support from a claim that has no location
- a village is drawn larger than life without a staging choice that says so
- the angel of the Lord is cast as anything but light

`npm run validate` also confirms that the verses exist.

## Depiction

The [manifesto](../MANIFESTO.md) says God is never drawn as a figure and angels follow the text. The data describes the angel of the Lord in Luke 2, and the glory, as light. The schema offers only `figures` or `light` for a cast member, a light takes no look or pose, and the check refuses figures for ids in `NEVER_FIGURES` (`src/scenes.ts`). The glory is a lighting cue with no shape to choose. The host is drawn as smaller lights.

## The renderer

| File | What it does |
|---|---|
| `src/render/` | Checks the data, crops the terrain, resolves places, runs Blender and ffmpeg, writes the manifest |
| `blender/render_scene.py` | Entry point inside Blender |
| `blender/hbw/geometry.py`, `ground.py`, `layout.py`, `timeline.py` | Shapes, terrain heights, scatter and timing in plain Python, tested without Blender |
| `blender/hbw/actors.py` | Builds people, sheep, trees, the village and the light. It names colours by role, such as `wool`. |
| `blender/styles/storybook_sticker.py` | The look: palette, bands of light, paper grain, ink outlines, sky, and the die-cut edge with its sprigs |

Everything is modelled in code; there are no downloaded assets. Rendering uses EEVEE on the GPU, because the toon shading needs a node that Cycles does not have. It works headless over SSH on the Mac Mini. Scatter and flicker are seeded, and PNGs carry no dates, so the same job gives byte-identical key frames on the same machine.

To add a style, write `blender/styles/<name>.py` with the interface described at the top of `storybook_sticker.py`, and pass `--style <name>`.

## Known limits

- The elevation data has a height about every 60 m, so all the detail at the actors' feet is invented. It is also modern elevation, with no first-century corrections yet.
- Clothing, sheep and houses are simple stand-ins. Nobody has checked them against the archaeology of the period.
- `dawn`, `day` and `dusk` share one untested look.
