# Bethlehem in two looks

2026-12-27 · [pull request 30](https://github.com/Hey-Bible/hey-bible-world/pull/30) · [card](https://automate.it.com/app/hey-bible-world/task/536c3aaf-ca7f-4c93-9c7d-3de3cb1e625c)

## Asked

Before committing to Unreal, prove it on this Mac with a small test: one place, one camera, shown in the storybook look and in a realistic one.

## Built

Joseph built Bethlehem in Unreal 5.9 from the project's own data. Both looks share the same land, houses, trees and cameras. Only the surfaces, the light and the outlines change.

![Bethlehem from the same camera in two looks: flat storybook colors with ink outlines on the left, a realistic dry hillside on the right](media/2026-12-27-bethlehem-two-looks.jpg)

- **Real:** where Bethlehem is, and the shape of the hills, from NASA heights.
- **Staging:** the houses, olive trees, terraces and track. The sources only say that Bethlehem was a village.
- **Speed on the Mini:** the storybook look ran at about 60 frames a second. The realistic look ran at about 40 on normal settings.
- **Film:** 11 seconds of video took under 2 minutes to render.

Scripts make everything, so no renders or 3D files are in git.

## Went wrong

- **The realistic look stuttered** when run live. Joseph traced it to Unreal's bounced light but had not found the exact cause when he showed the test. Rendered video was not affected.
- **A token reached the public repository.** Unreal wrote a small security token into a settings file for an Android tool the project never used, and Joseph pushed it. He removed it and turned that tool off.

## Decided

The card offered three options: stay with Unreal on the Mini, stay with Unreal and buy a Windows PC now, or look at another engine. Bobby said yes to the first five minutes after the card arrived.

## Cost

Nothing beyond the session. It ran 2 hours 46 minutes, and Unreal was still installing for the first part of it.

## Next

Fix the stutter, then build the whole land from Nazareth to Bethlehem.
