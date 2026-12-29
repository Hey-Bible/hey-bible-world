"""Builds the house that the wise men come to: the one from stable.py with a room in it, what stands in the room, and the star.

    Blender --background --factory-startup --python-exit-code 1 --python unreal/Models/room.py -- [house things lamps star]

Writes to build/unreal/magi/models. All of it is staging: scenes/nativity/magi.yaml says what we know and what we chose.
Metres. The house has its own middle, like the one in stable.py. The things of the room are in stage metres, with the
floor of the room at 0.
"""
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import stable  # noqa: E402
from build import box, house  # noqa: E402
from cast import geometry as g  # noqa: E402
from cast.stage import BUILD  # noqa: E402
from magi import HOUSE_AT, NICHES, ROOM  # noqa: E402
from shapes import fbm, merge, normals, tube, write_glb  # noqa: E402

OUT = os.path.join(BUILD, 'magi', 'models')
HIGH = 2.55  # the ceiling


def in_house(x0, y0, z0, x1, y1, z1):
    """A box given in stage metres, for the house, which is built around its own middle."""
    return box(x0 - HOUSE_AT[0], y0 - HOUSE_AT[1], z0, x1 - HOUSE_AT[0], y1 - HOUSE_AT[1], z1)


def niche(x, y, z, way):
    """A hollow for a lamp, cut from the room into the wall. `way` is where the wall is."""
    dx, dy = way
    return in_house(min(x, x + 0.2 * dx) - 0.18 * abs(dy), min(y, y + 0.2 * dy) - 0.18 * abs(dx), z, max(x, x + 0.2 * dx) + 0.18 * abs(dy), max(y, y + 0.2 * dy) + 0.18 * abs(dx), z + 0.42)


def shape():
    x0, y0, x1, y1 = ROOM
    return {**stable.HOUSE, 'doors': [], 'open': stable.HOUSE['doors'], 'voxel': 0.045, 'pane': 0.13,
            'hollow': [in_house(x0, y0, 0.0, x1, y1, HIGH), *(niche(*n) for n in NICHES)],
            'more': [in_house(-4.4, 1.35, -1.1, 6.3, 5.4, 0.0)]}  # the terrace before the door


def write(name, parts):
    write_glb(os.path.join(OUT, f'{name}.glb'), name, parts)
    print(f'{name}: {sum(len(p[2]) for p in parts)} triangles')


def jar(x, y, high, wide, turn=0.0):
    """A storage jar with two handles."""
    line = [(0.30, 0.0), (0.42, 0.06), (0.86, 0.38), (1.0, 0.62), (0.84, 0.82), (0.42, 0.92), (0.40, 0.98), (0.50, 1.0), (0.40, 1.0), (0.34, 0.95)]
    body = stable.triangle_mesh(g.lathe([(r * wide, z * high) for r, z in line], 40))
    c, s = math.cos(turn), math.sin(turn)
    parts = [body]
    for side in (-1, 1):
        path = [(side * wide * r, 0.0, z * high) for r, z in ((0.46, 0.94), (0.80, 0.96), (1.02, 0.84), (0.90, 0.74))]
        parts.append(tube(path, np.full(4, 0.10 * wide), 10))
    verts, faces = merge(parts)
    return verts @ np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]]) + [x, y, 0], faces


def mat(x0, y0, x1, y1):
    """A reed mat, with its reeds running across."""
    across, along = int((x1 - x0) / 0.012), 40
    x, y = np.meshgrid(np.linspace(x0, x1, across), np.linspace(y0, y1, along))
    top = 0.016 + 0.004 * np.sin((x - x0) * math.tau / 0.036) + 0.006 * (fbm(x * 1.3, y * 1.3, 5, 2) - 0.5)
    y = y + 0.02 * (fbm(x * 7, y * 0, 8, 2) - 0.5)
    return stable.slab(np.stack([x, y, top], -1), 0.02)


def blanket(x, y, z, long, deep, high, seed):
    """A folded blanket: a few soft layers on each other."""
    parts, layers = [], 4
    for k in range(layers):
        u, v = np.meshgrid(np.linspace(-1, 1, 30), np.linspace(-1, 1, 20))
        rim = np.clip((1 - np.abs(u) ** 8) * (1 - np.abs(v) ** 6), 0, 1) ** 0.5
        thick = high / layers
        grid = np.stack([x + u * long / 2 * (1 - 0.02 * k), y + v * deep / 2 * (1 - 0.03 * k), z + thick * (k + 0.35 + 0.6 * rim) + 0.008 * (fbm(u * 2 + seed, v * 2 + k, seed, 2) - 0.5)], -1)
        parts.append(stable.slab(grid, thick * 0.55))
    return merge(parts)


