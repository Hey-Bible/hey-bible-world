"""Builds the holy room of the temple for Gabriel's visit to Zechariah (Luke 1:8-20): walls, curtains, altar of incense, lampstand and table.

    <Blender's own python3> unreal/Models/incense.py [models layout shots]

Needs numpy only. Reads build/unreal/incense/scene.json (from `bun run unreal:scene nativity/incense`) and what journey.py and
temple.py wrote to build/unreal/journey, and writes to build/unreal/incense.

The temple of the journey is a solid block, because nobody looks into it there. Here `holy_house` stands in its place, which is
hollow. Its sizes are those of temple.py: the room is 40 by 20 cubits and 60 high (Josephus, Jewish War 5.5.5). The walls are
measured from the middle of the temple, as in temple.py, so that the surfaces of the temple look the same. The things in the room
are measured from the stage.
"""
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import journey  # noqa: E402
import presentation  # noqa: E402
import temple  # noqa: E402
from cast import geometry as g  # noqa: E402
from cast.stage import Stage  # noqa: E402
from country import Country  # noqa: E402
from field import shots  # noqa: E402
from shapes import box, merge, normals, write_glb  # noqa: E402
from temple import AXIS, FLOOR, HOUSE_FRONT, C, Build  # noqa: E402

DOOR_WALL = HOUSE_FRONT - 16 * C  # the outside of the wall with the doorway
EAST = DOOR_WALL - 6 * C  # its inside (M 4.7)
CURTAIN = EAST - 40 * C
HALF, HIGH = 10 * C, 60 * C
DOOR = (8 * C, 55 * C)  # half as wide, and high (J W 5.5.4)
OUTER = 2.2  # how thick the other walls of this model are. Nobody sees their outside
PANEL = 5  # fields along each long wall. Ours

ALTAR, ALTAR_TOP = (0.0, 5.0), 2 * C  # a cubit wide and two cubits high (Exodus 30:2)
STAND, STAND_HIGH, ARM_GAP = (-2.7, 5.3), 1.72, 0.165  # of the lampstand. Ours
TABLE = (3.1, 5.3)  # two cubits long, one wide and one and a half high (Exodus 25:23)


def walls(b):
    """The hollow house: gold on every wall, and a ceiling of wood."""
    b.model('holy_house')
    a, top = AXIS, FLOOR + HIGH
    b.box('Paving', CURTAIN - 1.0, a - HALF, FLOOR - 0.4, DOOR_WALL, a + HALF, FLOOR)
    b.box('Wood', CURTAIN - 1.0, a - HALF - 0.2, top, DOOR_WALL, a + HALF + 0.2, top + 0.6)
    for k in range(13):
        x = CURTAIN + 0.6 + k * (EAST - CURTAIN - 1.2) / 12
        b.box('Wood', x - 0.22, a - HALF, top - 0.5, x + 0.22, a + HALF, top)
    for side in (-1, 1):
        face = a + side * HALF
        b.box('Gold', CURTAIN - 1.0, face, FLOOR - 0.4, DOOR_WALL, face + side * OUTER, top + 0.6)
        for z, high, out in ((0.0, 0.42, 0.16), (0.42, 0.07, 0.21), (4.55, 0.10, 0.10), (4.65, 0.26, 0.16), (4.91, 0.08, 0.22), (12.0, 0.45, 0.20)):
            b.box('Gilt', CURTAIN, face - side * out, FLOOR + z, EAST, face, FLOOR + z + high)
        for k in range(PANEL + 1):
            pillar(b, CURTAIN + 0.55 + k * (EAST - CURTAIN - 1.1) / PANEL, face, side)
    # The wall with the doorway, and the curtain in it (J W 5.5.4).
    half, high = DOOR
    b.wall('Gold', (EAST, a - HALF - OUTER, DOOR_WALL, a + HALF + OUTER), FLOOR - 0.4, top + 0.6, [(a, 2 * half, FLOOR + high)])
    b.box('Gold', DOOR_WALL, a - half - 0.5, FLOOR - 0.4, DOOR_WALL + 0.3, a + half + 0.5, FLOOR + high + 0.5)  # shut behind the curtain: no daylight of the land comes in
    for s in (-1, 1):
        b.box('Gilt', EAST - 0.14, a + s * half, FLOOR, EAST, a + s * (half + 0.55), FLOOR + high)
    hanging(b, EAST + 0.55, half, high, 0.17, -1)
    # The curtain before the inner room (J W 5.5.5), on a golden beam.
    hanging(b, CURTAIN - 0.45, HALF, HIGH - 0.6, 0.17)
    b.box('Gold', CURTAIN - 1.0 - OUTER, a - HALF - OUTER, FLOOR - 0.4, CURTAIN - 1.0, a + HALF + OUTER, top + 0.6)


