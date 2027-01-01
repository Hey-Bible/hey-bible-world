"""Builds the courtyard where Gabriel comes to Mary: its floor and walls, the oven, the jars, and the basket of wool beside her.

    Blender --background --factory-startup --python-exit-code 1 --python unreal/Models/yard.py

Writes build/unreal/annunciation/models/yard.glb. All of it is staging. Stage metres, with the floor at 0. Reads no scene, and takes its
measures from annunciation.py.
"""
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import stable  # noqa: E402
from annunciation import GATE, PATH, YARD  # noqa: E402
from build import boolean, box  # noqa: E402
from cast import geometry as g  # noqa: E402
from cast.stage import BUILD  # noqa: E402
from room import jar, mat  # noqa: E402
from shapes import fbm, merge, normals, tube, write_glb  # noqa: E402

OUT = os.path.join(BUILD, 'annunciation', 'models')
DEEP_M = 1.5  # how far the walls go down, past the lowest ground under the yard
THICK_M, LOW_M, HIGH_M = 0.4, 1.05, 1.65  # the walls: one can look over the one in front
OVEN = (-3.55, 7.15)
BASKET = (-2.15, 5.35)


def walls():
    """Field stones in mud: a low wall in front, higher ones at the sides, and two posts at the gate."""
    left, front, right, back = YARD
    solids = [box(left, front, -DEEP_M, right, front + THICK_M, LOW_M), box(left, front, -DEEP_M, left + THICK_M + 0.12, back + 0.9, HIGH_M),
              box(right - THICK_M - 0.12, front, -DEEP_M, right, back + 0.9, HIGH_M),
              *(box(GATE[0] - 0.07, y - 0.25, -DEEP_M, GATE[2] + 0.07, y + 0.25, HIGH_M + 0.25) for y in (GATE[1] - 0.25, GATE[3] + 0.25)),
              box(PATH[0] - 0.1, PATH[1], -DEEP_M, PATH[2], PATH[3], -0.05)]  # holds the path up
    body = stable.solid('walls', solids[0])
    boolean(body, solids[1:], 'UNION')
    boolean(body, [box(GATE[0] - 0.5, GATE[1], -0.02, GATE[2] + 0.5, GATE[3], HIGH_M + 2)], 'DIFFERENCE')
    verts, faces = stable.worn(body, 0.055, 3)
    return stable.rough(verts, faces, [(1.6, 0.16, 5), (0.32, 0.07, 6)]), faces


def floor():
    """Trodden earth, flat to within a finger."""
    parts = []
    for left, front, right, back in (YARD, (GATE[0] - 0.3, *PATH[1:])):
        x, y = np.meshgrid(np.arange(left, right + 0.05, 0.1), np.arange(front, back + 0.05, 0.1))
        low = 0.004 if len(parts) else 0.0  # the two overlap at the gate, and must not share a plane
        parts.append(stable.slab(np.stack([x, y, -0.008 - low + 0.016 * (fbm(x / 0.9, y / 0.9, 4, 3) - 0.5)], -1), 0.05))
    return merge(parts)


def oven():
    """A dome of clay with a hole at the top and a mouth, where bread is baked. Nobody uses it now."""
    x, y = OVEN
    line = [(0.52, 0.0), (0.53, 0.10), (0.49, 0.30), (0.38, 0.47), (0.24, 0.56), (0.17, 0.58), (0.14, 0.55), (0.15, 0.50), (0.30, 0.42), (0.42, 0.25), (0.45, 0.02)]
    body = stable.solid('oven', stable.triangle_mesh(g.moved(g.lathe(line, 48), (x, y, 0))))
    boolean(body, [stable.triangle_mesh(g.ellipsoid((x + 0.30, y - 0.42, 0.12), (0.20, 0.30, 0.17), 20, 12))], 'DIFFERENCE')
    verts, faces = stable.worn(body, 0.025, 3)
    return stable.rough(verts, faces, [(0.4, 0.05, 8), (0.10, 0.012, 9)]), faces


def basket():
    """A shallow basket of woven straw, and the wool in it."""
    x, y = BASKET
    coils = []
    for k in range(7):  # coils of straw laid on each other
        r, up = 0.155 + 0.011 * k, 0.014 + 0.021 * k
        ring = [(x + r * math.cos(a), y + r * math.sin(a), up) for a in np.linspace(0, math.tau, 49)]
        coils.append(tube(ring, np.full(49, 0.0125), 8))
    coils.append(stable.triangle_mesh(g.moved(g.lathe([(0.150, 0.004), (0.150, 0.014), (0.004, 0.014)], 40), (x, y, 0))))
    wool = [stable.triangle_mesh(g.puff((x + dx, y + dy, up), (r, r, 0.75 * r), 26, 0.24, seed, 48, 30))
            for dx, dy, up, r, seed in ((-0.06, 0.02, 0.13, 0.105, 1), (0.07, 0.05, 0.13, 0.095, 2), (0.02, -0.07, 0.135, 0.100, 3), (0.0, 0.02, 0.19, 0.090, 4))]
    return merge(coils), merge(wool)


def main():
    os.makedirs(OUT, exist_ok=True)
    straw, wool = basket()
    clay = merge([oven(), jar(3.55, 7.75, 0.74, 0.22), jar(3.02, 7.86, 0.52, 0.165, 0.7), jar(3.95, 7.30, 0.46, 0.15, 1.9)])
    straw = merge([straw, mat(-2.35, 5.05, -0.45, 6.55)])
    parts = [(slot, *mesh, normals(*mesh)) for slot, mesh in (('Stone', walls()), ('Earth', floor()), ('Clay', clay), ('Straw', straw), ('Fleece', wool))]
    write_glb(os.path.join(OUT, 'yard.glb'), 'yard', parts)
    print(f'yard: {sum(len(p[2]) for p in parts)} triangles')


if __name__ == '__main__':
    main()
