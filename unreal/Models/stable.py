"""Builds the place of the birth: the rock with its cave, the house on top, the wooden shelter, the manger and the lamp.

    Blender --background --factory-startup --python-exit-code 1 --python unreal/Models/stable.py -- [rock house shelter manger lamp]

Writes to build/unreal/birth/models. All of it is staging: scenes/nativity/birth.yaml says what we know and what we chose.
Metres, with x right, y into the hill and z up from the yard.
"""
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
from build import boolean, box, house  # noqa: E402
from cast import geometry as g  # noqa: E402
from cast.stage import BUILD  # noqa: E402
from shapes import fbm, merge, normals, tube, write_glb  # noqa: E402

OUT = os.path.join(BUILD, 'birth', 'models')
LEDGE_M = 3.3  # the top of the rock, where the house stands
MANGER = (1.12, 0.60, 0.50)  # length, width and height of the trough
HANGS_M = 1.95  # height of the lamp

HOUSE = {
    "rooms": [(-4.4, -2.4, 1.4, 2.6, 2.9), (0.8, -1.7, 4.6, 2.6, 2.5)],
    "doors": [(-0.4, -2.4)], "windows": [], "lit": [(-2.7, -2.4, 1.35), (2.9, -1.7, 1.25)],
    "beams": [box(x - 0.07, -2.75, 2.62, x + 0.07, -2.2, 2.76) for x in (-3.9, -3.0, -2.1, -1.2, -0.3, 0.6)],
    "stair": (4.6, -1.5, 2.5),
}


def solid(name, mesh):
    import bpy

    data = bpy.data.meshes.new(name)
    data.from_pydata(np.asarray(mesh[0]).tolist(), [], [tuple(map(int, f)) for f in mesh[1]])
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    return obj


def worn(obj, voxel, smooth):
    """The object in small, even triangles with its edges worn round, as numpy arrays. The object is removed."""
    import bpy

    m = obj.modifiers.new('r', 'REMESH')
    m.mode, m.voxel_size = 'VOXEL', voxel
    s = obj.modifiers.new('s', 'SMOOTH')
    s.factor, s.iterations = 0.5, smooth
    done = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    done.calc_loop_triangles()
    verts, faces = np.zeros(len(done.vertices) * 3), np.zeros(len(done.loop_triangles) * 3, np.int64)
    done.vertices.foreach_get('co', verts)
    done.loop_triangles.foreach_get('vertices', faces)
    bpy.data.objects.remove(obj)
    return verts.reshape(-1, 3), faces.reshape(-1, 3)


def rough(verts, faces, waves):
    """Pushes the surface in and out by layers of noise, each (size of a feature, depth, seed)."""
    n = normals(verts, faces)
    x, y, z = verts.T
    push = sum(depth * (fbm((x + y * 0.6) / size, (z + y * 0.8) / size, seed, 3) - 0.5) for size, depth, seed in waves)
    return verts + n * push[:, None]


def write(name, parts):
    write_glb(os.path.join(OUT, f'{name}.glb'), name, parts)
    print(f'{name}: {sum(len(p[2]) for p in parts)} triangles')