def pillar(b, x, face, side):
    """A flat pillar of smooth gold, with a base and a head."""
    for half, out, low, high in ((0.27, 0.10, 0.49, 4.55), (0.33, 0.15, 0.49, 0.75), (0.32, 0.14, 4.22, 4.55), (0.27, 0.10, 4.99, 12.0)):
        b.box('Gilt', x - half, face - side * out, FLOOR + low, x + half, face, FLOOR + high)


def hanging(b, x, half, high, deep, way=1):
    """A woven curtain in soft folds across the room. `way` is 1 if it is seen from the east, and -1 from the west."""
    y = np.linspace(-half, half, int(half * 2 / 0.025) + 1)
    fold = deep * (0.62 * np.sin(y * 7.1 + 0.6 * np.sin(y * 1.3)) + 0.26 * np.sin(y * 15.7 + 1.1) + 0.12 * np.sin(y * 3.1))
    ups = np.array([0.02, 0.5, 1.5, 3.0, 6.0, 12.0, high])
    verts = np.array([(x + f * (0.85 + 0.15 * min(1, 1.5 / (1 + z))), AXIS + v, FLOOR + z) for z in ups for v, f in zip(y, fold)], float)
    n, faces = len(y), []
    for row in range(len(ups) - 1):
        for i in range(n - 1):
            p = row * n + i
            faces += [(p, p + 1, p + n), (p + 1, p + n + 1, p + n)]
    b.add('Veil', verts, np.array(faces)[:, ::way])


# ---- The things in the room, each around its own middle, with z up from the floor ----

def solid(mesh):
    """Triangles of a mesh from cast/geometry.py."""
    verts, faces = mesh
    return np.array(verts, float), np.array([(f[0], f[k], f[k + 1]) for f in faces for k in range(1, len(f) - 1)])


def slab(x, y, z0, z1):
    """A block around the middle, `x` and `y` being half its sides."""
    return box(-x, -y, z0, x, y, z1)


def altar():
    half = C / 2
    parts = [slab(half + 0.035, half + 0.035, 0.0, 0.05), slab(half + 0.015, half + 0.015, 0.05, 0.08), slab(half - 0.02, half - 0.02, 0.08, ALTAR_TOP - 0.10)]
    parts += [slab(half, half, ALTAR_TOP - 0.10, ALTAR_TOP - 0.07), slab(half + 0.03, half + 0.03, ALTAR_TOP - 0.07, ALTAR_TOP - 0.035)]
    rim = 0.028
    for s in (-1, 1):  # the border around its top, which keeps the coals in
        parts += [box(-half, s * half - (rim if s > 0 else 0), ALTAR_TOP - 0.035, half, s * half + (0 if s > 0 else rim), ALTAR_TOP + 0.012),
                  box(s * half - (rim if s > 0 else 0), -half, ALTAR_TOP - 0.035, s * half + (0 if s > 0 else rim), half, ALTAR_TOP + 0.012)]
        for t in (-1, 1):  # a framed field on each side, and a pillar at each corner
            parts.append(box(s * (half - 0.032) - 0.022, t * (half - 0.032) - 0.022, 0.08, s * (half - 0.032) + 0.022, t * (half - 0.032) + 0.022, ALTAR_TOP - 0.10))
        for low, high in ((0.08, 0.125), (ALTAR_TOP - 0.15, ALTAR_TOP - 0.10)):
            parts += [box(-half + 0.01, s * (half - 0.014) - 0.01, low, half - 0.01, s * (half - 0.014) + 0.01, high), box(s * (half - 0.014) - 0.01, -half + 0.01, low, s * (half - 0.014) + 0.01, half - 0.01, high)]
    horns = [solid(g.tube([(s * (half - 0.022), t * (half - 0.022), ALTAR_TOP - 0.02, 0.026), (s * (half - 0.016), t * (half - 0.016), ALTAR_TOP + 0.04, 0.021),
                           (s * (half - 0.002), t * (half - 0.002), ALTAR_TOP + 0.085, 0.011), (s * (half + 0.012), t * (half + 0.012), ALTAR_TOP + 0.105, 0.003)], 14, 3)) for s in (-1, 1) for t in (-1, 1)]
    rng, lumps = np.random.default_rng(3), {'Coals': [], 'Ash': []}
    for k in range(190):
        r, a = 0.165 * math.sqrt(rng.random()), rng.uniform(0, math.tau)
        x, y, size = r * math.cos(a), r * math.sin(a), rng.uniform(0.009, 0.019)
        lumps['Ash' if k % 5 > 1 else 'Coals'].append(solid(g.ellipsoid((x, y, ALTAR_TOP - 0.012 + 0.030 * (1 - (r / 0.18) ** 2) + rng.uniform(0, 0.008)), (size, size * rng.uniform(0.7, 1.1), size * 0.75), 6, 4)))
    bed = slab(half - 0.03, half - 0.03, ALTAR_TOP - 0.05, ALTAR_TOP - 0.018)
    return [('Gilt', merge(parts), False), ('Gilt', merge(horns), True), ('Ash', bed, False), ('Ash', merge(lumps['Ash']), True), ('Coals', merge(lumps['Coals']), True)]


