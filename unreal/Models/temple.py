"""Builds Herod's temple in Jerusalem: the platform, its porticoes, the courts and the house.

    <Blender's own python3> unreal/Models/temple.py

Needs numpy only, and the land of the journey (journey.py reads the same data). Writes models/temple_*.glb and temple.json to
build/unreal/journey, and temple.floor and temple.json for the app to unreal/Content/Explore.

The sizes come from the claims of place.jerusalem-temple. The comments name the source of each: J is Josephus (W for the War
5.5, A for the Antiquities 15.11), M is the Mishnah, tractate Middot, and T is the Tyndale Open Bible Dictionary. What has no
source here is ours: the thickness of walls, the shape of capitals and cornices, and where the courts stand on the platform.

Metres from the middle of the platform, x east, y north, and up from its pavement.
"""
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import moments  # noqa: E402
from shapes import box, merge, normals, tube, write_glb  # noqa: E402

C = 0.4445  # a cubit of 17.5 inches (T, "Weights and Measures")
HALF = (148.5, 228.6)  # about 325 by 500 yards (T)
DEEP_M = 75.0  # how far the platform goes down into the hill
AXIS = 40.0  # the courts look east along this line. Ours, but the widest open space is in the south and the least in the west (M 2.1)

STEP = C / 2  # of every flight of steps, high (M 2.3)
CHEL = 12 * STEP  # twelve steps up to the terrace around the courts (M 2.3; J W 5.5.2 counts fourteen)
ISRAEL = CHEL + 15 * STEP  # fifteen steps up from the Court of the Women (J W 5.5.3, M 2.5)
PRIESTS = ISRAEL + 2.5 * C  # M 2.6
FLOOR = PRIESTS + 12 * STEP  # twelve steps up to the house (J W 5.5.4, M 3.6)

# The courts from west to east (M 5.1, 2.5): 11 cubits behind the house, the house 100, 22 to the altar, the altar 32, the
# priests 11, Israel 11, a wall, and the Court of the Women 135.
WEST = -96.0
HOUSE_BACK = WEST + 11 * C
HOUSE_FRONT = HOUSE_BACK + 100 * C
ALTAR = HOUSE_FRONT + 22 * C
ISRAEL_X = ALTAR + (32 + 11) * C
NICANOR = ISRAEL_X + 11 * C
WALL = 5 * C
WOMEN = NICANOR + WALL
EAST = WOMEN + 135 * C
SIDE = 135 * C / 2  # half as wide as the courts (M 2.6)
TOP = 40 * C  # the walls of the courts, 40 cubits from outside and 25 from inside (J W 5.5.2)

PORTICO = 30 * C  # deep (J W 5.5.2)
COLUMN = 25 * C  # high (J W 5.5.2)
AISLES = (9.1, 13.7, 9.1)  # of the royal portico: 30, 45 and 30 feet (J A 15.11.5)
ROYAL_LOW, ROYAL_HIGH = 15.2, 30.5  # 50 feet, and double in the middle (J A 15.11.5)
ROYAL_COLUMN = 12.2  # almost 40 feet (T)
ROYAL_ROW = 40  # columns in each of the four rows, so 160. Josephus counts 162 (J A 15.11.5) and does not say where the other two stood
ROYAL_IN = -HALF[1] + sum(AISLES) + 5.1  # its open side

GATES_X = (-84.0, -55.0, -26.0)  # three on each side of the inner court (J A 15.11.5), and one for the women (J W 5.5.2)
WOMEN_X = (WOMEN + EAST) / 2
DOOR = (15 * C, 30 * C)  # wide and high (J W 5.5.3)
WEST_GATES = (-150.0, -60.0, 50.0, 185.0)  # four (J A 15.11.5, T). The last is open: the city is almost level with it
SOUTH_GATES = ((-50.0, 2), (25.0, 3))  # two, the Huldah gates (M 1.3)
NORTH_GATE = -60.0  # one (M 1.3)
FENCE = 3.0  # from the lowest step to the stone barrier. Ours
ARRIVE = (105.0, -95.0)  # where the app puts a visitor: in the outer court, with the front of the house in sight

FLOOR_HALF, FLOOR_GAP = 270.0, 0.25
FREE_M = 1.5  # free room is measured up to here
BODY_M = 0.45  # half as wide as a visitor: BodyM in HbwTraveller.cpp
DROP_M = 0.6  # from the side of an outer stair to the land, that nobody takes
SKIN = 0.06  # how far one surface lies before another. Nanite rounds to 1 cm, and in one plane the two would flicker
STAIR = (STEP, 0.32)  # the outer stairs: high and deep. Ours


class Build:
    """Collects what one model is made of, by surface, and what stands in the way of people."""

    def __init__(self):
        self.models, self.solids, self.rounds, self.items, self.boxes = {}, [], [], {}, []
        self.into = None

    def model(self, name):
        self.into = self.models.setdefault(name, {})

    def add(self, slot, verts, faces):
        self.into.setdefault(slot, []).append((verts, faces))

    def box(self, slot, x0, y0, z0, x1, y1, z1, solid=False):
        x0, x1, y0, y1 = min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1)
        self.add(slot, *box(x0, y0, z0, x1, y1, z1))
        self.boxes.append((slot, (x0, y0, z0), (x1, y1, z1)))
        if solid:
            self.solids.append((x0, y0, x1, y1))

    def wall(self, slot, area, z0, z1, gaps=()):
        """A wall along its longer side, with `gaps` (middle, width, top) to pass through."""
        x0, y0, x1, y1 = area
        along = x1 - x0 > y1 - y0
        a, end = (x0, x1) if along else (y0, y1)

        def piece(a, b, low, solid):
            part = (a, y0, b, y1) if along else (x0, a, x1, b)
            self.box(slot, *part[:2], low, *part[2:], z1, solid)
        for middle, width, top in sorted(gaps):
            piece(a, middle - width / 2, z0, True)
            if top < z1:
                piece(middle - width / 2, middle + width / 2, top, False)
            a = middle + width / 2
        piece(a, end, z0, True)

    def column(self, name, x, y, z, wide, solid=True):
        self.items.setdefault(name, []).append((x, y, z))
        if solid:
            self.rounds.append((x, y, wide / 2))

    def merlons(self, area, z, slot='Marble', gap=2.4, size=(1.1, 0.5, 3 * C)):
        """A battlement of three cubits (M 4.6) along the edge of a roof."""
        x0, y0, x1, y1 = area
        long, thick, high = size
        for a, b, fixed, flip in ((x0, x1, y0, 0), (x0, x1, y1 - thick, 0), (y0, y1, x0, 1), (y0, y1, x1 - thick, 1)):
            count = max(2, round((b - a) / gap))
            for at in np.linspace(a, b - long, count):
                part = (fixed, at, fixed + thick, at + long) if flip else (at, fixed, at + long, fixed + thick)
                self.box(slot, *part[:2], z, *part[2:], z + high)

    def cone(self, slot, x, y, z, radius, high, sides=6, tip=0.0):
        self.add(slot, *tube([(x, y, z), (x, y, z + high)], [radius, tip], sides))


