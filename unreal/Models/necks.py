"""Finds the neck of everybody in the crowd who can turn their head, for the material that turns it.

    <Blender's own python3> unreal/Models/necks.py

Needs numpy only. Run cast_crowd.py first: this reads its models in build/unreal/crowd and writes necks.json beside them, which
unreal/Scripts/crowd.py reads. A look that is not recorded is left out. The eyes say where a head is, and the rest follows from how the two looks are built.
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import moments  # noqa: E402
from cast.crowd import NOTICES, PEOPLE  # noqa: E402

CROWD = os.path.join(os.path.dirname(os.path.dirname(HERE)), 'build', 'unreal', 'crowd')
# For each look, the part that has the eyes, and then as shares of how tall a person stands: how far behind the eyes the neck is, how far
# below them nothing turns any more and everything turns, and how far from the neck a head and its cloth reach.
BUILT = {'real': ('eyes', 0.052, 0.155, 0.080, 0.125), 'story': ('ink', 0.078, 0.180, 0.125, 0.185)}


def height(parts):
    return max(points[:, 2].max() for points in parts.values())


def neck(look, parts, tall):
    """Where a head turns, in centimetres as Unreal has them: x, y forwards, the heights where it begins and ends, and its reach.
    `tall` is how high this person is on their feet, in metres: who sits is lower, but their head is as big."""
    slot, behind, low, high, reach = BUILT[look]
    eyes = parts[slot]
    eyes = eyes[eyes[:, 2] > eyes[:, 2].max() - 0.05]  # a drawn mouth is in ink too
    middle = (eyes.max(0) + eyes.min(0)) / 2
    front = -eyes[:, 1].min()  # a model faces -y
    return {'x': 100 * middle[0], 'y': 100 * (front - behind * tall), 'low': 100 * (middle[2] - low * tall), 'high': 100 * (middle[2] - high * tall), 'reach': 100 * reach * tall}


def main():
    out = {}
    recorded = [look for look in BUILT if os.path.isdir(os.path.join(CROWD, look))]
    if not recorded:
        raise SystemExit(f'Nobody is recorded in {CROWD}. Run unreal/Models/cast_crowd.py first.')
    for look in recorded:
        def parts_of(name):
            return moments.read_glb_parts(os.path.join(CROWD, look, f'{name}.glb'))
        for who, clips in PEOPLE.items():
            for clip in set(clips) & set(NOTICES):
                name = f'{who}_{clip}'
                parts = parts_of(name)
                found = neck(look, parts, height(parts_of(f'{who}_listen') if clip == 'sit' else parts))
                out.setdefault(look, {})[name] = {key: round(float(value), 2) for key, value in found.items()}
    with open(os.path.join(CROWD, 'necks.json'), 'w') as f:
        json.dump(out, f, indent=1, sort_keys=True)
    print(', '.join(f'{look}: {len(some)} necks' for look, some in out.items()))


if __name__ == '__main__':
    main()
