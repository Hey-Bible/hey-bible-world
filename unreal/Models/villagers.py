"""Says who is in Bethlehem, where they stand, sit and walk, and where the well and the animals are.

    <Blender's own python3> unreal/Models/villagers.py

Needs numpy only. Run journey.py first: this reads its layout and writes crowd_bethlehem.json to unreal/Content/Explore, which
HbwCrowd.cpp reads. Who is where is ours. The Bible gives the well by the gate (2 Samuel 23:15) and, elsewhere, that women drew
water towards evening and carried it on the shoulder (Genesis 24:11 and 15). The app shows late afternoon.

Metres east and north of place.bethlehem-judah.
"""
import heapq
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build  # noqa: E402
import crowd  # noqa: E402
import journey  # noqa: E402
from country import Country, Patch, resample  # noqa: E402
from land import TRACK  # noqa: E402

CELL_M = 0.5
AREA = (-190.0, -140.0, 150.0, 130.0)  # west, south, east, north
STEEP = 0.45  # nobody chooses a path that rises more than this
HALF_M = 1.1  # whoever goes keeps this far to the right of the middle of a lane, and so does whoever comes back
STAIR = (1.1, 4.0)  # how wide an outside stair is, and how long
WELL = (9.0, 8.0)  # where the road reaches the first houses: the village has no gate of its own
WELL_LOOKS = 20

# Lanes that people walk down and back: where they lead, and metres a second.
LANES = {
    'road': (((-15, 9), (-70, 37), (-120, 57), (-150, 78)), 1.10),
    'water': (((4, 2.5), (0, -28), (-8, -50)), 0.85),
    'east': (((18, 1), (29, -14), (40, -40)), 0.85),
    'street': (((-38, -98), (-20, -86), (45, -73), (118, -78)), 1.00),
    'south': (((42, -100), (78, -104), (112, -90)), 0.90),
    'west': (((-50, -12), (-56, -60), (-52, -84)), 0.85),
}
ONE, PAIR = ((0.0, 0.0),), ((-0.42, 0.0), (0.42, 0.15))
# Who walks there: the lane, how far along the way there and back they are (0 to 1), and who does what.
WALKS = [
    ('road', 0.04, PAIR, ('man_walk', 'youth_walk')), ('road', 0.17, ONE, ('merchant_walk',)), ('road', 0.30, PAIR, ('elder_walk', 'man_walk')), ('road', 0.44, ONE, ('man_walk',)),
    ('road', 0.58, PAIR, ('woman_walk', 'man_walk')), ('road', 0.70, PAIR, ('merchant_walk', 'merchant_walk')), ('road', 0.82, ONE, ('woman_walk',)), ('road', 0.93, PAIR, ('matron_walk', 'youth_walk')),
    ('water', 0.05, ONE, ('woman_carry',)), ('water', 0.20, PAIR, ('woman_carry', 'matron_carry')), ('water', 0.40, ONE, ('matron_carry',)), ('water', 0.62, ONE, ('woman_walk',)), ('water', 0.85, ONE, ('youth_walk',)),
    ('east', 0.06, ONE, ('matron_carry',)), ('east', 0.22, ONE, ('woman_carry',)), ('east', 0.42, PAIR, ('woman_carry', 'youth_walk')), ('east', 0.65, ONE, ('man_walk',)), ('east', 0.85, ONE, ('matron_walk',)),
    ('street', 0.03, ONE, ('man_walk',)), ('street', 0.11, PAIR, ('woman_walk', 'matron_walk')), ('street', 0.21, ONE, ('elder_walk',)), ('street', 0.31, PAIR, ('man_walk', 'merchant_walk')), ('street', 0.42, ONE, ('woman_carry',)),
    ('street', 0.52, PAIR, ('youth_walk', 'man_walk')), ('street', 0.62, ONE, ('matron_carry',)), ('street', 0.72, PAIR, ('elder_walk', 'youth_walk')), ('street', 0.82, ONE, ('merchant_walk',)), ('street', 0.92, PAIR, ('woman_walk', 'woman_carry')),
    ('south', 0.10, ONE, ('man_walk',)), ('south', 0.45, PAIR, ('woman_walk', 'youth_walk')), ('south', 0.75, ONE, ('elder_walk',)),
    ('west', 0.08, ONE, ('woman_carry',)), ('west', 0.35, PAIR, ('man_walk', 'elder_walk')), ('west', 0.60, ONE, ('matron_walk',)), ('west', 0.82, ONE, ('youth_walk',)),
]
# People who stand and talk: where, how far each is from the middle, and who. The first one speaks.
CIRCLES = [
    (-20.0, 24.0, 0.85, ('man', 'merchant', 'elder')), (-78.0, 32.0, 0.80, ('elder', 'youth')), (20.0, 7.0, 0.80, ('man', 'elder')), (-4.0, 3.5, 0.80, ('merchant', 'man')),
    (12.0, -47.0, 0.85, ('matron', 'woman', 'youth')), (22.0, -85.0, 0.80, ('man', 'man')), (60.0, -84.0, 0.85, ('merchant', 'woman', 'matron')), (84.0, -84.5, 0.80, ('woman', 'matron')),
    (-26.0, -78.0, 0.85, ('elder', 'man', 'man')), (62.0, -94.5, 0.80, ('woman', 'youth')), (108.0, -84.0, 0.80, ('man', 'elder')),
]
AT_WELL_M = 2.0  # from the middle of the well to who stands there
AT_WELL = [(200, 'matron_talk'), (168, 'woman_listen'), (232, 'woman_listen'), (310, 'youth_listen'), (120, 'woman_talk')]  # compass direction from the well. Its trough lies to the west
WELL_JARS = [(184, 1.45), (150, 1.55), (216, 1.50), (252, 1.40), (262, 1.62), (103, 1.50)]
DONKEYS = [(12.2, 9.6, 250.0), (-31.0, -80.5, 60.0), (100.0, -72.0, 200.0), (-88.0, 27.0, 120.0)]
FLOCK, FLOCK_WIDE, SHEEP = (-98.0, 15.0), (9.0, 6.0), 18
SHEPHERDS = [(-90.0, 20.5, 'youth_listen'), (-91.3, 21.3, 'elder_talk')]
SITTERS, DOOR_JARS = ('elder_sit', 'matron_sit', 'man_sit'), 22
SITTERS_APART_M = 9.0
SUN_DEG, IN_SUN_DEG = 238, 75  # where the late sun stands in the app, and how far a wall may turn from it: in the shade nobody sees who sits there
SEAT_OUT_M = 0.34  # from the wall to the middle of who sits before it