def column_shape(high, thick, slot='Marble'):
    """A smooth shaft on a round base, with a capital of leaves after the Corinthian order (J A 15.11.5)."""
    r = thick / 2
    profile = [(0.0, 1.42), (0.18, 1.42), (0.22, 1.28), (0.34, 1.28), (0.42, 1.04), (0.6, 1.0)]
    shaft = high - 0.6 - 2.3 * r
    profile += [(0.6 + shaft * t, 1.0 - 0.16 * t ** 1.6) for t in np.linspace(0.1, 1, 8)]
    neck = high - 2.3 * r
    profile += [(neck + 0.02, 0.98), (neck + 0.12 * r, 0.98), (neck + 0.14 * r, 0.86)]
    leaves = [(0.20, 0.90), (0.65, 1.02), (0.85, 1.22), (0.90, 0.98), (1.35, 1.10), (1.60, 1.38), (1.66, 1.10), (1.95, 1.28)]
    profile += [(neck + a * r, b) for a, b in leaves]
    around, rings = 32, []
    turn = np.linspace(0, 2 * math.pi, around, endpoint=False)
    for z, wide in profile:
        bump = 1 + (0.09 * np.abs(np.sin(turn * 4)) - 0.03 if z > neck + 0.15 * r else 0.0)
        rings.append(np.stack([np.cos(turn) * wide * r * bump, np.sin(turn) * wide * r * bump, np.full(around, z)], -1))
    verts, faces = np.concatenate(rings), []
    for k in range(len(rings) - 1):
        for s in range(around):
            a, b = k * around + s, k * around + (s + 1) % around
            faces += [(a, b, a + around), (b, b + around, a + around)]
    top = box(-1.42 * r, -1.42 * r, high - 0.3 * r, 1.42 * r, 1.42 * r, high)
    base = box(-1.5 * r, -1.5 * r, 0, 1.5 * r, 1.5 * r, 0.12)
    return [(slot, verts, np.array(faces)), (slot, *merge([top, base]))]


def rows(a, b, gap):
    return np.linspace(a, b, max(2, round(abs(b - a) / gap) + 1))


def porticoes(b):
    """Double porticoes on three sides, and the royal portico on the south side."""
    w, l = HALF
    b.model('temple_porticoes')
    thick = 1.5
    high = COLUMN + 1.6
    roof = high + SKIN  # it ends inside the walls, and not in one plane with their tops
    # The wall behind them, on the rim of the platform.
    b.wall('Ashlar', (-w, -l, -w + thick, l), 0, high, [(y, 7.0, 9.0) for y in WEST_GATES])
    b.wall('Ashlar', (w - thick, -l, w, l), 0, high, [(AXIS, 7.0, 9.0)])
    b.wall('Ashlar', (-w + thick, l - thick, w - thick, l), 0, high, [(NORTH_GATE, 5.0, 7.0)])
    b.wall('Ashlar', (-w + thick, -l, w - thick, -l + thick), 0, ROYAL_LOW + 1.2)
    for y in WEST_GATES[:-1]:
        door(b, (-w + 0.4, y - 3.5, -w + 0.8, y + 3.5), 9.0)
    door(b, (NORTH_GATE - 2.5, l - 0.8, NORTH_GATE + 2.5, l - 0.4), 7.0)
    for side in (-1, 1):  # two stones that lean on each other, over the north gate only (M 2.3)
        b.add('Marble', *leaning(NORTH_GATE, l + 0.02, 7.0, side))
    for x, faces in ((-w, 1), (w, -1)):
        inner = x + faces * PORTICO
        within = sorted((x + faces * (thick - 0.2), inner))
        b.box('Wood', within[0], ROYAL_IN, COLUMN + 0.55, within[1], l - thick + 0.2, COLUMN + 0.75)
        within = sorted((x + faces * (thick - 0.2), inner + faces * 0.25))
        b.box('Marble', within[0], ROYAL_IN, COLUMN + 0.75, within[1], l - thick + 0.2, roof)
        for at in (inner - faces * 0.7, x + faces * (PORTICO / 2 + 0.5)):
            b.box('Marble', at - 0.55, ROYAL_IN, COLUMN, at + 0.55, l - thick, COLUMN + 0.55)
            for y in rows(ROYAL_IN + 2.5, l - PORTICO + 0.7, 5.4):
                b.column('temple_column', at, y, 0, 1.3)
    for at in (l - PORTICO + 0.7, l - PORTICO / 2 - 0.5):
        b.box('Marble', -w + thick, at - 0.55, COLUMN, w - thick, at + 0.55, COLUMN + 0.55)
        for x in rows(-w + PORTICO - 0.7, w - PORTICO + 0.7, 5.4)[1:-1]:
            b.column('temple_column', x, at, 0, 1.3)
    b.box('Wood', -w + PORTICO, l - PORTICO + 0.05, COLUMN + 0.55, w - PORTICO, l - thick + 0.2, COLUMN + 0.75)
    b.box('Marble', -w + PORTICO, l - PORTICO - 0.25, COLUMN + 0.75, w - PORTICO, l - thick + 0.2, roof)
    b.merlons((-w, -l, w, l), high, 'Ashlar', 3.2, (1.5, 0.6, 1.2))
    for x in rows(-w + 4, w - 4, 6.1):  # flat pillars on the outside of the rim, to break up the long wall. Ours
        for y in (-l - 0.35, l):
            if y == l and abs(x - NORTH_GATE) < 5:
                continue
            b.box('Ashlar', x - 0.75, y, -3.0, x + 0.75, y + 0.35, high)
    for y in rows(-l + 4, l - 4, 6.1):
        if min(abs(y - g) for g in (*WEST_GATES, AXIS)) < 5:
            continue
        for x in (-w - 0.35, w):
            b.box('Ashlar', x, y - 0.75, -3.0, x + 0.35, y + 0.75, high)
    royal(b, w, l, thick)


