"""Builds the ground, the props and the shots of the birth of Jesus (Luke 2:6-7, 2:15-16).

    <Blender's own python3> unreal/Models/birth.py [ground layout shots]

Needs numpy only. Reads build/unreal/birth/scene.json (from `bun run unreal:scene nativity/birth`) and
build/unreal/journey, and writes to build/unreal/birth. stable.py makes the house, the cave and the shelter;
cast_story.py and cast_real.py make the people and animals.
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from cast.stage import Stage  # noqa: E402
from country import Country  # noqa: E402
from field import Field, shots  # noqa: E402
from journey import DATA as JOURNEY, Items  # noqa: E402
from shapes import fbm, smoothstep  # noqa: E402

LEDGE_M = 3.0  # just under the top of the rock in stable.py
HOUSE_AT = (0.3, 7.6, 3.2)  # the house on the rock: right, forward and up
LAMP_M = 1.95
REACH_M = 4000.0
LAMPS = 22


def carved(side, ahead, natural):
    """Heights above the yard: level in front, up to the ledge behind, and level again under the rock, where the cave is."""
    away = np.abs(side)
    ramp = smoothstep(1.4, 3.2 + np.maximum(0, away - 9) * 0.9, ahead)
    built = LEDGE_M * ramp
    hollow = (1 - smoothstep(6.4, 7.3, away)) * (1 - smoothstep(10.2, 11.2, ahead))
    built = built * (1 - hollow)
    mine = 1 - smoothstep(13.5, 25, np.hypot(side, (ahead + 1.5) * 0.92))
    return built * mine + natural * (1 - mine), mine


class Hillside(Field):
    """The edge of the village, with a yard cut into the slope."""

    name = 'ground_birth'

    def shaped(self, h):
        side, ahead = self.stage.to_stage(self.x, self.y)
        near = np.hypot(side, ahead) < 1.0
        self.yard = float(h[near].mean()) - 0.6
        done, self.mine = carved(side, ahead, h - self.yard)
        self.wall = self.wall * (1 - self.mine)
        trodden = smoothstep(0.30, 0.62, 1.25 - np.hypot(side / 9, (ahead + 2) / 9))
        cave = (np.abs(side) < 6) & (ahead > 0) & (ahead < 11)  # no grass grows under the rock
        self.track = np.maximum(self.track, 0.8 * np.where(cave, 1.0, self.mine * trodden))
        return done + self.yard

    def bumps(self, x, y):
        return super().bumps(x, y) * (1 - 0.65 * self.mine)


def thinned(kind, rows, field):
    """The items of the journey that stay. The yard is empty, and no neighbour stands on our house."""
    side, ahead = field.stage.to_stage(rows[:, 0], rows[:, 1])
    far = np.hypot(side, ahead)
    clear = 17.0 if kind.startswith('house') else 14.0
    behind_camera = (np.abs(side + 3) < 8) & (ahead < 0) & (ahead > -26)
    return rows[(far > clear) & (far < REACH_M) & ~behind_camera]


def surroundings(field, journey):
    """What stands around the yard in every scene at this house: the things of the journey, trees and rocks. Also
    returns a function that puts down a model of the scene itself."""
    stage, items = field.stage, Items()
    for kind, rows in journey['items'].items():
        rows = thinned(kind, np.array(rows), field)
        near = np.hypot(rows[:, 0] - stage.x0, rows[:, 1] - stage.y0) < (26 if kind.startswith('house') else 160)
        rows[near, 2] = field.height(rows[near, 0], rows[near, 1])
        if len(rows):
            items.put(kind, *rows.T)

    def put(kind, right, ahead, up, scale=1.0, facing=0.0):
        """Models of this scene are built in stage axes."""
        x, y = stage.to_map(right, ahead)
        items.put(kind, x, y, up, -stage.heading - facing, scale)

    props = {p['kind']: p['placements'] for p in stage.scene['props']}
    for prop, kinds, sunk in (('olive-tree', ('olive_0', 'olive_1'), 0), ('rock', ('rock_0', 'rock_1', 'rock_2'), 0.12)):
        for k, place in enumerate(props[prop]):
            x, y = stage.to_map(*place['at'])
            size = place.get('scale', 1)
            items.put(kinds[k % len(kinds)], x, y, float(field.height(x, y)) - sunk * size, 90 - stage.heading - place.get('facing_deg', 0), size)
    return items, put


def grass(rng, field, items):
    stage, n = field.stage, 15000
    side, ahead = rng.uniform(-30, 30, n), rng.uniform(-26, 30, n)
    trodden = 1.25 - np.hypot(side / 9, (ahead + 2) / 9)
    on_rock = (np.abs(side) < 9.6) & (ahead > 0.4) & (ahead < 13)
    keep = ~on_rock & (fbm(side / 3.5 + 50, ahead / 3.5 + 50, 50, 3) - np.clip(trodden, 0, 1) * 0.8 > rng.uniform(0.38, 0.62, n))
    x, y = stage.to_map(side[keep], ahead[keep])
    items.spread(rng, [f'tuft_{k}' for k in range(3)], x, y, field.height(x, y), rng.uniform(0.5, 1.2, len(x)))


def village_lamps(rng, stage, items):
    """A few houses of the village have a light."""
    homes = np.concatenate([np.array(v) for k, v in items.done().items() if k.startswith('house')])
    homes = homes[np.hypot(homes[:, 0], homes[:, 1]) < 600]
    lit = homes[rng.choice(len(homes), min(LAMPS, len(homes)), replace=False)]
    to = np.stack([stage.x0 - lit[:, 0], stage.y0 - lit[:, 1]], -1)
    to /= np.linalg.norm(to, axis=1, keepdims=True)
    items.put('lamp', lit[:, 0] + to[:, 0] * 7, lit[:, 1] + to[:, 1] * 7, lit[:, 2] + rng.uniform(2.0, 3.6, len(lit)), 0, rng.uniform(0.4, 0.7, len(lit)))


def write_layout(field, journey, items, spots):
    """What the Unreal script reads: where the land, the things and the lights go."""
    stage = field.stage
    land = dict(journey['land'])
    x, y = land.pop('ground_bethlehem_judah')
    done, base = items.done(), field.height(stage.x0, stage.y0)
    with open(os.path.join(stage.folder, 'layout.json'), 'w') as f:
        json.dump({'note': 'Metres east and north of Bethlehem and above sea level; [x, y, z, yaw, scale]. Staging, not claims.',
                   'land': land | {field.name: [x, y]}, 'stage': [stage.x0, stage.y0, float(base)], 'heading_deg': stage.heading, 'spots': spots, 'items': done}, f)
    print(f'{sum(map(len, done.values()))} things; the yard is {base:.1f} m up')


def layout(field, journey):
    stage, rng = field.stage, np.random.default_rng(8)
    base = float(field.height(stage.x0, stage.y0))
    items, put = surroundings(field, journey)
    props = {p['kind']: p['placements'] for p in stage.scene['props']}
    for place in props['house-with-cave']:
        right, ahead = place['at']
        put('stable_rock', right, ahead, base)
        put('stable_house', right + HOUSE_AT[0], ahead + HOUSE_AT[1], base + HOUSE_AT[2])
    for place in props['wooden-shelter']:
        put('shelter', *place['at'], base)
    for place in props['manger']:
        put('manger', *place['at'], float(field.height(*stage.to_map(*place['at']))))
    put('oil_lamp', *props['oil-lamp'][0]['at'], base + LAMP_M)
    grass(rng, field, items)

    # Straw on the floor of the cave and under the shelter, thickest at the back.
    n = 150
    side, ahead = rng.normal(size=n) * 1.5, rng.uniform(-1.6, 5.6, n)
    keep = (np.abs(side) < 2.9) & (rng.random(n) < 0.35 + 0.12 * ahead)
    x, y = stage.to_map(side[keep], ahead[keep])
    items.spread(rng, ['straw_0', 'straw_1'], x, y, field.height(x, y), rng.uniform(0.8, 1.3, len(x)))

    village_lamps(rng, stage, items)

    def spot(right, ahead, up):
        return [*map(float, stage.to_map(right, ahead)), base + up]

    lamp = props['oil-lamp'][0]['at']
    spots = {'lamp': spot(*lamp, LAMP_M), 'flame': spot(lamp[0], lamp[1] - 0.115, LAMP_M + 0.02), 'cave': spot(0, 3.6, 1.9), 'yard': spot(0, -3.0, 1.9),
             'windows': [spot(HOUSE_AT[0] + x, HOUSE_AT[1] + y - 0.5, HOUSE_AT[2] + 1.6) for x, y in ((-2.7, -2.4), (2.9, -1.7))]}
    write_layout(field, journey, items, spots)


def main():
    steps = ('ground', 'layout', 'shots')
    only = sys.argv[1:] or steps
    unknown = set(only) - set(steps)
    if unknown:
        raise SystemExit(f'Unknown: {", ".join(sorted(unknown))}. Choose from {", ".join(steps)}.')
    stage = Stage('birth')
    os.makedirs(os.path.join(stage.folder, 'models'), exist_ok=True)
    field = Hillside(Country(JOURNEY), stage)
    if 'ground' in only:
        field.write(field.name)
    if 'layout' in only:
        with open(os.path.join(JOURNEY, 'layout.json')) as f:
            layout(field, json.load(f))
    if 'shots' in only:
        shots(field)


if __name__ == '__main__':
    main()
