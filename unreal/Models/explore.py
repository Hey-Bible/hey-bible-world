"""What the app needs to let somebody walk over the land: the height of the ground, what blocks the way, and the roads.

    <Blender's own python3> unreal/Models/explore.py

Needs numpy only. Run `bun run unreal:journey`, journey.py and `bun run unreal:explore` first. Writes ground.bin and
arrivals.json to unreal/Content/Explore. unreal/Source reads them, so the order in `write` must match FHbwGround::Load.
"""
import json
import math
import os
import struct
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import journey  # noqa: E402
from country import HALF_M, Country, resample  # noqa: E402

OUT = os.path.join(os.path.dirname(HERE), 'Content', 'Explore')
WADE_M = 1.2  # how deep somebody stands in the Jordan
ROAD_GAP_M = 20.0
MAGIC = b'HBWG0001'


def walkable(country):
    """Heights to walk on: the land, but in the river its bed is raised, or people would walk under the water."""
    h = country.h.copy()
    for (x, y), z in zip(country.river, country.river_h):
        i, j = round((country.north - y) / country.step), round((x - country.west) / country.step)
        near = slice(max(0, i - 2), i + 3), slice(max(0, j - 2), j + 3)
        h[near] = np.maximum(h[near], z - WADE_M)
    return h


def blocks(layout):
    """Circles nobody can walk into: x, y, radius. Walls are rows of circles."""
    rows = []
    for name, items in layout['items'].items():
        for x, y, _, yaw, scale in items if name.startswith('house_') else ():
            rows.append((x, y, journey.HOUSE_RADIUS[int(name[-1])] * 0.85 * scale))
    turn = [(x, y, math.radians(yaw)) for x, y, _, yaw, _ in layout['items'].get('wall', ())]
    rows += [(x + d * math.cos(a), y + d * math.sin(a), 2.4) for x, y, a in turn for d in (-4.5, -1.5, 1.5, 4.5)]
    rows += [(x, y, 6.0) for x, y, *_ in layout['items'].get('tower', ())]
    w, l = journey.TEMPLE_HALF
    for x, y, *_ in layout['items'].get('temple', ()):
        rim = resample(np.array([(-w, -l), (w, -l), (w, l), (-w, l), (-w, -l)], float) * 0.98, 6.0)
        rows += [(x + a, y + b, 6.0) for a, b in rim]
    return np.array(rows, float).reshape(-1, 3)


def clear(x, y, solid, margin):
    return len(solid) == 0 or bool((np.hypot(solid[:, 0] - x, solid[:, 1] - y) - solid[:, 2]).min() > margin)


def arrival(stop, roads, solid):
    """Where somebody arrives at a village, on the road just outside it, or else the nearest open ground, and what they look at."""
    mx, my = stop['x'] + stop.get('off_m', (0, 0))[0], stop['y'] + stop.get('off_m', (0, 0))[1]
    away = 1.35 * max(stop['size_m']) + 40
    for road in roads:
        far = np.abs(np.hypot(road[:, 0] - mx, road[:, 1] - my) - away)
        for k in np.argsort(far)[:200]:
            if far[k] < 60 and clear(*road[k], solid, 3.0):
                return road[k].tolist(), [mx, my]
    for step in range(72):  # no road comes near: look around the village, from the south
        a = math.radians(-90 + (step + 1) // 2 * 5 * (-1) ** step)
        x, y = mx + away * math.cos(a), my + away * math.sin(a)
        if clear(x, y, solid, 3.0):
            return [x, y], [mx, my]
    raise RuntimeError(f"There is no open ground around {stop['place']}")


def temple_arrival(country, solid):
    """On the Mount of Olives side, east of the platform, where the front of the temple faces."""
    x, y, _ = journey.temple_place(country)
    for east in np.arange(journey.TEMPLE_HALF[0] + 120, 900, 20.0):
        if clear(x + east, y, solid, 4.0):
            return [x + float(east), y], [x, y]
    raise RuntimeError('There is no open ground east of the temple')


def write(path, country, ground, patches, solid, roads):
    with open(path, 'wb') as f:
        f.write(MAGIC)
        f.write(struct.pack('<iiddd', ground.shape[1], ground.shape[0], country.step, country.west, country.north))
        f.write(ground.astype('<f4').tobytes())
        f.write(struct.pack('<i', len(patches)))
        for x0, y0, axis, heights in patches:
            f.write(struct.pack('<iddd', len(axis), x0, y0, HALF_M))
            f.write(axis.astype('<f4').tobytes())
            f.write(heights.astype('<f4').tobytes())
        f.write(struct.pack('<i', len(solid)))
        f.write(solid.astype('<f8').tobytes())
        f.write(struct.pack('<i', len(roads)))
        for road in roads:
            f.write(struct.pack('<i', len(road)))
            f.write(road.astype('<f8').tobytes())


def main():
    country = Country(journey.DATA)
    with open(os.path.join(journey.DATA, 'layout.json')) as f:
        solid = blocks(json.load(f))
    patches = []
    for patch in journey.patches(country):
        axis, _, _, (heights, *_masks) = journey.patch_ground(patch)
        patches.append((patch.x0, patch.y0, axis, heights))
    order = [r['id'] for r in country.info['roads']]
    roads = [resample(country.roads[k], ROAD_GAP_M) for k in order]
    os.makedirs(OUT, exist_ok=True)
    write(os.path.join(OUT, 'ground.bin'), country, walkable(country), patches, solid, roads)

    fine = [country.roads[k] for k in order]
    arrivals = {stop['place']: arrival(stop, fine, solid) for stop in country.info['stops']}
    arrivals['place.jerusalem-temple'] = temple_arrival(country, solid)
    with open(os.path.join(OUT, 'arrivals.json'), 'w') as f:
        json.dump({
            'arrivals': {k: {'at': at, 'to': to} for k, (at, to) in arrivals.items()},
            'roads': [{'name': r['name'], 'km': r['km']} for r in country.info['roads']],
        }, f)
    print(f'{len(patches)} villages, {len(solid)} things in the way, {len(roads)} roads, {os.path.getsize(os.path.join(OUT, "ground.bin")) / 1e6:.0f} MB')


if __name__ == '__main__':
    main()