def things():
    x0, y0, x1, y1 = ROOM
    rng = np.random.default_rng(21)
    poles = [stable.crooked(rng, (x, y0 - 0.1, HIGH - 0.06), (x + rng.normal() * 0.05, y1 + 0.1, HIGH - 0.05), 0.07, 0.02) for x in np.linspace(x0 + 0.35, x1 - 0.35, 7)]
    seat = stable.solid('bench', box(x0 - 0.1, y1 - 0.42, -0.1, -1.1, y1 + 0.15, 0.42))
    seat, faces = stable.worn(seat, 0.04, 4)
    seat = stable.rough(seat, faces, [(0.8, 0.06, 1), (0.2, 0.02, 2)])
    clay = merge([jar(0.95, 9.42, 0.72, 0.21), jar(0.42, 9.58, 0.50, 0.16, 0.7), jar(-3.36, 5.98, 0.62, 0.19, 0.4),
                  stable.triangle_mesh(g.moved(g.lathe([(0.05, 0), (0.07, 0.005), (0.13, 0.055), (0.12, 0.055), (0.05, 0.012)], 30), (-1.45, 9.66, 0.43)))])
    straw, wood, wool = mat(-3.3, 7.0, -0.95, 9.1), merge(poles), merge([blanket(-3.35, 9.64, 0.42, 0.52, 0.34, 0.15, 3)])
    write('room_things', [('Plaster', seat, faces, normals(seat, faces)), ('Clay', *clay, normals(*clay)), ('Wood', *wood, normals(*wood)),
                          ('Straw', *straw, normals(*straw)), ('Wool', *wool, normals(*wool))])


def lamps():
    """A clay lamp that stands in a niche. Its spout is at -y."""
    bowl = [(0.03, 0.0), (0.05, 0.004), (0.072, 0.034), (0.066, 0.054), (0.03, 0.058), (0.012, 0.052)]
    clay = merge([stable.triangle_mesh(g.lathe(bowl, 28)), stable.triangle_mesh(g.tube([(0, -0.05, 0.034, 0.028), (0, -0.09, 0.040, 0.021), (0, -0.115, 0.048, 0.016)], 12))])
    write('wall_lamp', [('Clay', *clay, normals(*clay))])


def star():
    """Flat shapes that face the camera: one square for the shader of the realistic look, and a drawn star for the storybook."""
    half = 5.0
    verts = np.array([[-half, 0, -half], [half, 0, -half], [half, 0, half], [-half, 0, half]])
    write('card_star', [('Star', verts, np.array([[0, 1, 2], [0, 2, 3]]), np.tile([0.0, -1.0, 0.0], (4, 1)), np.array([[0, 0], [1, 0], [1, 1], [0, 1.0]]))])
    parts = []
    for depth, (slot, mesh) in enumerate((('Rays', g.rays(16, 0.75, 1.75, 0.09)), ('Edge', g.star_light(2.3, 3.5, 0.0, 0.62)), ('Core', g.star_light(1.35, 2.2, 0.0, 0.66)))):
        verts, faces = stable.triangle_mesh(mesh) if slot == 'Rays' else fan(mesh)
        parts.append((slot, verts - [0, 0.02 * depth, 0], faces, np.tile([0.0, -1.0, 0.0], (len(verts), 1))))
    write('card_star_story', parts)


def fan(mesh):
    """Triangles around the middle of a flat outline: a star is not convex, so it cannot be cut from one corner."""
    rim = np.array(mesh[0], float)
    n = len(rim)
    return np.concatenate([rim, rim.mean(0, keepdims=True)]), np.array([(n, k, (k + 1) % n) for k in range(n)])


def main():
    steps = {'house': lambda: house(9, shape(), os.path.join(OUT, 'magi_house.glb'), 0.7), 'things': things, 'lamps': lamps, 'star': star}
    only = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else list(steps)
    unknown = set(only) - set(steps)
    if unknown:
        raise SystemExit(f'Unknown: {", ".join(sorted(unknown))}. Choose from {", ".join(steps)}.')
    os.makedirs(OUT, exist_ok=True)
    for name in only or steps:
        steps[name]()


if __name__ == '__main__':
    main()