class Village:
    """The ground, and what stands on it."""

    def __init__(self, ground, items):
        self.ground = ground
        self.houses = [(int(name[-1]), *row) for name, rows in items.items() if name.startswith('house_') for row in rows]
        self.trees = np.array([row[:2] for name, rows in items.items() if name.startswith('olive_') for row in rows], float).reshape(-1, 2)
        west, south, east, north = AREA
        self.x, self.y = np.arange(west, east + CELL_M, CELL_M), np.arange(south, north + CELL_M, CELL_M)
        x, y = np.meshgrid(self.x, self.y)
        self.h = ground(x, y)
        self.slope = np.hypot(*np.gradient(self.h, CELL_M))
        self.room = self.free(x, y)

    def free(self, x, y):
        """Metres from a point to the next house or trunk."""
        x, y = np.asarray(x, float), np.asarray(y, float)
        best = np.full(np.broadcast(x, y).shape, 99.0)
        for kind, hx, hy, _, yaw, size in self.houses:
            a = math.radians(yaw)
            u, v = ((x - hx) * math.cos(a) + (y - hy) * math.sin(a)) / size, (-(x - hx) * math.sin(a) + (y - hy) * math.cos(a)) / size
            shape = build.SHAPES[kind]
            boxes = [room[:4] for room in shape['rooms']]
            if 'stair' in shape:
                sx, sy, _ = shape['stair']
                boxes.append((sx, sy, sx + STAIR[0], sy + STAIR[1]))
            for x0, y0, x1, y1 in boxes:
                out = np.hypot(np.maximum(np.maximum(x0 - u, u - x1), 0), np.maximum(np.maximum(y0 - v, v - y1), 0))
                deep = np.minimum(np.maximum(np.maximum(x0 - u, u - x1), np.maximum(y0 - v, v - y1)), 0)
                best = np.minimum(best, (out + deep) * size)
        for tx, ty in self.trees:
            if AREA[0] - 5 < tx < AREA[2] + 5 and AREA[1] - 5 < ty < AREA[3] + 5:
                best = np.minimum(best, np.hypot(x - tx, y - ty) - 0.6)
        return best

    def cell(self, x, y):
        return round((y - self.y[0]) / CELL_M), round((x - self.x[0]) / CELL_M)

    def way(self, points):
        """The easiest path past these points: level, and not along the walls."""
        near = np.minimum(self.room, np.hypot(*np.meshgrid(self.x - WELL[0], self.y - WELL[1])) - 2.2)
        cost = 1 + 14 * np.maximum(self.slope - 0.12, 0) + 2.5 * np.maximum(3.2 - near, 0) ** 2
        cost[(near < HALF_M + 0.9) | (self.slope > STEEP)] = 400
        path = [points[0]]
        for a, b in zip(points, points[1:]):
            path += [(self.x[j], self.y[i]) for i, j in walk(cost, self.cell(*a), self.cell(*b))[1:]]
        line = resample(np.array(path, float), 1.0)
        for _ in range(12):  # nobody walks from square to square
            line[1:-1] = (line[:-2] + 2 * line[1:-1] + line[2:]) / 4
        return resample(line, 1.0)


