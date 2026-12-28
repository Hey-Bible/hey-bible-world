# Data that has to prove itself

2026-12-13 · pull requests [16](https://github.com/Hey-Bible/hey-bible-world/pull/16), [17](https://github.com/Hey-Bible/hey-bible-world/pull/17), [18](https://github.com/Hey-Bible/hey-bible-world/pull/18), [20](https://github.com/Hey-Bible/hey-bible-world/pull/20), [21](https://github.com/Hey-Bible/hey-bible-world/pull/21), [22](https://github.com/Hey-Bible/hey-bible-world/pull/22)

## Asked

Before anything was drawn, the project needed data that could be trusted: every claim tied to a verse or a source, and checks that an agent could not talk its way past.

## Built

Claude built these in sessions on Bobby's laptop. The pull requests were opened on December 13 and 14 and merged between December 25 and 27.

- **The scaffold** ([16](https://github.com/Hey-Bible/hey-bible-world/pull/16)): TypeScript on Bun, one YAML file per person, place, event or period, JSON Schemas and CI.
- **The source registry** ([17](https://github.com/Hey-Bible/hey-bible-world/pull/17)): eight imported sources and one rejected one. Every file is pinned by its address, its SHA-256 hash and its size, and its license was checked before import.
- **The validator** ([18](https://github.com/Hey-Bible/hey-bible-world/pull/18)): checks with no AI in them. It confirms that a cited verse exists and that the passage mentions its subject.
- **The verifier** ([20](https://github.com/Hey-Bible/hey-bible-world/pull/20)): a second AI model reads each claim against the evidence it cites. The validator can prove that Micah 5:2 mentions Bethlehem. Only the verifier can tell that the verse does not say Micah lived there. Grok answers by default, because Claude writes the data and a different model should check it.
- **The terrain** ([21](https://github.com/Hey-Bible/hey-bible-world/pull/21)): the land from Nazareth to Bethlehem from NASA SRTM heights, at about 30 meters.
- **The Nativity data** ([22](https://github.com/Hey-Bible/hey-bible-world/pull/22)): 16 people, 11 places, 15 events and 1 period from Matthew 1–2 and Luke 1–2.

## Went wrong

- When Joseph later ran the verifier over the Nativity data, it read 225 claims and alternatives. It contradicted none of them, but 25 said slightly more than their sources do. Joseph reworded those before the data merged.
- The shepherds' fields have no coordinates in the data, because no source the project uses gives a location.
- No corrections for first-century land are included yet. The modern Dead Sea is lower than it was, for example. Each correction needs a source first.

## Decided

Open questions keep every sourced position: the year of the birth, the census, the "inn", the cave, the road to Bethlehem, the homeland of the magi and the star.
