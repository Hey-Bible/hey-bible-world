# The journey map

```sh
bun run sources:fetch srtm-gl1   # heights
bun run map:build                # build/maps/nativity.svg and .png, in a few seconds
```

The map comes from the same data as the 3D world: places from `data/places/`, roads, river and water from [`unreal/journey.yaml`](../unreal/journey.yaml), and how sure each journey is from the claims in `data/events/`. Move a place in the data and it moves on the map. [`maps/nativity.yaml`](../maps/nativity.yaml) holds only what is shown and how it looks.

- **Solid lines** are roads walked over the measured land. Where the sources differ (Nazareth to Bethlehem), each road is drawn.
- **Dotted lines** only join two places. The Bible does not describe the way to the temple, to Egypt or home again.
- Egypt lies outside the map, because our heights stop at 34.7° east. Its line leaves the map in the true direction. The line home enters further south than the true direction, because that would cross the sea.
- Luke goes from the temple straight to the return to Nazareth and does not mention Egypt. The map says so and does not try to join the two accounts.

The coast, the lakes and the Dead Sea are those of the year 2000 (see [terrain.md](terrain.md)).

The PNG uses the fonts of the computer that draws it (Avenir Next on a Mac), so its letters can differ on another one.