def royal(b, w, l, thick):
    """Three walks between four rows of columns; the fourth row stands in the outer wall."""
    lines = [-l + thick + 0.3]
    for wide in AISLES:
        lines.append(lines[-1] + wide + 0.8)
    ends = (-w + thick, w - thick)
    for k, y in enumerate(lines):
        for x in rows(ends[0] + 2.2, ends[1] - 2.2, (ends[1] - ends[0] - 4.4) / (ROYAL_ROW - 1)):
            b.column('temple_column_royal', x, y, 0, 1.6, solid=k > 0)
        b.box('Marble', ends[0], y - 0.75, ROYAL_COLUMN, ends[1], y + 0.75, ROYAL_LOW)
    for a, c in ((lines[0], lines[1]), (lines[2], lines[3])):
        b.box('Wood', ends[0], a, ROYAL_LOW, ends[1], c - 0.2, ROYAL_LOW + 0.25)
        b.box('Marble', ends[0], a - 0.9, ROYAL_LOW + 0.25, ends[1], c + 0.9, ROYAL_LOW + 1.2 + SKIN)
    for y in lines[1:3]:  # the wall over the middle walk, with a window between each two half columns
        x = rows(ends[0] + 2.2, ends[1] - 2.2, (ends[1] - ends[0] - 4.4) / (ROYAL_ROW - 1))
        b.box('Marble', ends[0], y - 0.6, ROYAL_LOW, ends[1], y + 0.6, 20.5)
        b.box('Marble', ends[0], y - 0.6, 26.5, ends[1], y + 0.6, ROYAL_HIGH - 0.6)
        for at in x:
            b.box('Marble', at - 1.9, y - 0.6, 20.5, at + 1.9, y + 0.6, 26.5)
            b.box('Marble', at - 0.6, y - 0.85, ROYAL_LOW + 0.3, at + 0.6, y + 0.85, ROYAL_HIGH - 0.6)
    b.box('Wood', ends[0], lines[1] - 0.5, ROYAL_HIGH - 0.6, ends[1], lines[2] + 0.5, ROYAL_HIGH - 0.3)
    b.box('Marble', ends[0], lines[1] - 1.3, ROYAL_HIGH - 0.3, ends[1], lines[2] + 1.3, ROYAL_HIGH + 0.5)
    ridge(b, 'Marble', ends[0], lines[1] - 1.3, ends[1], lines[2] + 1.3, ROYAL_HIGH + 0.5, 2.4)
    for x in ends:  # the two short ends are closed above the side walks
        b.box('Marble', x - 0.75, lines[1] - 0.6, ROYAL_LOW + 1.2, x + 0.75, lines[2] + 0.6, ROYAL_HIGH - 0.3)
        b.box('Ashlar', x - 0.75, -l, 0, x + 0.75, lines[3], ROYAL_LOW + 1.2, True)


def ridge(b, slot, x0, y0, x1, y1, z, high):
    """A low roof with its ridge from west to east."""
    m = (y0 + y1) / 2
    v = np.array([(x0, y0, z), (x1, y0, z), (x1, m, z + high), (x0, m, z + high), (x0, y1, z), (x1, y1, z)], float)
    f = np.array([(0, 1, 2), (0, 2, 3), (3, 2, 5), (3, 5, 4), (0, 3, 4), (1, 5, 2)])
    flat = v[f].reshape(-1, 3)
    b.add(slot, flat, np.arange(len(flat)).reshape(-1, 3))


def leaning(x, y, z, side):
    v = np.array([(x + side * a, y + d, z + c) for d in (0, 0.5) for a, c in ((3.0, 0), (0, 3.2), (0, 4.2), (4.0, 0))], float)
    f = np.array([(0, 1, 2), (0, 2, 3), (4, 6, 5), (4, 7, 6), (0, 4, 5), (0, 5, 1), (3, 2, 6), (3, 6, 7), (0, 3, 7), (0, 7, 4), (1, 5, 6), (1, 6, 2)])
    flat = v[f if side < 0 else f[:, ::-1]].reshape(-1, 3)
    return flat, np.arange(len(flat)).reshape(-1, 3)


def door(b, area, high, z=0.0, slot='Bronze', solid=True):
    """A shut door of two leaves with raised bands."""
    x0, y0, x1, y1 = area
    b.box(slot, x0, y0, z, x1, y1, z + high, solid)
    along = x1 - x0 > y1 - y0
    for t in np.linspace(0.08, 0.92, 5):
        h = z + high * t
        part = (x0, y0 - 0.06, x1, y1 + 0.06) if along else (x0 - 0.06, y0, x1 + 0.06, y1)
        b.box(slot, *part[:2], h - 0.12, *part[2:], h + 0.12)


def platform(b, ground):
    """The great platform. `ground(x, y)` is the land around it, as metres above the pavement."""
    w, l = HALF
    b.model('temple_platform')
    b.box('Ashlar', -w, -l, -DEEP_M, w, l, -0.05)
    b.box('Paving', -w + 0.05, -l + 0.05, -0.05, w - 0.05, l - 0.05, 0)
    for x, count in SOUTH_GATES:
        z = float(max(ground(x + d, -l - 3) for d in (-6, 0, 6)))
        for k in range(count):
            at = x + (k - (count - 1) / 2) * 5.0
            b.box('Marble', at - 2.4, -l - 0.5, z - 3, at + 2.4, -l, z + 7.2)
            door(b, (at - 1.8, -l - 0.7, at + 1.8, -l - 0.5), 6.4, z, solid=False)
    for x, y, way in ((-w, WEST_GATES[-1], -1), (w, AXIS, 1)):
        for k in range(stair_length(ground, x, y, way)):
            b.box('Marble', x + way * k * STAIR[1], y - 4.5, -DEEP_M / 2, x + way * (k + 1) * STAIR[1], y + 4.5, -(k + 1) * STAIR[0])
        stair_sides(b, ground, x, y, way)


def stair_sides(b, ground, x, y, way):
    """Nobody walks on or off an outer stair at its side, where the land lies more than DROP_M lower."""
    k = np.arange(stair_length(ground, x, y, way))
    for side in (y - 4.5, y + 4.5):
        beside = side + math.copysign(FLOOR_GAP, side - y)
        land = ground(x + way * (k + 0.5) * STAIR[1], np.full(len(k), beside))
        high = np.flatnonzero(-(k + 1) * STAIR[0] - land > DROP_M)
        for run in np.split(high, np.flatnonzero(np.diff(high) > 1) + 1):
            if len(run):
                ends = sorted((x + way * run[0] * STAIR[1], x + way * (run[-1] + 1) * STAIR[1]))
                b.solids.append((ends[0], side - 0.15, ends[1], side + 0.15))


def stair_length(ground, x, y, way):
    """How many steps an outer stair has before it meets the land."""
    for k in range(400):
        if ground(x + way * (k + 1) * STAIR[1], y) >= -(k + 1) * STAIR[0]:
            return k + 1
    raise RuntimeError(f'The stair at {x:.0f}, {y:.0f} never meets the land')


def terrace_area():
    return WEST - WALL - 10 * C, AXIS - SIDE - WALL - 10 * C, EAST + WALL + 10 * C, AXIS + SIDE + WALL + 10 * C


def grown(area, by):
    return area[0] - by, area[1] - by, area[2] + by, area[3] + by


