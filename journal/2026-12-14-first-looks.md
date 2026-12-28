# First looks: a web viewer and a sticker scene

2026-12-14 to 2026-12-25 · pull requests [23](https://github.com/Hey-Bible/hey-bible-world/pull/23), [26](https://github.com/Hey-Bible/hey-bible-world/pull/26), [27](https://github.com/Hey-Bible/hey-bible-world/pull/27)

## Asked

The first milestone needed something to look at: a world to fly through and one animated scene.

## Built

Claude built both in sessions on Bobby's laptop.

- **A web viewer** ([23](https://github.com/Hey-Bible/hey-bible-world/pull/23)), written with three.js. It drew the real terrain, a timeline, and a button to fly from Nazareth to Bethlehem.
- **The shepherds' field in Blender** ([26](https://github.com/Hey-Bible/hey-bible-world/pull/26), then [27](https://github.com/Hey-Bible/hey-bible-world/pull/27)): a scene plan for Luke 2:8–14 and a renderer in the Hey Bible storybook sticker style. The plan carried a rule that later scenes kept: the angel is only ever shown as light.

![The web viewer: bare terrain from Nazareth to the Dead Sea with three place labels and a timeline panel](media/2026-12-14-web-viewer.jpg)

![The shepherds' field in the sticker style: three shepherds, a fire and sheep, with the angel drawn as a burst of light](media/2026-12-25-sticker-shepherds.jpg)

## Went wrong

- The viewer was bare hills with three pins on them. When Joseph reviewed the drafts on December 27 he called it the weak spot of the whole slice.
- The viewer was built on fixture data, because the real Nativity data had not merged.
- The pull requests were stacked on each other, so each one carried the commits of the ones below it and none could merge alone.

## Decided

On December 27 Bobby said no to three.js, and both the viewer and the first Blender pull request were closed. See [Joseph comes online](2026-12-27-joseph-comes-online.md). Pull request 27 stayed open because its scene plan and storybook models were reused in Unreal.