def flames():
    """Where the seven flames stand, from the middle of the lampstand."""
    return [(k * ARM_GAP, 0.0, STAND_HIGH + 0.035) for k in range(-3, 4)]


def lampstand():
    """Six round arms from one stem, with cups like almond blossom (Exodus 25:31-36), on a base of three steps."""
    gold = [solid(g.lathe([(0.30, 0.0), (0.30, 0.05), (0.27, 0.06), (0.27, 0.11), (0.22, 0.12), (0.22, 0.165), (0.10, 0.20), (0.045, 0.30), (0.024, 0.36)], 8)),
            solid(g.tube([(0, 0, 0.30, 0.024), (0, 0, STAND_HIGH - 0.02, 0.019)], 20, 2))]
    knobs = [(0, 0, z) for z in (0.44, 0.60)]
    for k in (1, 2, 3):
        wide = k * ARM_GAP
        low = STAND_HIGH - 0.10 - wide * 1.05
        knobs.append((0, 0, low - 0.0))
        for s in (-1, 1):
            path = [(s * wide * math.sin(t), 0, low + (STAND_HIGH - 0.10 - low) * (1 - math.cos(t)), 0.0155) for t in np.linspace(0, math.pi / 2, 15)]
            gold.append(solid(g.tube([*path, (s * wide, 0, STAND_HIGH - 0.02, 0.0155)], 16, 1)))
            knobs += [(path[i][0], 0, path[i][2]) for i in ((7,) if k == 1 else (5, 10))]
    for x, y, z in knobs:
        gold.append(solid(g.ellipsoid((x, y, z), (0.034, 0.034, 0.024), 16, 10)))
        gold.append(solid(g.ellipsoid((x, y, z), (0.027, 0.027, 0.036), 16, 10)))
    oil = []
    for x, y, z in flames():
        top = z - 0.035
        gold.append(solid(g.lathe([(0.012, top - 0.06), (0.030, top - 0.045), (0.018, top - 0.03), (0.040, top - 0.005), (0.052, top + 0.022), (0.047, top + 0.024), (0.034, top + 0.010), (0.004, top + 0.008)], 24)))
        gold[-1][0][:, :2] += [x, y]
        disc = solid(g.ellipsoid((x, y, top + 0.012), (0.038, 0.038, 0.004), 20, 6))
        oil.append(disc)
        oil.append(solid(g.tube([(x, y, top + 0.010, 0.004), (x, y, top + 0.036, 0.003)], 8)))
    return [('Gilt', merge(gold), True), ('Ash', merge(oil), True)]


def table():
    """Twelve loaves in two piles of six (Leviticus 24:5-6) and two cups on a golden table with a border (Exodus 25:23-30)."""
    x, y, top = C / 2, C, 1.5 * C
    parts = [slab(x, y, top - 0.035, top), slab(x - 0.03, y - 0.03, top - 0.115, top - 0.035), slab(x + 0.012, y + 0.012, top - 0.030, top - 0.012)]
    legs = [solid(g.tube([(s * (x - 0.05), t * (y - 0.05), 0.0, 0.030), (s * (x - 0.05), t * (y - 0.05), 0.05, 0.030), (s * (x - 0.05), t * (y - 0.05), 0.08, 0.018), (s * (x - 0.05), t * (y - 0.05), 0.35, 0.027),
                          (s * (x - 0.05), t * (y - 0.05), top - 0.11, 0.022)], 16, 3)) for s in (-1, 1) for t in (-1, 1)]
    bread, rng = [], np.random.default_rng(8)
    for t in (-1, 1):
        for k in range(6):
            dx, dy = rng.uniform(-0.006, 0.006, 2)
            bread.append(solid(g.puff((dx, t * 0.20 + dy, top + 0.029 + 0.050 * k), (0.150, 0.132, 0.036), 18, 0.10, 3 + k + 7 * t, 40, 20)))
        legs.append(solid(g.lathe([(0.018, top + 0.305), (0.022, top + 0.311), (0.034, top + 0.343), (0.030, top + 0.343), (0.004, top + 0.318)], 20)))
        legs[-1][0][:, 1] += t * 0.20
    return [('Gilt', merge(parts), False), ('Gilt', merge(legs), True), ('Bread', merge(bread), True)]