def gatehouse(b, x, y, way, base, high, opening, wide=11.0, deep=(1.0, 6.5), slot='Gold'):
    """A gate built like a tower (J W 5.5.3). `way` points out of the court; `deep` is how far it stands out and in from (x, y)."""
    (dx, dy), (w, h) = way, opening

    def area(u0, v0, u1, v1):  # u along the wall, v outwards
        return x + dx * v0 + dy * u0, y + dy * v0 + dx * u0, x + dx * v1 + dy * u1, y + dy * v1 + dx * u1

    def put(slot, u0, v0, u1, v1, z0, z1, solid=False):
        a = area(u0, v0, u1, v1)
        b.box(slot, *a[:2], z0, *a[2:], z1, solid)
    out, back = deep
    for s in (-1, 1):
        put('Marble', s * w / 2, -back, s * wide / 2, out, 0, high, True)
        put(slot, s * w / 2, out, s * (w / 2 + 0.55), out + 0.12, base, base + h)
        put(slot, s * w / 2, -back - 0.12, s * (w / 2 + 0.55), -back, base, base + h)
        put(slot, s * (w / 2 - 0.22), out - 0.9 - w / 2, s * w / 2, out - 0.9, base, base + h - 0.3)  # a door leaf, folded back into the passage
        put('Marble', s * (wide / 2 - 0.9), out, s * wide / 2, out + 0.3, 0, high)
    put('Marble', -w / 2, -back, w / 2, out, base + h, high)
    for v in (out, -back - 0.12):
        put(slot, -w / 2 - 0.55, v, w / 2 + 0.55, v + 0.12, base + h, base + h + 0.7)
    put('Marble', -wide / 2 - 0.4, -back - 0.4, wide / 2 + 0.4, out + 0.4, high, high + 0.7)
    put('Gold', -wide / 2 - 0.45, -back - 0.45, wide / 2 + 0.45, out + 0.45, high + 0.25, high + 0.42)
    a = area(-wide / 2 - 0.4, -back - 0.4, wide / 2 + 0.4, out + 0.4)
    b.merlons((min(a[0], a[2]), min(a[1], a[3]), max(a[0], a[2]), max(a[1], a[3])), high + 0.7)


def courts(b):
    b.model('temple_courts')
    area = terrace_area()
    for k in range(12):
        b.box('Marble', *grown(area, (11 - k) * STEP)[:2], 0, *grown(area, (11 - k) * STEP)[2:], (k + 1) * STEP)
    barrier(b, grown(area, 12 * STEP + FENCE))

    # The walls, with towers over the gates.
    s, n = AXIS - SIDE, AXIS + SIDE
    gaps = [(x, DOOR[0], 99.0) for x in (*GATES_X, WOMEN_X)]
    b.wall('Marble', (WEST - WALL, s - WALL, EAST + WALL, s), 0, TOP, gaps)
    b.wall('Marble', (WEST - WALL, n, EAST + WALL, n + WALL), 0, TOP, gaps)
    b.wall('Marble', (WEST - WALL, s, WEST, n), 0, TOP)
    b.wall('Marble', (EAST, s, EAST + WALL, n), 0, 12.0, [(AXIS, DOOR[0], 99.0)])  # the eastern wall is the lowest (M 2.4)
    b.wall('Marble', (NICANOR, s, WOMEN, n), 0, TOP, [(AXIS, 20 * C, 99.0)])
    for y, way in ((s - WALL, (0, -1)), (n + WALL, (0, 1))):
        for x in GATES_X:
            gatehouse(b, x, y, way, PRIESTS, PRIESTS + 40 * C, DOOR)
            for k in range(10):  # ten steps outside (J W 5.5.3), and as many in the passage
                b.box('Marble', x - 4.4, y + way[1] * 1.0, CHEL, x + 4.4, y + way[1] * (1.0 + (10 - k) * STEP), CHEL + (k + 1) * STEP)
                b.box('Marble', x - DOOR[0] / 2, y + way[1] * (1.0 - k * STEP), CHEL, x + DOOR[0] / 2, y - way[1] * WALL, CHEL + (11 + k) * STEP)
        gatehouse(b, WOMEN_X, y, way, CHEL, CHEL + 40 * C, DOOR)
    gatehouse(b, EAST + WALL, AXIS, (1, 0), CHEL, CHEL + 40 * C, DOOR)
    gatehouse(b, WOMEN, AXIS, (1, 0), ISRAEL, ISRAEL + 50 * C, (20 * C, 40 * C), 15.0, (1.4, WALL + 0.6), 'Bronze')  # 50 cubits high, its doors 40 (J W 5.5.3)
    edge(b, (WEST - WALL, s - WALL, EAST + WALL, n + WALL))

    # The floors: the Court of Israel, and the Court of the Priests two and a half cubits higher.
    b.box('Paving', WEST, s, CHEL - 0.5, NICANOR + 0.2, n, ISRAEL)
    b.box('Paving', NICANOR + 0.2, AXIS - 10 * C, CHEL - 0.5, WOMEN + 1.4, AXIS + 10 * C, ISRAEL)  # through the gate
    b.box('Paving', WEST, s, ISRAEL, ISRAEL_X, n, PRIESTS)
    for k in range(4):  # one step of a cubit and three of half a cubit (M 2.6)
        b.box('Marble', ISRAEL_X, s, ISRAEL, ISRAEL_X + (4 - k) * STEP * 1.2, n, ISRAEL + C + (k - 1) * STEP if k else ISRAEL + STEP)
    b.box('Paving', WOMEN - 0.2, s, CHEL - 0.5, EAST, n, CHEL + SKIN)
    for side in (-1, 1):  # rails between Israel and the priests (M 2.6), open in the middle
        for y in np.arange(5.0, SIDE - 6, 0.45):
            b.box('Wood', ISRAEL_X - 0.1, AXIS + side * y, PRIESTS, ISRAEL_X, AXIS + side * y + 0.1, PRIESTS + 0.95)
        b.box('Wood', ISRAEL_X - 0.14, AXIS + side * 5.0, PRIESTS + 0.7, ISRAEL_X + 0.04, AXIS + side * (SIDE - 6), PRIESTS + 0.8)
        low, high = sorted((AXIS + side * 5.0, AXIS + side * (SIDE - 6)))
        b.solids.append((ISRAEL_X - 0.15, low, ISRAEL_X + 0.05, high))
    round_steps(b)
    chambers(b, s, n)
    altar(b)


