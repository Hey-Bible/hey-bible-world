"""Builds the ground, the layout and the shots of the visit of the wise men (Matthew 2:9-11).

    <Blender's own python3> unreal/Models/magi.py [ground layout shots]

Needs numpy only. Reads build/unreal/magi/scene.json (from `bun run unreal:scene nativity/magi`) and
build/unreal/journey, and writes to build/unreal/magi. The hillside is the one of birth.py. room.py makes the house
with its room; the rock and the shelter are those of stable.py.
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import birth  # noqa: E402
from cast.stage import Stage  # noqa: E402
from country import Country  # noqa: E402
from field import shots  # noqa: E402
from journey import DATA as JOURNEY  # noqa: E402

FLOOR_M = 3.5  # the floor of the room and the terrace before it, above the yard
HOUSE_AT = birth.HOUSE_AT[:2]  # right and forward
ROOM = (-3.75, 5.55, 1.35, 9.85)  # inside the walls: left, front, right, back
TERRACE = (-4.4, 1.35, 6.3)  # left, front, right; it ends at the house
NICHES = [(-0.7, 9.85, 1.15, (0, 1)), (-3.75, 6.7, 1.2, (-1, 0)), (-1.5, 5.55, 1.2, (0, -1))]  # where lamps stand: right, forward, up, and which way the wall is
LAMP_M = 1.78  # the lamp that hangs from a beam, above the floor
LAMP_AT = (-2.55, 6.95)
STAR_M = 10.6  # above the yard


class Terrace(birth.Hillside):
    """The same hillside, with a house that people walk into."""

    name = 'ground_magi'

    def standing(self, right, ahead):
        ground = super().standing(right, ahead)
        base = super().standing(0.0, 0.0)
        left, front, side = TERRACE
        built = (np.asarray(right) > left) & (np.asarray(right) < side) & (np.asarray(ahead) > front) & (np.asarray(ahead) < ROOM[3] + 0.3)
        return np.where(built, base + FLOOR_M, ground)


def check_house(placements):
    """The floor, the terrace and the lamps have fixed places, so the house cannot be moved in the plan."""
    if placements != [{'at': [0, 0]}]:
        raise SystemExit(f'The house-with-room must have one placement, at [0, 0] and with nothing else set, not {placements}. Its room and terrace are fixed in magi.py.')


def layout(field, journey):
    stage, rng = field.stage, np.random.default_rng(8)
    base = float(field.height(stage.x0, stage.y0))
    items, put = birth.surroundings(field, journey)
    props = {p['kind']: p['placements'] for p in stage.scene['props']}
    check_house(props['house-with-room'])
    floor = base + FLOOR_M
    put('stable_rock', 0, 0, base)
    put('magi_house', *HOUSE_AT, floor)
    put('room_things', 0, 0, floor)
    for place in props['wooden-shelter']:
        put('shelter', *place['at'], base)
    put('oil_lamp', *LAMP_AT, floor + LAMP_M)
    for x, y, up, (dx, dy) in NICHES:
        put('wall_lamp', x + 0.07 * dx, y + 0.07 * dy, floor + up + 0.02, facing=np.degrees(np.arctan2(dx, dy)))
    birth.grass(rng, field, items)
    birth.village_lamps(rng, stage, items)

    def spot(right, ahead, up):
        return [*map(float, stage.to_map(right, ahead)), up]

    star = props['star'][0]['at']
    spots = {'lamp': spot(*LAMP_AT, floor + LAMP_M), 'flame': spot(LAMP_AT[0], LAMP_AT[1] - 0.115, floor + LAMP_M + 0.02),
             'niches': [spot(x - 0.05 * dx, y - 0.05 * dy, floor + up + 0.07) for x, y, up, (dx, dy) in NICHES],
             'room': spot(-0.9, 6.3, floor + 2.0), 'door': spot(-0.1, 4.0, floor + 2.7), 'yard': spot(-1.0, -3.0, base + 3.0), 'star': spot(*star, base + STAR_M),
             'windows': [spot(birth.HOUSE_AT[0] + x, birth.HOUSE_AT[1] + y - 0.5, floor + 1.6) for x, y in ((-2.7, -2.4), (2.9, -1.7))]}
    birth.write_layout(field, journey, items, spots)


def main():
    steps = ('ground', 'layout', 'shots')
    only = sys.argv[1:] or steps
    unknown = set(only) - set(steps)
    if unknown:
        raise SystemExit(f'Unknown: {", ".join(sorted(unknown))}. Choose from {", ".join(steps)}.')
    stage = Stage('magi')
    os.makedirs(os.path.join(stage.folder, 'models'), exist_ok=True)
    field = Terrace(Country(JOURNEY), stage)
    if 'ground' in only:
        field.write(field.name)
    if 'layout' in only:
        with open(os.path.join(JOURNEY, 'layout.json')) as f:
            layout(field, json.load(f))
    if 'shots' in only:
        shots(field)


if __name__ == '__main__':
    main()