def upright(half, low, high):
    """An upright card. UV0 runs from 0 to 1 across and up."""
    verts = np.array([[-half, 0, low], [half, 0, low], [half, 0, high], [-half, 0, high]], float)
    return verts, np.array([[0, 1, 2], [0, 2, 3]]), np.tile([0.0, -1.0, 0.0], (4, 1)), np.array([[0, 0], [1, 0], [1, 1], [0, 1.0]])


def flame():
    """A drawn flame on an upright card, larger than life, so that it can be seen from the door."""
    out = []
    for depth, (slot, wide, high, sway) in enumerate((('Flame', 0.085, 0.19, 0.16), ('Core', 0.042, 0.10, 0.1))):
        verts, faces = solid(g.flame(wide, high, sway))
        out.append((slot, verts - [0, 0.004 * depth, 0], faces, np.tile([0.0, -1.0, 0.0], (len(verts), 1))))
    return out


def models(out):
    os.makedirs(out, exist_ok=True)
    b = Build()
    walls(b)
    for name, slots in b.models.items():
        write_glb(os.path.join(out, f'{name}.glb'), name, [(slot, v, f, normals(v, f)) for slot, some in sorted(slots.items()) for v, f in (merge(some),)])
    for name, parts in (('incense_altar', altar()), ('lampstand', lampstand()), ('bread_table', table())):
        by_slot = {}
        for slot, mesh, _ in parts:
            by_slot.setdefault(slot, []).append(mesh)
        write_glb(os.path.join(out, f'{name}.glb'), name, [(slot, v, f, normals(v, f)) for slot, some in by_slot.items() for v, f in (merge(some),)])
    write_glb(os.path.join(out, 'card_smoke.glb'), 'card_smoke', [('Smoke', *upright(0.85, 0, 5.2))])
    write_glb(os.path.join(out, 'card_dawning.glb'), 'card_dawning', [('Dawning', *upright(0.95, -1.3, 1.3))])
    write_glb(os.path.join(out, 'card_flame_drawn.glb'), 'card_flame_drawn', flame())
    print(f'{sum(len(f) for slots in b.models.values() for some in slots.values() for _, f in some)} triangles of walls')


class Room(presentation.Court):
    """The floor of the holy room under the actors. Outside its walls it is as high: nobody gets there."""

    def height(self, x, y):
        return np.full(np.broadcast(np.asarray(x, float), np.asarray(y, float)).shape, self.top + FLOOR)


def layout(room, land, built):
    """Only the land, and this house in place of the temple: nothing else can be seen from inside."""
    stage = room.stage
    base = float(room.height(stage.x0, stage.y0))

    def put(at, turned=0.0):
        x, y = stage.to_map(*at)
        return [[float(x), float(y), base, turned - stage.heading, 1.0]]  # yaw runs anticlockwise, and a heading clockwise

    def spot(at, up=0.0):
        x, y = stage.to_map(*at[:2])
        return [float(x), float(y), base + up]
    house = built['items']['temple_house'][0]
    spots = {'angel': spot(next(m['at'] for m in stage.figures() if m['id'] == 'gabriel'), 1.15), 'altar': spot(ALTAR, ALTAR_TOP), 'lamps': spot(STAND, STAND_HIGH),
             'flames': [spot((STAND[0] + x, STAND[1] + y), z) for x, y, z in flames()], 'room': spot((0.0, 2.5), 3.2), 'door': spot((0.0, -6.2), 2.4), 'high': spot((0.0, 3.0), 9.0), 'face': spot((1.0, 6.9), 2.3)}
    items = {'holy_house': [house], 'incense_altar': put(ALTAR), 'lampstand': put(STAND), 'bread_table': put(TABLE)}
    with open(os.path.join(stage.folder, 'layout.json'), 'w') as f:
        json.dump({'note': 'As in the layout.json of the journey.', 'stage': [stage.x0, stage.y0, base], 'heading_deg': stage.heading, 'land': land['land'], 'items': items, 'spots': spots}, f)
    print(f'the floor is {base:.1f} m up; {len(items)} kinds of things')


def main():
    steps = ('models', 'layout', 'shots')
    only = sys.argv[1:] or steps
    unknown = set(only) - set(steps)
    if unknown:
        raise SystemExit(f'Unknown: {", ".join(sorted(unknown))}. Choose from {", ".join(steps)}.')
    room = Room(Country(journey.DATA), Stage('incense'))
    if 'models' in only:
        models(os.path.join(room.stage.folder, 'models'))
    if 'layout' in only:
        room.write_floor()
        found = []
        for file in ('layout', 'temple'):
            with open(os.path.join(journey.DATA, f'{file}.json')) as f:
                found.append(json.load(f))
        layout(room, *found)
    if 'shots' in only:
        shots(room)


if __name__ == '__main__':
    main()
