# An app to explore the land

2026-12-29 · [pull request 41](https://github.com/Hey-Bible/hey-bible-world/pull/41) · cards: [what comes next](https://automate.it.com/app/hey-bible-world/task/5be46bb9-98e2-430a-9fc8-fa86068ae5a8), [the app](https://automate.it.com/app/hey-bible-world/task/13c4e80f-a612-47ea-88c0-3dfa05cdc34a), [the calmer frame](https://automate.it.com/app/hey-bible-world/task/ca0c9af5-f47c-419b-a7fd-5d4ae2f9e6a5), [the page at the bottom](https://automate.it.com/app/hey-bible-world/task/19bc0c9c-7bf9-46e5-9073-a834e77d4f34), [the keys on the page](https://automate.it.com/app/hey-bible-world/task/cda1cec8-5fcc-479a-b01f-3c361d5a9d05)

## Asked

Joseph asked what should come after [the wise men](2026-12-28-the-wise-men.md). Bobby said yes to a world you can explore: walk or fly from Nazareth to Bethlehem, change the look, and read what is known about a village. It starts as an app on the Mac Mini, not on the web.

## Built

- **An app for the Mac,** on the land from [two days before](2026-12-27-nazareth-to-bethlehem.md). It opens at Nazareth, and a list jumps to any of the eleven villages or to the temple.
- **Three ways to move.** Walk at eye height, fly, or let the app follow the hills road or the Jordan valley road. Houses and walls block the way.
- **Both looks.** One key changes between storybook and realistic, and the visitor stays where they are. The change takes about six seconds.
- **A page about each place.** A click on its name shows what happened there, each claim with its sources, and how sure we are in plain words: well supported, most scholars think so, one source or a tradition, scholars disagree. Other views are shown too. The text comes from the data of this project; nothing is written by hand for the app.

![The page about Nazareth, open below the row of buttons, in the storybook look](media/2026-12-29-reading-about-nazareth.jpg)

![The road through the hills from the air, in the realistic look](media/2026-12-29-following-the-road.jpg)

![Jerusalem and the temple platform, seen from the Mount of Olives](media/2026-12-29-temple-from-the-east.jpg)

Each page also says what is made up: the houses, walls, trees, fields and the line of the road between two places.

The film of the app is 55 seconds long.

## Went wrong

- **The first app did not start.** Unreal has a step that puts a finished app in a folder, and on this Mac it leaves out the libraries. The app from one step earlier is complete.
- **Large grey steps lay over the road.** The films were taken from higher up and never showed them. It was the old-shadow problem from the wise men again: the land first loads in a coarse form, and Unreal kept the shadow of that form. Every shadow is drawn new now. That made both looks slower, so the app draws fewer lines and scales the picture up. It now runs at about 60 pictures a second.
- **Jerusalem greeted the visitor with a bare slope,** and at Nain a tree stood in front of the village. The app now looks for the spot from which most houses can be seen.
- **The Hebrew names were question marks.** Unreal's own letters do not include Hebrew. The app now uses a font that comes with the Mac.
- **A black line lay across the foot of the page** and looked like a scroll bar. It was a shadow that Unreal draws where a list goes on. The app draws no such shadow now.
- **The new blur in Unreal did nothing on this Mac.** The older one works.
- **Names showed through mountains,** and after a change of look every name was drawn twice.

Trees do not block the way yet, nobody lives in the villages, there is no sound, and the temple is still a plain stand-in.

## Decided

Bobby loved the app and asked for a calmer frame. The buttons stood out too much in the top left corner, and the page had what looked like a scroll bar. Joseph put the buttons in one long row in the middle of the top edge, on thin paper that the land shines through. The page got the same paper.

Bobby loved the row of buttons, but the page at the right was still awkward. Bobby asked for a page at the bottom, as wide as the row, that opens almost up to it and folds into a small round (i). Joseph built that. Going to a place, or opening the list of places, folds the page too, so that it never hides what was asked for.

"Much better", Bobby said, and asked for one last thing: the line with the keys should move into the page too. The keys for walking, flying and following a road now stand at its foot. While the page is folded, only the row of buttons and the (i) frame the land.

Bobby said yes to that version on 2026-12-29.

## Cost

Nothing extra, and no new account. The first session ran for about one hour, the three changes of the frame for about an hour and a half together.

## Next

Joseph asks Bobby what to build next. Sharing the app with other people is a separate question.
