# The Unreal scenes

Unreal Engine 5.9 draws the world. Nothing in the project is made by hand: scripts build it from the data in this repository, so `unreal/Content` is not in git.

## Build Bethlehem

Needs Unreal 5.9, Blender 5.3 and about 2 GB of space.

```sh
bun run sources:fetch                                   # heights and textures
bun run unreal:area place.bethlehem-judah               # 10 km of land, 5 m apart
bun run unreal:area place.bethlehem-judah --samples 1501 --spacing 40 --name bethlehem-judah-wide   # 60 km, for the horizon

Blender --background --factory-startup --python-exit-code 1 --python unreal/Models/build.py
UnrealEditor-Cmd unreal/HeyBibleWorld.uproject -run=pythonscript -script=unreal/Scripts/bethlehem.py -unattended -AllowCommandletRendering
```

This makes two levels, `/Game/Bethlehem/Realistic` and `/Game/Bethlehem/Storybook`. They hold the same land, houses, trees and cameras. Only surfaces, light and ink lines differ (`unreal/Scripts/looks.py` and `shaders/`).

`unreal/Scripts/render.py <look> <shot> [still|video|draft]` renders a shot from `layout.json` (re-run `build.py layout` after editing `shots.json`). Run it inside an open editor. Pictures go to `build/unreal/renders/<look>/<shot>-<mode>/`.

Only one Unreal process may have the project open at a time.

## What is known and what is staging

| Part | Comes from |
| --- | --- |
| Where Bethlehem is | The `location` claim of `place.bethlehem-judah` |
| The shape of the land | NASA SRTM heights, about 30 m apart (see [terrain.md](terrain.md)) |
| That it was a village | The `a-village` claim of the same place |
| Number, shape and position of the houses | Staging |
| Olive trees, terraces, scrub, rocks, the track | Staging |
| Small bumps in the ground | Staging, a few metres at most |

SRTM measured the land in 2000, with the modern town on it. Heights in the village can be some metres too high.

## Known problems on the Mac

- A sky light with real-time capture comes out far too bright (5.9.0, M6). The scenes capture the sky once instead.
- Hardware ray tracing is off.
- Live, the realistic look stalls for about ten frames in every forty. The stalls are in Lumen (bounced light): with `r.DynamicGlobalIlluminationMethod 0` they are gone. Leaving the land out of Lumen makes them worse, so the cause is still open. Rendered pictures and video are not affected.

## Speed

Live at 1920 x 1080 on the Mac Mini (M6, 32 GB), looking over the village, on 2026-12-27. Not a packaged build.

| Look | Settings | Usual frame |
| --- | --- | --- |
| Storybook | full | 15 ms (66 a second) |
| Realistic | high, 58% screen percentage | 24 ms (41 a second), with the stalls above |
| Realistic | full | 37 ms (27 a second), with the stalls above |

An 11 second video at 1920 x 1080 renders in about a minute (realistic) or a minute and a half (storybook).