def barrier(b, area):
    """The stone barrier that no foreigner might pass, three cubits high (J W 5.5.2), with a gap before every gate and its warning stones."""
    x0, y0, x1, y1 = area
    high, thick = 3 * C, 0.3
    ends = [x - 3 for x in (*GATES_X, WOMEN_X)] + [x + 3 for x in (*GATES_X, WOMEN_X)]
    for y in (y0, y1):
        b.wall('Marble', (x0, y - thick / 2, x1, y + thick / 2), 0, high, [(x, 6.0, 99.0) for x in (*GATES_X, WOMEN_X)])
        posts = [(x, y) for x in rows(x0, x1, 3.0) if min(abs(x - g) for g in (*GATES_X, WOMEN_X)) > 3.3] + [(x, y) for x in ends]
        for x, at in posts:
            b.box('Marble', x - 0.25, at - 0.25, 0, x + 0.25, at + 0.25, high + 0.25)
        for x in ends:
            out = math.copysign(1, y - AXIS)
            at = x + (0.85 if x in ends[4:] else -0.85)
            b.box('Paving', at - 0.6, y + out * thick / 2, 0.55, at + 0.6, y + out * (thick / 2 + 0.05), 1.15)
    b.wall('Marble', (x0 - thick / 2, y0, x0 + thick / 2, y1), 0, high)
    b.wall('Marble', (x1 - thick / 2, y0, x1 + thick / 2, y1), 0, high, [(AXIS, 6.0, 99.0)])
    for y in rows(y0, y1, 3.0):
        b.box('Marble', x0 - 0.25, y - 0.25, 0, x0 + 0.25, y + 0.25, high + 0.25)
        if abs(y - AXIS) > 3.3:
            b.box('Marble', x1 - 0.25, y - 0.25, 0, x1 + 0.25, y + 0.25, high + 0.25)
    for side in (-1, 1):
        b.box('Marble', x1 - 0.25, AXIS + side * 3 - 0.25, 0, x1 + 0.25, AXIS + side * 3 + 0.25, high + 0.25)
        b.box('Paving', x1 + thick / 2, AXIS + side * 3.9 - 0.6, 0.55, x1 + thick / 2 + 0.05, AXIS + side * 3.9 + 0.6, 1.15)


def edge(b, area):
    """A gold line and a battlement on the walls of the courts, except on the low one in the east."""
    x0, y0, x1, y1 = area
    gates = (*GATES_X, WOMEN_X)  # their towers are as wide as 11 m, and higher than the wall
    for y in (y0, y1 - WALL):
        for low, high in zip((x0, *(x + 5.4 for x in gates)), (*(x - 5.4 for x in gates), x1)):
            b.box('Marble', low - 0.3 * (low == x0), y - 0.3, TOP, high + 0.3 * (high == x1), y + WALL + 0.3, TOP + 0.6)
            b.merlons((low, y, high, y + WALL), TOP + 0.6)
    b.box('Marble', x0 - 0.3, y0, TOP, x0 + WALL + 0.3, y1, TOP + 0.6)
    b.merlons((x0, y0, x0 + WALL, y1), TOP + 0.6)
    for low, high in ((y0 + WALL, AXIS - 5.6), (AXIS + 5.6, y1 - WALL)):
        b.box('Marble', x1 - WALL - 0.3, low, 12.0, x1 + 0.3, high, 12.5)
        b.merlons((x1 - WALL, low, x1, high), 12.5)


def round_steps(b):
    """Fifteen steps like half of a round threshing floor (M 2.5)."""
    x = WOMEN + 1.4
    for k in range(15):
        radius = round_top() + (14 - k) * STEP * 1.3
        turn = np.linspace(-math.pi / 2, math.pi / 2, 33)
        rim = np.stack([x + radius * np.cos(turn), AXIS + radius * np.sin(turn)], -1)
        low, top = CHEL, CHEL + (k + 1) * STEP
        fan = np.array([(x, AXIS, top), *((*p, top) for p in rim)], float)
        b.add('Marble', fan, np.array([(0, i, i + 1) for i in range(1, 33)]))
        side = np.array([(*p, z) for p in rim for z in (low, top)], float)
        b.add('Marble', side, np.array([f for i in range(0, 64, 2) for f in ((i, i + 2, i + 1), (i + 1, i + 2, i + 3))]))


def round_top():
    return 10 * C + 0.8


def chambers(b, s, n):
    """Four open chambers of forty cubits in the corners of the Court of the Women (M 2.5), and covered walks before the walls (J W 5.5.2)."""
    size, thick, high = 40 * C, 0.9, CHEL + 5.5
    for x0, inward in ((WOMEN, 1), (EAST - size, -1)):
        for y0, up in ((s, 1), (n - size, -1)):
            x1, y1 = x0 + size, y0 + size
            face = y1 - thick if up > 0 else y0
            middle = (x0 + x1) / 2
            b.wall('Marble', (x0, face, x1, face + thick), CHEL, high, [(middle, 2.4, CHEL + 4.2)])
            side = x1 - thick if inward > 0 else x0
            b.wall('Marble', (side, y0, side + thick, y1), CHEL, high)
            for a in ((x0, face, x1, face + thick), (side, y0, side + thick, y1)):
                b.box('Marble', *grown(a, 0.2)[:2], high, *grown(a, 0.2)[2:], high + 0.4)
    for side in (-1, 1):  # before the inner court's walls, between the gates
        wall = AXIS + side * SIDE
        spans = [(WEST, GATES_X[0] - 5.5), (GATES_X[0] + 5.5, GATES_X[1] - 5.5), (GATES_X[1] + 5.5, GATES_X[2] - 5.5), (GATES_X[2] + 5.5, ISRAEL_X - 0.5)]
        for x0, x1 in spans:
            b.box('Marble', x0, wall, PRIESTS, x1, wall - side * 3.2, PRIESTS + 6.6, True)
            for x in rows(x0 + 1.6, x1 - 1.6, 4.2)[: -1 if x1 - x0 > 8 else None]:
                low, face = sorted((wall - side * 3.2, wall - side * 3.3))
                door(b, (x + 0.5, low, x + 1.9, face), 2.9, PRIESTS, 'Wood', False)
            for x in rows(x0 + 0.8, x1 - 0.8, 4.2):
                b.column('temple_column_court', x, wall - side * 6.0, PRIESTS, 0.75)
            b.box('Wood', x0, wall - side * 3.2, PRIESTS + 5.9, x1, wall - side * 6.4, PRIESTS + 6.1)
            b.box('Marble', x0 - 0.1, wall, PRIESTS + 6.1, x1 + 0.1, wall - side * 6.7, PRIESTS + 6.9)
            b.box('Marble', x0, wall - side * 5.6, PRIESTS + 5.5, x1, wall - side * 6.4, PRIESTS + 5.9)
    # Chests for gifts in the Court of the Women, each with a trumpet for the coins (T speaks of the chests).
    for k in range(13):
        x, y = WOMEN + size + 1.5 + k * (EAST - WOMEN - 2 * size - 3) / 12, n - 8.8 + 1.5
        if abs(x - WOMEN_X) < 4.5:
            y = n - 10.5
        b.box('Wood', x - 0.3, y - 0.3, CHEL, x + 0.3, y + 0.3, CHEL + 0.8)
        b.cone('Bronze', x, y, CHEL + 0.8, 0.07, 0.6, 12, 0.24)