def rock():
    """The hillside: a block of limestone with a hollow in it. The ground of field.py lies under it at the height of the yard."""
    rng = np.random.default_rng(3)
    body = solid('rock', box(-9, 1.3, -1.2, 9, 12.4, LEDGE_M))
    lumps = []
    for x in np.linspace(-9.2, 9.2, 15):  # ledges and boulders along the face, but not in front of the mouth
        if abs(x) < 3.3:
            continue
        lumps.append(g.ellipsoid((x, 1.7 + rng.uniform(-0.2, 0.3), rng.uniform(0.2, 0.9)), (rng.uniform(1.0, 1.5), rng.uniform(0.8, 1.3), rng.uniform(1.0, 1.9)), 14, 9))
    lumps += [g.ellipsoid((side * 9.4, y, 0.6), (1.8, 2.2, 2.3), 16, 10) for side in (-1, 1) for y in (3.4, 6.5)]  # the ends run out into the slope
    lumps += [g.ellipsoid((x, 1.75, 3.0), (1.7, 0.75, 0.5), 16, 10) for x in (-2.4, 0.2, 2.6)]  # the brow over the mouth
    boolean(body, [triangle_mesh(m) for m in lumps], 'UNION')
    hollow = [g.ellipsoid((0, 3.6, 0.7), (3.7, 3.4, 1.9), 28, 16), g.ellipsoid((0, 1.2, 0.55), (2.85, 2.4, 1.95), 28, 16), g.ellipsoid((-2.2, 3.4, 0.5), (1.9, 1.8, 1.6), 20, 12)]
    boolean(body, [triangle_mesh(m) for m in hollow], 'DIFFERENCE')
    verts, faces = worn(body, 0.075, 3)
    verts = rough(verts, faces, [(2.2, 0.55, 5), (0.7, 0.22, 6), (0.22, 0.07, 7)])
    write('stable_rock', [('Rock', verts, faces, normals(verts, faces))])


def crooked(rng, a, b, radius, bend=0.03, segments=10, points=6):
    """A pole that was once a branch."""
    t = np.linspace(0, 1, points)[:, None]
    path = np.array(a) * (1 - t) + np.array(b) * t
    path[1:-1] += rng.normal(size=(points - 2, 3)) * bend
    return tube(path, radius * np.linspace(1.08, 0.88, points), segments, 0.1, 0.04, rng.uniform(0, 6))


def frame(rng):
    """Posts, beams and rafters. The rafters end in the rock above the mouth of the cave."""
    parts = []
    for x in (-3.0, 3.0):
        parts.append(crooked(rng, (x, -2.0, -0.3), (x * 0.985, -1.95, 2.42), 0.085))
        parts.append(crooked(rng, (x * 1.02, 0.25, -0.3), (x, 0.3, 2.70), 0.08))
        parts.append(crooked(rng, (x, -2.3, 2.36), (x, 1.2, 2.86), 0.06))
        parts.append(crooked(rng, (x, -1.96, 1.75), (x * 0.78, -1.97, 2.36), 0.045, 0.01))  # a brace in the corner
    parts.append(crooked(rng, (-3.35, -1.96, 2.44), (3.35, -1.96, 2.48), 0.085, 0.02, points=8))
    parts.append(crooked(rng, (-3.3, 0.3, 2.76), (3.3, 0.3, 2.74), 0.075, 0.02, points=8))
    for x in np.linspace(-2.6, 2.6, 7):
        parts.append(crooked(rng, (x + rng.normal() * 0.05, -2.55, 2.46), (x, 1.5, 3.02), 0.042, 0.015))
    return parts


def roof_at(y):
    """Height of the top of the rafters."""
    return 2.50 + (y + 2.55) * 0.138


def brush(rng, count, long, thick, lift):
    """Branches or stalks laid over the rafters, most of them across."""
    parts = []
    for _ in range(count):
        x, y = rng.uniform(-3.2, 3.2), rng.uniform(-2.6, 1.0)
        turn, length = rng.normal() * 0.35 + (math.pi / 2 if rng.random() < 0.25 else 0), rng.uniform(*long)
        dx, dy = math.cos(turn) * length / 2, math.sin(turn) * length / 2
        z = lift + rng.uniform(0, 0.11)
        ends = [(x + k * dx, min(y + k * dy, 1.15)) for k in (-1, 0, 1)]
        path = [(px, py, roof_at(max(py, -2.6)) + z - 0.10 * max(0.0, -2.6 - py) - (0.05 * rng.random() if k != 1 else 0)) for k, (px, py) in enumerate(ends)]
        parts.append(tube(path, np.array([1.0, 0.9, 0.35]) * rng.uniform(*thick), 4))
    return parts


