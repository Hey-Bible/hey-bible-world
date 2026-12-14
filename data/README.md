# Data

The Hey Bible World knowledge graph: one YAML file per entity.

| Folder | Entity | Id prefix |
|---|---|---|
| `people/` | A person, or a group such as the shepherds | `person.` |
| `places/` | A settlement, region, landform, body of water, building or route | `place.` |
| `events/` | An event in the biblical narrative | `event.` |
| `periods/` | A span of history, such as the reign of Herod the Great | `period.` |

The file name is the part of the id after the dot: `place.bethlehem-judah` lives in `places/bethlehem-judah.yaml`. Ids are permanent once merged.

## Claims

Everything we say about an entity is a claim with evidence. Each claim has:

- `id`: unique within the entity and permanent once merged.
- `claim`: one plain sentence.
- `basis`: the kind of support (`scripture-explicit`, `scholarly-consensus`, `scholarly-majority`, `tradition`, `single-source` or `divided`). The validator assigns the confidence level from the basis and the evidence. Entries never state a confidence level.
- `evidence`: at least one item. A `scripture` item cites a passage. A `source` item cites an entry in `sources/registry.yaml` with an exact `quote` from it, or a `record` id in a structured dataset.
- `alternatives`: competing positions on the same question, each with its own basis and evidence. The main claim is the one scenes use by default.

Years use historical numbering: negative is BC, positive is AD, and there is no year 0.

The schemas in [`../schema`](../schema) are the full definition. An example lives in [`../test/fixtures/sample`](../test/fixtures/sample). It is a test fixture, and its coordinates and quotes are illustrative.

## License

The data in this folder is licensed under [CC BY-SA 4.0](LICENSE).