def altar(b):
    """32 cubits square and 10 high, with four horns, a red line and a ramp in the south (M 3.1-3.3)."""
    m = ALTAR + 16 * C
    for half, low, high in ((16, 0, 1), (15, 1, 6), (14, 6, 9)):
        b.box('Marble', m - half * C, AXIS - half * C, PRIESTS + low * C, m + half * C, AXIS + half * C, PRIESTS + high * C, low == 0)
    b.box('Veil', m - 15 * C - SKIN, AXIS - 15 * C - SKIN, PRIESTS + 4.9 * C, m + 15 * C + SKIN, AXIS + 15 * C + SKIN, PRIESTS + 5.1 * C)
    for a in (-13.5, 13.5):
        for d in (-13.5, 13.5):
            b.box('Marble', m + (a - 0.5) * C, AXIS + (d - 0.5) * C, PRIESTS + 9 * C, m + (a + 0.5) * C, AXIS + (d + 0.5) * C, PRIESTS + 10 * C)
    for k in range(7):
        b.add('Wood', *tube([(m - 2.6, AXIS - 2.1 + k * 0.7, PRIESTS + 9 * C + 0.25), (m + 2.6, AXIS - 2.0 + k * 0.7, PRIESTS + 9 * C + 0.3)], [0.22, 0.2], 8))
    y1, y0 = AXIS - 14 * C, AXIS - (16 + 32) * C
    x0, x1, z = m - 8 * C, m + 8 * C, PRIESTS
    v = np.array([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z), (x0, y1, z + 9 * C), (x1, y1, z + 9 * C)], float)
    f = np.array([(0, 1, 5), (0, 5, 4), (0, 4, 3), (1, 2, 5)])
    flat = v[f].reshape(-1, 3)
    b.add('Marble', flat, np.arange(len(flat)).reshape(-1, 3))
    b.solids.append((x0, y0, x1, y1))
    # North of it, eight low pillars with a cedar beam and marble tables (M 3.5); between the house and the altar, to the south, the laver (M 3.6).
    for x in rows(m - 6, m + 6, 4.0):
        for y in (AXIS + 17.0, AXIS + 20.5):
            b.box('Marble', x - 0.35, y - 0.35, PRIESTS, x + 0.35, y + 0.35, PRIESTS + 2.2, True)
            b.box('Wood', x - 0.4, y - 0.4, PRIESTS + 2.2, x + 0.4, y + 0.4, PRIESTS + 2.6)
        b.box('Marble', x - 0.8, AXIS + 18.4, PRIESTS + 0.8, x + 0.8, AXIS + 19.2, PRIESTS + 0.95)
        b.box('Marble', x - 0.5, AXIS + 18.6, PRIESTS, x + 0.5, AXIS + 19.0, PRIESTS + 0.8, True)
    for y in (AXIS + 17.0, AXIS + 20.5):
        b.box('Wood', m - 6.6, y - 0.2, PRIESTS + 2.6, m + 6.6, y + 0.2, PRIESTS + 2.95)
    x, y = HOUSE_FRONT + 7.6, AXIS - 10.5
    b.add('Bronze', *tube([(x, y, PRIESTS + h) for h in (0, 0.15, 0.3, 1.2, 1.5, 1.9, 2.15, 2.15, 1.7)], [1.0, 1.0, 0.45, 0.4, 0.7, 1.35, 1.5, 1.38, 0.9], 32))
    b.rounds.append((x, y, 1.2))


def house(b):
    """The house itself: 100 cubits long, high and wide in front, and narrower behind (J W 5.5.4, M 4.6-4.7)."""
    b.model('temple_house')
    roof = PRIESTS + 100 * C
    wide, body, core = 50 * C, 30 * C, 17 * C  # half the front; half with the side rooms (J W 5.5.4: 40 narrower); half above them. The last is ours
    low = PRIESTS + 60 * C  # the side rooms (J W 5.5.5)
    x0, x1 = HOUSE_BACK, HOUSE_FRONT
    porch = x1 - 16 * C  # its wall 5 and its room 11 deep (M 4.7)
    a = AXIS
    b.box('Marble', x0, a - body - 0.4, PRIESTS, porch, a + body + 0.4, FLOOR, True)
    b.box('Marble', porch, a - wide - 0.4, PRIESTS, x1, a + wide + 0.4, FLOOR)
    for k in range(12):
        b.box('Marble', x1, a - 15.0, PRIESTS, x1 + (12 - k) * C, a + 15.0, PRIESTS + (k + 1) * STEP)
    # The lower part with three rows of side rooms, and the higher middle.
    b.box('Marble', x0, a - body, FLOOR, porch, a + body, low)
    b.box('Marble', x0 + 3.0, a - core, low, porch, a + core, roof)
    relief(b, (x0, a - body, porch, a + body), FLOOR, low, 5.4)
    relief(b, (x0 + 3.0, a - core, porch, a + core), low + 0.9, roof, 5.4)
    for side in (-1, 1):  # small windows for the side rooms. Ours
        for level in range(3):
            for x in rows(x0 + 2.7, porch - 2.7, 5.4):
                z = FLOOR + 5 + level * 6.4
                b.box('Wood', x - 0.35, a + side * (body - 0.05), z, x + 0.35, a + side * (body + 0.1), z + 1.3)
    # The porch: a gate without doors, 25 cubits wide and 70 high (J W 5.5.4), and all of its front in plates of gold.
    door_w, door_top = 25 * C, FLOOR + 70 * C
    front = x1 - 5 * C
    b.wall('Marble', (front, a - wide, x1, a + wide), FLOOR, roof, [(a, door_w, door_top)])
    b.box('Marble', porch, a - wide, FLOOR, front, a - 25 * C, roof, True)
    b.box('Marble', porch, a + 25 * C, FLOOR, front, a + wide, roof, True)
    b.box('Marble', porch, a - 25 * C, roof - 2.0, front, a + 25 * C, roof)
    b.box('Wood', porch, a - 25 * C, roof - 2.3, front, a + 25 * C, roof - 2.0)
    facade(b, x1, a, wide, door_w / 2, door_top, roof)
    b.box('Gold', porch, a - 25 * C, FLOOR, porch + 0.25, a + 25 * C, roof - 2.3, True)
    b.box('Paving', porch, a - 25 * C, FLOOR - 0.2, x1 - 0.1, a + 25 * C, FLOOR + SKIN)
    veil(b, porch + 0.25, a)
    vine(b, porch + 0.5, a)
    # The roof, with a battlement and golden spikes against the birds (J W 5.5.6, M 4.6).
    for area, z in (((porch, a - wide, x1, a + wide), roof), ((x0 + 3.0, a - core, porch - 0.8, a + core), roof), ((x0, a - body, porch - 0.8, a + body), low)):  # short of the porch, or they stick out into it
        b.box('Marble', *grown(area, 0.7)[:2], z, *grown(area, 0.7)[2:], z + 0.9)
        b.box('Gold', *grown(area, 0.78)[:2], z + 0.3, *grown(area, 0.78)[2:], z + 0.6)
        b.merlons(grown(area, 0.6), z + 0.9)
        x_0, y_0, x_1, y_1 = grown(area, 0.35)
        for y in (y_0, y_1):
            for x in rows(x_0, x_1, 1.2):
                b.cone('Gold', x, y, z + 0.9 + 3 * C, 0.07, C * 1.6)
        for x in (x_0, x_1):
            for y in rows(y_0, y_1, 1.2):
                b.cone('Gold', x, y, z + 0.9 + 3 * C, 0.07, C * 1.6)