def walk(cost, start, goal):
    """The cheapest way over a grid from one cell to another."""
    best, came, heap = {start: 0.0}, {}, [(0.0, start)]
    steps = [(a, b, math.hypot(a, b)) for a in (-1, 0, 1) for b in (-1, 0, 1) if a or b]
    while heap:
        guess, at = heapq.heappop(heap)
        if at == goal:
            break
        if guess > best[at] + math.dist(at, goal) + 1e-6:
            continue  # a cheaper way here was found since
        for a, b, far in steps:
            to = at[0] + a, at[1] + b
            if not (0 <= to[0] < cost.shape[0] and 0 <= to[1] < cost.shape[1]):
                continue
            price = best[at] + far * cost[to]
            if price < best.get(to, math.inf):
                best[to], came[to] = price, at
                heapq.heappush(heap, (price + math.dist(to, goal), to))
    path = [goal]
    while path[-1] != start:
        path.append(came[path[-1]])
    return path[::-1]


def there_and_back(line, half):
    """A closed path down a line on its right side, and back on the other."""
    def side(path):
        along = np.gradient(path, axis=0)
        along /= np.linalg.norm(along, axis=1, keepdims=True)
        return path + half * np.stack([along[:, 1], -along[:, 0]], -1), along

    def turn(at, way):
        """Around the end, against the clock."""
        a = np.radians(np.linspace(-90, 90, 9)[1:-1])
        left = np.array([-way[1], way[0]])
        return at + half * (np.cos(a)[:, None] * way + np.sin(a)[:, None] * left)
    out, along = side(line)
    back, home = side(line[::-1])
    closed = np.concatenate([out, turn(line[-1], along[-1]), back, turn(line[0], home[-1])])
    long = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(np.concatenate([closed, closed[:1]]), axis=0), axis=1))])
    want = np.linspace(0, long[-1], round(long[-1] / 0.5), endpoint=False)
    loop = np.concatenate([closed, closed[:1]])
    return np.stack([np.interp(want, long, loop[:, k]) for k in (0, 1)], -1), long[-1]


def at_doors(village):
    """Beside each door a place on either side of it, before the same wall: x, y, and the direction somebody looks who sits there."""
    out = []
    for kind, hx, hy, hz, yaw, size in village.houses:
        shape, a = build.SHAPES[kind], math.radians(yaw)
        dx, dy = shape['doors'][0]
        room = next(r for r in shape['rooms'] if abs(r[1] - dy) < 0.01 and r[0] < dx < r[2])
        for u in (dx - 1.45, dx + 1.45):
            if not room[0] + 0.5 < u < room[2] - 0.5:
                continue
            v = dy - SEAT_OUT_M / size
            x, y = hx + size * (u * math.cos(a) - v * math.sin(a)), hy + size * (u * math.sin(a) + v * math.cos(a))
            i, j = village.cell(x, y)
            if not (0 <= i < len(village.y) and 0 <= j < len(village.x)):
                continue
            if village.slope[i, j] < 0.25 and abs(village.ground(np.array(x), np.array(y)) - hz) < 0.4:
                out.append((x, y, (180 - yaw) % 360))
    return out


def around(middle, compass_deg, far):
    a = math.radians(compass_deg)
    return middle[0] + far * math.sin(a), middle[1] + far * math.cos(a)


