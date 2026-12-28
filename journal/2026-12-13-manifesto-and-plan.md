# A manifesto and fourteen issues

2026-12-13 · [manifesto](../MANIFESTO.md) · [pull request 2](https://github.com/Hey-Bible/hey-bible-world/pull/2)

## Asked

Bobby wanted a 3D reconstruction of the lands of the Bible that anyone could explore, film, map or query, with a source behind every hill, village and event. The project started from an interview with him about what it should be and what it must never do.

## Built

- **The manifesto.** One knowledge graph of people, places and events, joined to real terrain, with four ways to see it: an explorable world, animated scenes, maps and an open dataset.
- **The rules that came out of the interview.** Scripture comes first and every claim is cited. Every fact carries a confidence level. Disagreement stays visible. God the Father and the Holy Spirit are never drawn as a human figure.
- **The first milestone:** the Nativity, built end to end as data, world, scene and map.
- **Fourteen issues,** opened in under half an hour that evening, covering the scaffold, the sources, the validator, the verifier, the Nativity data, the terrain, the scenes, the map, the web viewer, and the machinery to run agents and review their work.

Claude wrote these in sessions on Bobby's laptop. Joseph did not exist yet.

## Went wrong

The first version of the approval rules promised two things that do not fit together: agents that work around the clock, and a person who merges every pull request. [Pull request 2](https://github.com/Hey-Bible/hey-bible-world/pull/2) rewrote them so that people decide how things look, which way the project goes and what the rules are, and everything else merges on its checks.

Five of the fourteen issues were about machinery for running and reviewing agents: a runner, a merge gate, review tasks, an asset store and a livestream. That weighting caused the [change of direction](2026-12-25-change-of-direction.md) twelve days later.

## Decided

- The repository is public from the first commit. Code is MIT and data is CC BY-SA 4.0.
- The data does not depend on an art style. The same world can be drawn in the Hey Bible storybook look or a realistic one.
