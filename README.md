# Hey Bible World

A 3D reconstruction of the lands of the Bible, built from cited data, that anyone can explore, film, map or query.

Hey Bible World is one knowledge graph of the Bible's people, places and events, joined to real terrain. The graph produces an explorable 3D world, animated scenes, maps and an open dataset. Every fact links to the verses and sources behind it and carries a confidence level.

Read the [manifesto](MANIFESTO.md) for the goals, principles and first milestone.

## Status

The first milestone is the Nativity, built end to end: data, world, scene and map. [The site](https://hey-bible.github.io/hey-bible-world/) shows how far it has come, and the [build journal](journal/README.md) records each piece of work.

## Development

Requires [Bun](https://bun.sh) 1.4 or later.

```sh
bun install
bun test            # unit tests
bun run check       # structural checks on everything in data/
bun run build:data  # check, then compile data/ into build/world.json
bun run sources:fetch srtm-gl1 && bun run terrain:build  # terrain into build/terrain/
bun run map:build            # the journey map into build/maps/ (needs srtm-gl1 too)
bun run site:build           # the journal site into build/site/
```

The data format is described in [data/README.md](data/README.md) and defined by the JSON Schemas in [schema/](schema). How the terrain is built is in [docs/terrain.md](docs/terrain.md), and the journey map in [docs/map.md](docs/map.md).

## License

Code is licensed under [MIT](LICENSE). Data in [data/](data) is licensed under [CC BY-SA 4.0](data/LICENSE).

Part of the [Hey Bible](https://heybible.org) project.