def shelter():
    rng = np.random.default_rng(12)
    poles = frame(rng)
    wood, straw = merge(poles + brush(rng, 330, (0.9, 2.4), (0.008, 0.022), 0.03)), merge(brush(rng, 2600, (0.4, 1.0), (0.003, 0.007), 0.05))
    write('shelter', [('Wood', *wood, normals(*wood)), ('Straw', *straw, normals(*straw))])
    # An illustrator draws the same roof as one soft mat with a ragged edge and a few branches.
    x, y = np.meshgrid(np.linspace(-3.45, 3.45, 90), np.linspace(-2.75, 1.0, 40))
    ragged = 0.16 * (fbm(x[0] * 3.1, x[0] * 0, 4, 2) - 0.5) + 0.10 * np.abs(np.sin(x[0] * 9))
    y = y.copy()
    y[0] -= ragged
    over = 0.10 * fbm(x * 1.6, y * 3.0, 9, 2) + 0.08 * np.sin(np.clip((y + 2.75) / 3.75, 0, 1) * math.pi)
    top = np.stack([x, y, roof_at(y) + 0.10 + over], -1)
    mat = slab(top, 0.13)
    few = merge(frame(np.random.default_rng(12)) + brush(rng, 12, (1.6, 2.6), (0.018, 0.028), 0.20))
    write('shelter_story', [('Wood', *few, normals(*few)), ('Straw', *mat, normals(*mat))])


def slab(top, thick):
    """A thick sheet from a grid of points for its upper side."""
    rows, cols, _ = top.shape
    n = rows * cols
    verts = np.concatenate([top.reshape(-1, 3), top.reshape(-1, 3) - [0, 0, thick]])
    i = np.arange(n).reshape(rows, cols)
    a, b, c, d = i[:-1, :-1].ravel(), i[:-1, 1:].ravel(), i[1:, 1:].ravel(), i[1:, :-1].ravel()
    upper = np.concatenate([np.stack([a, b, c], -1), np.stack([a, c, d], -1)])
    rim = np.concatenate([i[0, :], i[1:, -1], i[-1, -2::-1], i[-2:0:-1, 0]])
    after = np.roll(rim, -1)
    side = np.concatenate([np.stack([rim, rim + n, after], -1), np.stack([after, rim + n, after + n], -1)])
    return verts, np.concatenate([upper, upper[:, ::-1] + n, side])


def stalks(rng, count, long, thick, middle, spread, rise):
    """Loose straw in a heap."""
    parts = []
    for _ in range(count):
        at = np.array(middle) + np.clip(rng.normal(size=3), -1.5, 1.5) * spread  # no straw hangs in the air next to the heap
        turn, tilt, length = rng.uniform(0, math.tau), np.clip(rng.normal(), -1.2, 1.2) * rise, rng.uniform(*long)
        way = np.array([math.cos(turn) * math.cos(tilt), math.sin(turn) * math.cos(tilt), math.sin(tilt)]) * length / 2
        sag = np.array([0, 0, 0.02])
        parts.append(tube([at - way, at + sag, at + way], np.full(3, rng.uniform(*thick)), 4))
    return parts


def manger():
    """A trough hewn from one block of limestone, with straw. Its middle is at the origin."""
    long, wide, high = MANGER
    block = solid('manger', box(-long / 2, -wide / 2, -0.12, long / 2, wide / 2, high))
    boolean(block, [box(-long / 2 + 0.09, -wide / 2 + 0.09, high - 0.26, long / 2 - 0.09, wide / 2 - 0.09, high + 1)], 'DIFFERENCE')
    verts, faces = worn(block, 0.016, 10)
    verts = rough(verts, faces, [(0.6, 0.13, 1), (0.16, 0.045, 2), (0.05, 0.012, 3)])
    verts[:, :2] *= (0.90 + 0.10 * np.clip(verts[:, 2] / high, 0, 1))[:, None]  # narrower at the foot
    stone = ('Rock', verts, faces, normals(verts, faces))
    rng = np.random.default_rng(6)
    bed = triangle_mesh(g.ellipsoid((0, 0, high - 0.13), (long / 2 - 0.07, wide / 2 - 0.07, 0.15), 30, 14))
    heap = merge([bed, *stalks(rng, 900, (0.12, 0.34), (0.0013, 0.0024), (0, 0, high + 0.0), (0.22, 0.10, 0.018), 0.22),
                  *stalks(rng, 90, (0.2, 0.42), (0.0013, 0.0022), (0, -wide / 2 + 0.05, high - 0.01), (0.3, 0.03, 0.02), 0.5)])
    write('manger', [stone, ('Straw', *heap, normals(*heap))])
    few = merge([bed, *stalks(rng, 46, (0.2, 0.38), (0.006, 0.009), (0, 0, high + 0.0), (0.27, 0.12, 0.012), 0.2),
                 *stalks(rng, 12, (0.24, 0.4), (0.006, 0.009), (0, -wide / 2 + 0.04, high - 0.01), (0.3, 0.02, 0.02), 0.6)])
    write('manger_story', [stone, ('Straw', *few, normals(*few))])
    for k in range(2):
        litter = merge(stalks(rng, 150, (0.12, 0.34), (0.0014, 0.0026), (0, 0, 0.012), (0.34, 0.34, 0.006), 0.04))
        write(f'straw_{k}', [('Straw', *litter, normals(*litter))])
        litter = merge(stalks(rng, 9, (0.18, 0.36), (0.007, 0.010), (0, 0, 0.014), (0.26, 0.26, 0.004), 0.04))
        write(f'straw_story_{k}', [('Straw', *litter, normals(*litter))])


