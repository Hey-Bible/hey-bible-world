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
EYES_M = 1.65
ROAD_WORTH = 0.25  # to arrive on a road is worth as much as seeing a quarter more of the houses
MAGIC = b'HBWG0002'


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


def platforms(layout):
    """The top of the temple platform, to walk on above the land: x0, y0, x1, y1, height."""
    w, l = journey.TEMPLE_HALF
    return np.array([(x - w, y - l, x + w, y + l, top) for x, y, top, *_ in layout['items'].get('temple', ())], float).reshape(-1, 5)


def buildings(layout):
    """Boxes nobody can stand in, for somebody who lands on the platform: x0, y0, x1, y1."""
    return np.array([(x + x0, y + y0, x + x1, y + y1) for x, y, *_ in layout['items'].get('temple', ())
                     for x0, y0, x1, y1 in (*journey.TEMPLE_WALLS, journey.TEMPLE_COURT)], float).reshape(-1, 4)


def clear(x, y, solid, margin):
    return len(solid) == 0 or bool((np.hypot(solid[:, 0] - x, solid[:, 1] - y) - solid[:, 2]).min() > margin)


def crowns(layout):
    """Trees that can hide a village: x, y and how wide."""
    rows = [(x, y, (3.5 if name.startswith('olive') else 2.5) * scale)
            for name, items in layout['items'].items() if name.startswith(('olive_', 'palm_')) for x, y, _, _, scale in items]
    return np.array(rows, float).reshape(-1, 3)


def seen(at, tops, height, hiders):
    """Which of the points `tops` (x, y, z) somebody at `at` can see past the ground and the trees and houses close by."""
    eye = float(height(*at)) + EYES_M
    way = tops[:, :2] - at
    far = np.hypot(*way.T)
    t = np.linspace(0.02, 0.97, 120)
    x, y = at[0] + way[:, :1] * t, at[1] + way[:, 1:] * t
    free = (height(x, y) < eye + (tops[:, 2:] - eye) * t).all(1)
    near = hiders[np.hypot(hiders[:, 0] - at[0], hiders[:, 1] - at[1]) < 70]
    along = (way / far[:, None]) @ (near[:, :2] - at).T
    aside = np.abs((way[:, :1] / far[:, None]) * (near[:, 1] - at[1]) - (way[:, 1:] / far[:, None]) * (near[:, 0] - at[0]))
    return free & ~((along > 0) & (along < far[:, None] - 10) & (aside < near[:, 2])).any(1)


def arrival(stop, roads, solid, tops, height, trees):
    """The spot near a village with the best view of its houses, on a road if a road is about as good, and the middle of what it sees."""
    middle = np.array([stop['x'], stop['y']], float) + stop.get('off_m', (0, 0))
    size = max(stop['size_m'])
    spots = [(p, ROAD_WORTH) for road in roads for p in road[::4] if 0.5 * size + 40 < math.hypot(*(p - middle)) < 1.8 * size + 80]
    for away in (0.7 * size + 40, size + 60, 1.4 * size + 80):
        spots += [(middle + away * np.array([math.cos(a), math.sin(a)]), 0.0) for a in np.radians(np.arange(0, 360, 7.5))]
    hiders = np.concatenate([trees, solid])
    some = tops[::max(1, len(tops) // 80)]
    best, worth = None, -1.0
    for at, more in spots:
        if not clear(*at, solid, 3.0):
            continue
        if len(trees) and (np.hypot(trees[:, 0] - at[0], trees[:, 1] - at[1]) - trees[:, 2]).min() < 5:
            continue
        view = seen(at, some, height, hiders)
        if view.any() and view.mean() + more > worth:
            best, worth = (at.tolist(), some[view, :2].mean(0).tolist()), view.mean() + more
    if not best:
        raise RuntimeError(f"There is no open ground around {stop['place']}")
    return best


def temple_arrival(country, solid, height, trees):
    """On the Mount of Olives, east of the platform: the front of the temple faces that way."""
    x, y, z = journey.temple_place(country)
    tops = np.array([[x + a, y + b, z + c] for a, b, c in ((20, 0, 40), (20, 0, 20), (62, 0, 9), (62, -34, 9), (62, 34, 9), (80, 0, 1))])
    w, l = journey.TEMPLE_HALF

    def walled(px, py):  # the wall around the platform hides its courts from below
        a, b = np.abs(np.asarray(px) - x), np.abs(np.asarray(py) - y)
        rim = (a < w) & (b < l) & ~((a < w - 14) & (b < l - 14))
        return np.where(rim, z + 11, height(px, py))
    best, worth = None, 0.0
    for east in np.arange(journey.TEMPLE_HALF[0] + 250, 1500, 25.0):
        for north in np.arange(-500, 501, 50.0):
            at = np.array([x + east, y + north])
            if not clear(*at, solid, 4.0):
                continue
            view = seen(at, tops, walled, trees).mean() - math.hypot(east, north) / 8000
            if view > worth:
                best, worth = at, view
    if best is None:
        raise RuntimeError('The temple cannot be seen from the east')
    return best.tolist(), [x, y]


def write(path, country, ground, patches, solid, tops, boxes, roads):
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
        for rows in (tops, boxes):
            f.write(struct.pack('<i', len(rows)))
            f.write(rows.astype('<f8').tobytes())
        f.write(struct.pack('<i', len(roads)))
        for road in roads:
            f.write(struct.pack('<i', len(road)))
            f.write(road.astype('<f8').tobytes())


def main():
    country = Country(journey.DATA)
    with open(os.path.join(journey.DATA, 'layout.json')) as f:
        layout = json.load(f)
    solid, trees = blocks(layout), crowns(layout)
    houses = np.array([row[:3] for name, items in layout['items'].items() if name.startswith('house_') for row in items], float) + [0, 0, 3]
    patches, fields = [], []
    for patch in journey.patches(country):
        axis, _, _, (heights, *_masks) = journey.patch_ground(patch)
        patches.append((patch.x0, patch.y0, axis, heights))
        fields.append(patch)
    order = [r['id'] for r in country.info['roads']]
    roads = [resample(country.roads[k], ROAD_GAP_M) for k in order]
    os.makedirs(OUT, exist_ok=True)
    write(os.path.join(OUT, 'ground.bin'), country, walkable(country), patches, solid, platforms(layout), buildings(layout), roads)

    fine = [country.roads[k] for k in order]
    arrivals = {}
    for stop, patch in zip(country.info['stops'], fields):
        def height(x, y, patch=patch):
            return patch.ground(np.asarray(x, float), np.asarray(y, float))[0]

        def near(rows, patch=patch):
            return rows[np.maximum(np.abs(rows[:, 0] - patch.x0), np.abs(rows[:, 1] - patch.y0)) < HALF_M]
        arrivals[stop['place']] = arrival(stop, fine, near(solid), near(houses), height, near(trees))
    x, y, _ = journey.temple_place(country)
    arrivals['place.jerusalem-temple'] = temple_arrival(country, solid, country.smooth, trees[np.hypot(trees[:, 0] - x, trees[:, 1] - y) < 1800])
    with open(os.path.join(OUT, 'arrivals.json'), 'w') as f:
        json.dump({
            'arrivals': {k: {'at': at, 'to': to} for k, (at, to) in arrivals.items()},
            'roads': [{'name': f"{r['id'].capitalize()} road", 'km': r['km']} for r in country.info['roads']],
        }, f)
    print(f'{len(patches)} villages, {len(solid)} things in the way, {len(roads)} roads, {os.path.getsize(os.path.join(OUT, "ground.bin")) / 1e6:.0f} MB')


if __name__ == '__main__':
    main()
