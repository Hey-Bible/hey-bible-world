# Hey Bible World

A 3D reconstruction of the lands of the Bible, built from cited data, that anyone can explore, film, map or query.

Hey Bible World is one knowledge graph of the Bible's people, places and events, joined to real terrain. The graph produces an explorable 3D world, animated scenes, maps and an open dataset. Every fact links to the verses and sources behind it and carries a confidence level.

Read the [manifesto](MANIFESTO.md) for the goals, principles and first milestone.

## Status

Planning. The first milestone is the Nativity, built end to end: data, world, scene and map.

## Development

Requires Node.js 22.12 or later.

```sh
npm install
npm test            # unit tests
npm run check       # structural checks on everything in data/
npm run build:data  # check, then compile data/ into build/world.json
npm run runner -- status  # the agent runner; see runner/README.md
```

The data format is described in [data/README.md](data/README.md) and defined by the JSON Schemas in [schema/](schema).

Agents do the work through the runner, a dispatcher that starts one agent run per job. See [runner/README.md](runner/README.md).

## License

Code is licensed under [MIT](LICENSE). Data in [data/](data) is licensed under [CC BY-SA 4.0](data/LICENSE).

Part of the [Hey Bible](https://heybible.org) project.