def relief(b, area, z0, z1, gap):
    """Flat pillars along the long sides and the back, so that a tall wall is not a blank. Ours."""
    x0, y0, x1, y1 = area
    for x in rows(x0 + 0.6, x1 - 0.6, gap):
        for y0_, y1_ in ((y0 - 0.3, y0), (y1, y1 + 0.3)):
            b.box('Marble', x - 0.6, y0_, z0, x + 0.6, y1_, z1)
    for y in rows(y0 + 0.6, y1 - 0.6, gap):
        b.box('Marble', x0 - 0.3, y - 0.6, z0, x0, y + 0.6, z1)


def facade(b, x, a, wide, half, door_top, roof):
    for side in (-1, 1):
        b.box('Gold', x, a + side * (half + 0.9), FLOOR + 1.4, x + 0.12, a + side * (wide - 0.6), roof - 3.2)
        for y in (half + 0.95, wide - 1.9):  # two flat pillars on each side of the gate. Ours, after the four on coins of the Bar Kokhba revolt
            y0, y1 = sorted((a + side * y, a + side * (y + 1.9)))
            b.box('Marble', x, y0, FLOOR, x + 0.6, y1, roof - 4.2)
            b.box('Marble', x, y0 - 0.25, FLOOR, x + 0.85, y1 + 0.25, FLOOR + 1.6)
            for k, more in enumerate((0.15, 0.35, 0.6)):
                b.box('Gold', x, y0 - more, roof - 4.2 + k * 0.6, x + 0.6 + more, y1 + more, roof - 3.6 + k * 0.6)
        b.box('Gold', x, a + side * half, FLOOR, x + 0.4, a + side * (half + 0.9), door_top)  # the frame of the gate
    b.box('Gold', x, a - half - 0.9, door_top + 9 * C, x + 0.12, a + half + 0.9, roof - 3.2)
    for k in range(5):  # five beams over the gate, each a cubit longer on both sides, with a row of stones between (M 3.7)
        reach, z = half + (k + 1) * C, door_top + 2 * k * C
        b.box('Wood', x - 0.5, a - reach, z - SKIN, x + 0.45, a + reach, z + C)
        if k < 4:
            b.box('Marble', x - 0.5, a - reach, z + C, x + 0.3, a + reach, z + 2 * C)
    b.box('Marble', x, a - wide, roof - 2.4, x + 0.9, a + wide, roof - 0.9)
    b.box('Gold', x, a - wide - 0.02, roof - 0.9, x + 1.1, a + wide + 0.02, roof - 0.45)


def veil(b, x, a):
    """The curtain before the golden doors, 55 cubits high and 16 wide (J W 5.5.4)."""
    half, high = 8 * C, 55 * C
    y = np.linspace(-half, half, 161)
    fold = 0.33 + 0.16 * np.sin(y * 4.8) + 0.03 * np.sin(y * 9.6 + 1)  # broad folds: finer ones shimmer from the outer court
    verts = np.array([(x + f, a + v, z) for z in (FLOOR + 0.05, FLOOR + high) for v, f in zip(y, fold)], float)
    n = len(y)
    b.add('Veil', verts, np.array([t for i in range(n - 1) for t in ((i, i + 1, i + n), (i + 1, i + n + 1, i + n))]))
    for s in (-1, 1):
        b.box('Gold', x, a + s * half, FLOOR, x + 0.6, a + s * (half + 0.9), FLOOR + high + 0.9)
    b.box('Gold', x, a - half - 0.9, FLOOR + high, x + 0.7, a + half + 0.9, FLOOR + high + 0.9)
    b.solids.append((x - 0.2, a - 25 * C, x + 0.7, a + 25 * C))


def vine(b, x, a):
    """The golden vine over the inner gate (J W 5.5.4, M 3.8): two stems that climb the frame and meet above it, with grapes as tall as a man."""
    rng = np.random.default_rng(12)
    half, top = 8 * C + 1.7, FLOOR + 55 * C + 2.6
    for s in (-1, 1):
        t = np.linspace(0, 1, 60)
        rise = np.minimum(t / 0.62, 1)
        over = np.maximum((t - 0.62) / 0.38, 0)
        y = a + s * (half * (1 - over) + 0.35 * np.sin(t * 40) * (1 - over * 0.5))
        z = FLOOR + (top - FLOOR) * rise + 1.6 * np.sin(over * math.pi) + 0.3 * np.cos(t * 33) * over
        b.add('Gold', *tube(np.stack([np.full(60, x + 0.35), y, z], -1), 0.24 - 0.12 * t, 10, 0.4, 0.1, 3))
        for k in range(8, 60, 4):
            for _ in range(2):  # leaves
                at = np.array([x + 0.45, y[k] + rng.normal() * 0.5, z[k] + rng.normal() * 0.5])
                turn = np.linspace(0, 2 * math.pi, 11)[:-1]
                r = 0.42 * np.where(np.arange(10) % 2, 0.6, 1.0)
                rim = at + np.stack([rng.uniform(0, 0.1, 10), r * np.cos(turn), r * np.sin(turn)], -1)
                verts = np.vstack([at + [0.12, 0, 0], rim])
                b.add('Gold', verts, np.array([(0, i, i % 10 + 1) for i in range(1, 11)]))
        for k in range(38, 60, 7):
            for j in range(26):  # a cluster
                drop = j / 26
                spread = 0.42 * (1 - drop) ** 0.7
                c = np.array([x + 0.5 + rng.uniform(0, 0.25), y[k] + rng.uniform(-spread, spread), z[k] - 0.3 - 1.6 * drop])
                b.add('Gold', *ball(c, 0.13))