def triangle_mesh(mesh):
    """A mesh of quads and caps as numpy triangles."""
    verts, faces = mesh
    return np.array(verts, float), np.array([(f[0], f[k], f[k + 1]) for f in faces for k in range(1, len(f) - 1)])


def lamp():
    """A clay oil lamp on three cords. The flame stands on its spout."""
    bowl = [(0.02, -0.035), (0.05, -0.03), (0.072, 0.0), (0.066, 0.022), (0.03, 0.028), (0.012, 0.022)]
    clay = merge([triangle_mesh(g.lathe(bowl, 28)), triangle_mesh(g.tube([(0, -0.05, 0.0, 0.03), (0, -0.09, 0.006, 0.022), (0, -0.115, 0.014, 0.017)], 12))])
    top = roof_at(-0.85) - HANGS_M - 0.03
    cords = merge([tube([(0.062 * math.cos(a), 0.062 * math.sin(a), 0.01), (0.03 * math.cos(a), 0.03 * math.sin(a), 0.3), (0, 0, 0.42)], np.full(3, 0.0035), 5) for a in (0.5, 2.6, 4.7)]
                  + [tube([(0, 0, 0.41), (0.004, 0, 0.5), (0, 0, top)], np.full(3, 0.005), 6)])
    write('oil_lamp', [('Clay', *clay, normals(*clay)), ('Wood', *cords, normals(*cords))])
    parts = []
    for depth, (slot, w, h, sway) in enumerate((('Flame', 0.05, 0.11, 0.16), ('Core', 0.026, 0.06, 0.1))):
        verts, faces = triangle_mesh(g.flame(w, h, sway))
        parts.append((slot, verts - [0, 0.004 * depth, 0], faces, np.tile([0.0, -1.0, 0.0], (len(verts), 1))))
    write('card_lamp_story', parts)
    verts = np.array([[-0.034, 0, -0.008], [0.034, 0, -0.008], [0.034, 0, 0.11], [-0.034, 0, 0.11]])
    write('card_lamp', [('Flame', verts, np.array([[0, 1, 2], [0, 2, 3]]), np.tile([0.0, -1.0, 0.0], (4, 1)), np.array([[0, 0], [1, 0], [1, 1], [0, 1.0]]))])


def main():
    steps = {'rock': rock, 'house': lambda: house(9, HOUSE, os.path.join(OUT, 'stable_house.glb'), 0.7), 'shelter': shelter, 'manger': manger, 'lamp': lamp}
    only = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else list(steps)
    unknown = set(only) - set(steps)
    if unknown:
        raise SystemExit(f'Unknown: {", ".join(sorted(unknown))}. Choose from {", ".join(steps)}.')
    os.makedirs(OUT, exist_ok=True)
    for name in only:
        steps[name]()


if __name__ == '__main__':
    main()
