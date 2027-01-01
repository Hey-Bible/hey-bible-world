"""Builds the floor, the layout and the shots of Gabriel's visit to Mary (Luke 1:26-38).

    <Blender's own python3> unreal/Models/annunciation.py [layout shots]

Needs numpy only. Reads build/unreal/annunciation/scene.json (from `bun run unreal:scene nativity/annunciation`) and what journey.py
wrote to build/unreal/journey, and writes to build/unreal/annunciation. The land is that of the journey, and the house is one of its
village houses. yard.py makes the courtyard before it. All of it is staging: scenes/nativity/annunciation.yaml says what we chose.
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import journey  # noqa: E402
import presentation  # noqa: E402
from cast.stage import Stage  # noqa: E402
from country import Country, Patch  # noqa: E402
from field import shots  # noqa: E402

# On the stage, in metres right of and forward from the viewpoint.
YARD = (-4.8, -0.4, 4.8, 8.3)  # left, front, right, back, with its walls
GATE = (4.4, 3.5, 4.8, 4.9)  # the gap in the wall on the right
PATH = (4.8, 3.1, 7.6, 5.3)  # the level ground outside the gate, where Gabriel comes from
HOUSE_AT = (0.0, 11.05)  # the middle of the house: its front wall stands on the back edge of the yard
ROOM_M = 9.5  # no other house stands nearer than this to the middle of the yard or of the house
ABOVE_M = 0.10  # so far the floor lies above the highest ground under it
GATE_ROOM_M = 14.0  # and this far from where Gabriel comes in, or his way would lead through a wall


def inside(right, ahead, box, rim=0.0):
    left, front, side, back = box
    return (right > left - rim) & (right < side + rim) & (ahead > front - rim) & (ahead < back + rim)


class Yard(presentation.Court):
    """The level floor of the courtyard and of the path to its gate, and the land around them."""

    def __init__(self, country, stage):
        self.stage = stage
        self.patch = Patch(country, next(s for s in country.info['stops'] if s['place'] == stage.scene['place']))
        right, ahead = np.meshgrid(np.arange(YARD[0], PATH[2] + 0.1, 0.25), np.arange(YARD[1], HOUSE_AT[1] + 3.0, 0.25))
        under = self.land(*stage.to_map(right, ahead))
        self.top = float(under.max()) + ABOVE_M
        print(f'the ground under the yard differs by {np.ptp(under):.2f} m')

    def land(self, x, y):
        """The fine ground around the village. The coarse mesh of the country lies up to half a metre lower."""
        return self.patch.ground(x, y)[0]

    def standing(self, right, ahead):
        right, ahead = np.asarray(right, float), np.asarray(ahead, float)
        land = self.land(*self.stage.to_map(right, ahead))
        return np.where(inside(right, ahead, YARD) | inside(right, ahead, PATH), self.top, land)

    def height(self, x, y):
        return self.standing(*self.stage.to_stage(np.asarray(x, float), np.asarray(y, float)))


def cleared(stage, kind, rows):
    """The things of the land that stay: nothing grows or stands in the yard, in the house or before the gate."""
    right, ahead = stage.to_stage(rows[:, 0], rows[:, 1])
    if kind.startswith(('house', 'tower')):
        return rows[(np.hypot(right, ahead - 4.0) > ROOM_M) & (np.hypot(right, ahead - HOUSE_AT[1]) > ROOM_M) & (np.hypot(right - PATH[2], ahead - PATH[1]) > GATE_ROOM_M)]
    rim = 2.5 if kind.startswith(('olive', 'palm')) else 0.4
    return rows[~(inside(right, ahead, YARD, rim) | inside(right, ahead, PATH, rim) | inside(right, ahead, (-5.6, 8, 5.9, 14.2), rim))]


def layout(yard):
    stage = yard.stage
    with open(os.path.join(journey.DATA, 'layout.json')) as f:
        land = json.load(f)
    near = presentation.near(land['items'], stage.x0, stage.y0)
    kept = {kind: cleared(stage, kind, np.array(rows, float)).tolist() for kind, rows in near.items()}

    def put(kind, right, ahead, up, scale=1.0, facing=0.0):
        x, y = stage.to_map(right, ahead)
        kept.setdefault(kind, []).append([float(x), float(y), float(up), -stage.heading - facing, scale])

    put('yard', 0, 0, yard.top)
    put('house_1', *HOUSE_AT, yard.top)
    for k, place in enumerate(next(p['placements'] for p in stage.scene['props'] if p['kind'] == 'olive-tree')):
        put(f'olive_{k % 2}', *place['at'], yard.standing(*place['at']), place.get('scale', 1.0), place.get('facing_deg', 0.0))
    angel = next(m['at'] for m in stage.figures() if m['pose'] == 'telling')
    # Between the two and above them. Close behind his head it makes the strands of his hair shine red.
    spots = {'angel': [*map(float, stage.to_map(angel[0] - 1.1, angel[1] - 1.0)), yard.top + 2.6]}
    presentation.layout(yard, {**land, 'items': {kind: rows for kind, rows in kept.items() if rows}}, {'items': {}}, spots)


def main():
    steps = ('layout', 'shots')
    only = sys.argv[1:] or steps
    unknown = set(only) - set(steps)
    if unknown:
        raise SystemExit(f'Unknown: {", ".join(sorted(unknown))}. Choose from {", ".join(steps)}.')
    yard = Yard(Country(journey.DATA), Stage('annunciation'))
    if 'layout' in only:
        yard.write_floor()
        layout(yard)
    if 'shots' in only:
        shots(yard)


if __name__ == '__main__':
    main()