def ball(at, r, rings=6, sides=8):
    la, lo = np.meshgrid(np.linspace(0, math.pi, rings), np.linspace(0, 2 * math.pi, sides, endpoint=False), indexing='ij')
    verts = np.asarray(at) + r * np.stack([np.sin(la) * np.cos(lo), np.sin(la) * np.sin(lo), np.cos(la)], -1).reshape(-1, 3)
    i, j = np.meshgrid(np.arange(rings - 1), np.arange(sides), indexing='ij')
    p, q = i * sides + j, i * sides + (j + 1) % sides
    return verts, np.concatenate([np.stack([p, p + sides, q], -1).reshape(-1, 3), np.stack([q, p + sides, q + sides], -1).reshape(-1, 3)])


def outside(x, y, area):
    """How far points are from a rectangle, and less than nothing inside it."""
    x0, y0, x1, y1 = area
    dx, dy = np.maximum(x0 - x, x - x1), np.maximum(y0 - y, y - y1)
    return np.where((dx > 0) & (dy > 0), np.hypot(np.maximum(dx, 0), np.maximum(dy, 0)), np.maximum(dx, dy))


def heights(x, y, ground):
    """What people stand on, in metres above the pavement. Steps are slopes."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    w, l = HALF
    v = np.abs(y - AXIS)
    land = np.array(ground(x, y), float)
    for side, gate, way in ((-w, WEST_GATES[-1], -1), (w, AXIS, 1)):
        on = (np.abs(y - gate) < 4.5) & (way * (x - side) >= 0)
        land = np.where(on, np.maximum(land, -way * (x - side) * STAIR[0] / STAIR[1]), land)
    h = CHEL * np.clip(1 - outside(x, y, terrace_area()) / (12 * STEP), 0, 1)
    court = (x > WEST) & (v < SIDE)
    h = np.where(court & (x < WOMEN), ISRAEL + 2.5 * C * np.clip(1 - (x - ISRAEL_X) / (4 * STEP * 1.2), 0, 1), h)
    r = np.hypot(x - WOMEN - 1.4, y - AXIS)
    h = np.where(court & (x >= WOMEN) & (x < WOMEN + 1.4) & (v < round_top()), ISRAEL, h)
    h = np.where(court & (x >= WOMEN + 1.4) & (x < EAST), np.maximum(h, CHEL + 15 * STEP * np.clip(1 - (r - round_top()) / (15 * STEP * 1.3), 0, 1)), h)
    for gate in GATES_X:  # up through the side gates
        rise = PRIESTS - 20 * STEP * np.clip((v - (SIDE + WALL + 1.0 - 10 * STEP)) / (20 * STEP), 0, 1)
        h = np.where((np.abs(x - gate) < 4.4) & (v > SIDE - 4.5) & (v < SIDE + WALL + 1.0 + 10 * STEP), rise, h)
    climb = FLOOR - 12 * STEP * np.clip((x - HOUSE_FRONT) / (12 * C), 0, 1)
    h = np.where(court & (v < 15.0) & (x > HOUSE_FRONT - 16 * C) & (x < HOUSE_FRONT + 12 * C), climb, h)
    return np.where((np.abs(x) <= w) & (np.abs(y) <= l), h, land)


def free_room(solids, rounds, half=FLOOR_HALF, gap=FLOOR_GAP):
    """How far it is from every point to the next thing in the way, up to FREE_M, and below zero inside one."""
    count = round(2 * half / gap) + 1
    line = np.linspace(-half, half, count)
    room = np.full((count, count), FREE_M)
    shapes = [((x0, y0, x1, y1), None) for x0, y0, x1, y1 in solids] + [((x - r, y - r, x + r, y + r), (x, y, r)) for x, y, r in rounds]
    for area, circle in shapes:
        x0, y0, x1, y1 = grown(area, FREE_M)
        j = slice(max(0, math.floor((x0 + half) / gap)), max(0, math.ceil((x1 + half) / gap) + 1))
        i = slice(max(0, math.floor((y0 + half) / gap)), max(0, math.ceil((y1 + half) / gap) + 1))
        x, y = np.meshgrid(line[j], line[i])
        far = np.hypot(x - circle[0], y - circle[1]) - circle[2] if circle else outside(x, y, area)
        room[i, j] = np.minimum(room[i, j], far)
    return room


def free_to_walk(b):
    """The free room for the app: whoever lands inside a wall is led out of it."""
    return moments.lead_out(free_room(b.solids, b.rounds), FLOOR_HALF, ARRIVE, FLOOR_GAP, BODY_M)


def everything(ground):
    b = Build()
    platform(b, ground)
    porticoes(b)
    courts(b)
    house(b)
    return b


def main():
    import journey  # it needs this module too
    country = journey.Country(journey.DATA)
    x, y, top = journey.temple_place(country)
    patch = next(p for p in journey.patches(country) if p.stop['place'] == 'place.jerusalem')

    def ground(a, b):
        return patch.ground(np.asarray(a, float) + x, np.asarray(b, float) + y)[0] - top
    b = everything(ground)
    for name, slots in b.models.items():
        parts = [(slot, v, f, normals(v, f)) for slot, some in sorted(slots.items()) for v, f in (merge(some),)]
        write_glb(os.path.join(journey.OUT, f'{name}.glb'), name, parts)
        print(f'{name}: {sum(len(p[2]) for p in parts)} triangles')
    for name, high, thick in (('temple_column', COLUMN, 1.3), ('temple_column_royal', ROYAL_COLUMN, 1.6), ('temple_column_court', 5.5, 0.75)):
        v, f = merge([part[1:] for part in column_shape(high, thick)])
        write_glb(os.path.join(journey.OUT, f'{name}.glb'), name, [('Marble', v, f, normals(v, f))])
    items = {name: [[x, y, top, 0.0, 1.0]] for name in b.models}
    items |= {name: [[x + a, y + c, top + z, 0.0, 1.0] for a, c, z in rows_] for name, rows_ in b.items.items()}
    with open(os.path.join(journey.DATA, 'temple.json'), 'w') as f:
        json.dump({'note': 'As in layout.json.', 'items': items}, f)

    line = np.linspace(-FLOOR_HALF, FLOOR_HALF, round(2 * FLOOR_HALF / FLOOR_GAP) + 1)
    h = heights(*np.meshgrid(line, line), ground)
    os.makedirs(moments.OUT, exist_ok=True)
    floor = type('Floor', (), {'h': h, 'gap': FLOOR_GAP})
    moments.write_floor(os.path.join(moments.OUT, 'temple.floor'), floor, free_to_walk(b), FLOOR_GAP)
    with open(os.path.join(moments.OUT, 'temple.json'), 'w') as f:
        json.dump({'floor': 'temple.floor', 'at': [x, y, top], 'half': HALF, 'porticoes': [PORTICO, ROYAL_IN + HALF[1]]}, f)
    print(f'{sum(len(v) for v in b.items.values())} columns, {len(b.solids)} walls')


if __name__ == '__main__':
    main()