def flock(village, rng, taken):
    """Sheep that keep near each other, but not too near."""
    out = []
    for _ in range(4000):
        if len(out) == SHEEP:
            return out
        x, y = FLOCK + rng.normal(size=2) * FLOCK_WIDE
        if village.free(x, y) < 1.0 or any(math.dist((x, y), other[:2]) < 1.35 for other in (*out, *taken)):
            continue
        out.append((x, y, rng.uniform(0, 360)))
    raise RuntimeError('There is no room for the flock')


def people(village):
    """The lanes, and everybody, for the app."""
    rng = np.random.default_rng(11)
    dressed = crowd.Wardrobe(rng).dressed
    rounds, out, names, lengths = [], [], list(LANES), {}
    for name, (points, speed) in LANES.items():
        path, lengths[name] = there_and_back(village.way(points), HALF_M)
        rounds.append({'name': name, 'long': lengths[name], 'speed': speed, 'up': 0, 'points': np.round(path, 3).tolist()})
    for name, along, places, who in WALKS:
        for (aside, behind), model in zip(places, who, strict=True):
            out.append(dressed(model) | {'round': names.index(name), 'along': round(along * lengths[name] - behind, 2), 'aside': aside})

    def put(model, x, y, looks, up=0.0):
        out.append(dressed(model) | {'at': [round(float(x), 3), round(float(y), 3), up], 'looks': round(float(looks) % 360, 1)})
    put('well_still', *WELL, WELL_LOOKS)
    for way, model in AT_WELL:
        at = around(WELL, way, AT_WELL_M)
        put(model, *at, crowd.bearing(*at, WELL))
    for way, far in WELL_JARS:
        put('jar_still', *around(WELL, way, far), rng.uniform(0, 360))
    for x, y, reach, who in CIRCLES:
        start = rng.uniform(0, 360)
        for k, one in enumerate(who):
            at = around((x, y), start + 360 * k / len(who), reach)
            put(f'{one}_{"listen" if k else "talk"}', *at, crowd.bearing(*at, (x, y)))
    for x, y, looks in DONKEYS:
        put('donkey_stand', x, y, looks)
    for x, y, model in SHEPHERDS:
        put(model, x, y, crowd.bearing(x, y, FLOCK))
    for x, y, looks in flock(village, rng, [(x, y) for x, y, _ in SHEPHERDS] + [d[:2] for d in DONKEYS]):
        put(f'sheep_{rng.choice(["graze", "stand", "lie"], p=[0.6, 0.2, 0.2])}', x, y, looks, -0.02)
    doors(village, rng, rounds, out, put)
    return rounds, out


def doors(village, rng, rounds, out, put):
    """Somebody sits beside the doors that a lane passes, and jars stand at others."""
    lines = np.concatenate([way['points'] for way in rounds])
    taken = [p['at'][:2] for p in out if 'at' in p]
    places = [(np.linalg.norm(lines - (x, y), axis=1).min(), x, y, looks) for x, y, looks in at_doors(village)]
    places = sorted(p for p in places if p[0] > 1.6 and all(math.dist(p[1:3], other) > 1.0 for other in taken))
    sat, jars = [], 0
    for far, x, y, looks in places:
        if far < 16 and abs((looks - SUN_DEG + 180) % 360 - 180) < IN_SUN_DEG and all(math.dist((x, y), other) > SITTERS_APART_M for other in sat):
            put(SITTERS[len(sat) % len(SITTERS)], x, y, looks)
            sat.append((x, y))
        elif jars < DOOR_JARS:
            put('jar_still', x, y, rng.uniform(0, 360))
            jars += 1


def load():
    country = Country(journey.DATA)
    stop = next(s for s in country.info['stops'] if s['place'] == 'place.bethlehem-judah')
    patch = Patch(country, stop, [TRACK])
    with open(os.path.join(journey.DATA, 'layout.json')) as f:
        items = json.load(f)['items']
    west, south, east, north = AREA
    here = {name: [row for row in rows if west - 9 < row[0] < east + 9 and south - 9 < row[1] < north + 9] for name, rows in items.items()}
    return Village(lambda x, y: patch.ground(x, y)[0], here)


def main():
    rounds, everybody = people(load())
    crowd.save('bethlehem', [0.0, 0.0, 0.0], True, rounds, everybody)


if __name__ == '__main__':
    main()
