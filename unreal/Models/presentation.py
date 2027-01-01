"""Builds the layout and the shots of the presentation in the temple (Luke 2:22-38).

    <Blender's own python3> unreal/Models/presentation.py [layout shots]

Needs numpy only. Reads build/unreal/presentation/scene.json (from `bun run unreal:scene nativity/presentation`) and what
journey.py and temple.py wrote to build/unreal/journey, and writes to build/unreal/presentation. It makes no models: the
land and the temple are those of the journey.
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import journey  # noqa: E402
import temple  # noqa: E402
from cast.stage import Stage  # noqa: E402
from country import Country  # noqa: E402
from field import shots  # noqa: E402

NEAR_M = 2600.0  # houses, trees and walls as far as this from the stage: what a visitor sees from above the courts
FLOOR_HALF_M, FLOOR_GAP_M = 26.0, 0.25


class Court:
    """The paving of the temple under the actors: the same heights that the app walks on."""

    def __init__(self, country, stage):
        self.stage = stage
        self.x, self.y, self.top = journey.temple_place(country)
        self.country = country

    def _land(self, x, y):
        return self.country.on_mesh(np.asarray(x, float) + self.x, np.asarray(y, float) + self.y) - self.top

    def height(self, x, y):
        return self.top + temple.heights(np.asarray(x, float) - self.x, np.asarray(y, float) - self.y, self._land)

    def standing(self, right, ahead):
        return self.height(*self.stage.to_map(np.asarray(right, float), np.asarray(ahead, float)))

    def write_floor(self):
        line = np.linspace(-FLOOR_HALF_M, FLOOR_HALF_M, round(2 * FLOOR_HALF_M / FLOOR_GAP_M) + 1)
        base = float(self.height(self.stage.x0, self.stage.y0))
        np.savez(os.path.join(self.stage.folder, 'floor.npz'), h=self.standing(*np.meshgrid(line, line)) - base, gap=FLOOR_GAP_M, half=FLOOR_HALF_M)
        print(f'the stage is {base:.1f} m up')


def near(items, x0, y0):
    """The things that stand near enough to be seen from the stage."""
    kept = {name: [i for i in some if np.hypot(i[0] - x0, i[1] - y0) < NEAR_M] for name, some in items.items()}
    return {name: some for name, some in kept.items() if some}


def layout(court, land, built, spots=None):
    stage = court.stage
    out = {'note': 'As in the layout.json of the journey.', 'stage': [stage.x0, stage.y0, float(court.height(stage.x0, stage.y0))], 'heading_deg': stage.heading,
           'land': land['land'], 'items': near(land['items'], stage.x0, stage.y0) | built['items'], 'spots': spots or {}}
    with open(os.path.join(stage.folder, 'layout.json'), 'w') as f:
        json.dump(out, f)
    print(f'{sum(map(len, out["items"].values()))} things in {len(out["items"])} kinds')


def build(name, only):
    """Builds the stage of a scene in the courts: `name` is its folder in build/unreal."""
    steps = ('layout', 'shots')
    only = only or steps
    unknown = set(only) - set(steps)
    if unknown:
        raise SystemExit(f'Unknown: {", ".join(sorted(unknown))}. Choose from {", ".join(steps)}.')
    court = Court(Country(journey.DATA), Stage(name))
    if 'layout' in only:
        court.write_floor()
        found = []
        for file in ('layout', 'temple'):
            with open(os.path.join(journey.DATA, f'{file}.json')) as f:
                found.append(json.load(f))
        layout(court, *found)
    if 'shots' in only:
        shots(court)


if __name__ == '__main__':
    build('presentation', sys.argv[1:])
