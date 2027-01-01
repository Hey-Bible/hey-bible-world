"""Builds the yard where Elizabeth meets Mary: a level terrace on the slope, its walls, a vine over poles, jars, a hand mill and a mat.

    Blender --background --factory-startup --python-exit-code 1 --python unreal/Models/terrace.py

Writes build/unreal/visitation/models/terrace.glb. All of it is staging. Stage metres, with the floor at 0. Reads no scene, and takes its
measures from visitation.py.
"""
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import stable  # noqa: E402
from build import boolean, box  # noqa: E402
from cast import geometry as g  # noqa: E402
from cast.stage import BUILD  # noqa: E402
from room import jar, mat  # noqa: E402
from shapes import fbm, merge, normals, write_glb  # noqa: E402
from visitation import GATE, PATH, YARD  # noqa: E402

OUT = os.path.join(BUILD, 'visitation', 'models')
DEEP_M = 3.6  # how far the walls go down: the slope falls away under the yard
THICK_M, LOW_M, HIGH_M = 0.45, 0.95, 1.75  # one can look over the low walls to the hills
VINE = (-4.75, 5.35, -2.75, 7.75)  # the frame of poles beside the door: left, front, right, back
VINE_UP_M = 2.35
MILL = (-3.5, 6.55)
STEP_M = 0.17


def walls():
    """Field stones in mud: a high wall on the left, low ones on the other sides, and two posts at the gate. What holds up the path is of the same."""
    left, front, right, back = YARD
    solids = [box(left, front, -DEEP_M, right, front + THICK_M, LOW_M), box(left, front, -DEEP_M, left + THICK_M + 0.1, back + 0.2, HIGH_M),
              box(right - THICK_M, front, -DEEP_M, right, back, LOW_M), box(1.2, back - THICK_M, -DEEP_M, right, back, LOW_M),
              box(left + 0.2, front + 0.2, -DEEP_M, right - 0.2, back + 0.1, -0.20),
              *(box(GATE[0] - 0.05, y - 0.25, -DEEP_M, GATE[2] + 0.05, y + 0.25, LOW_M + 0.40) for y in (GATE[1] - 0.25, GATE[3] + 0.25)),
              box(PATH[0] - 0.1, PATH[1], -DEEP_M, PATH[2], PATH[3], -0.09),
              *(box(PATH[2] - 0.1, PATH[1], -DEEP_M, PATH[2] + 0.36 * (k + 1), PATH[3], -0.05 - STEP_M * (k + 1)) for k in range(5))]
    body = stable.solid('walls', solids[0])
    boolean(body, solids[1:], 'UNION')
    boolean(body, [box(GATE[0] - 0.5, GATE[1], -0.02, GATE[2] + 0.5, GATE[3], HIGH_M + 2)], 'DIFFERENCE')
    verts, faces = stable.worn(body, 0.06, 3)
    return stable.rough(verts, faces, [(1.6, 0.16, 5), (0.32, 0.07, 6)]), faces


def floor():
    """Trodden earth, flat to within a finger."""
    parts = []
    left, front, right, back = YARD
    inner = left + 0.2, front + 0.2, right - 0.15, back + 0.1  # its edge ends in the walls
    for left, front, right, back in (inner, (GATE[0] - 0.3, PATH[1] + 0.08, PATH[2] - 0.05, PATH[3] - 0.08)):
        x, y = np.meshgrid(np.arange(left, right + 0.05, 0.1), np.arange(front, back + 0.05, 0.1))
        low = 0.004 if parts else 0.0  # the two overlap at the gate, and must not share a plane
        parts.append(stable.slab(np.stack([x, y, -0.008 - low + 0.016 * (fbm(x / 0.9, y / 0.9, 4, 3) - 0.5)], -1), 0.16))
    return merge(parts)


def frame(rng):
    """Six posts and the poles that lie on them."""
    left, front, right, back = VINE
    posts = [stable.crooked(rng, (x, y, -0.1), (x + rng.normal() * 0.03, y, VINE_UP_M + 0.05), 0.055, 0.02) for x in (left, right) for y in (front, back)]
    beams = [stable.crooked(rng, (x, front - 0.35, VINE_UP_M), (x, back + 0.25, VINE_UP_M + 0.02), 0.05, 0.02) for x in (left, right)]
    poles = [stable.crooked(rng, (left - 0.35, y, VINE_UP_M + 0.09), (right + 0.35, y, VINE_UP_M + 0.10), 0.034, 0.025) for y in np.linspace(front - 0.2, back + 0.1, 7)]
    return merge(posts + beams + poles)


def vine(rng):
    """An old vine that climbs a post and runs out over the poles. Returns its stems, its leaves and the normals of these."""
    left, front, right, back = VINE
    foot, head = np.array((right + 0.12, back - 0.1, -0.05)), np.array((right + 0.02, back - 0.15, VINE_UP_M + 0.12))
    stems = [stable.crooked(rng, foot, head, 0.050, 0.05, 12, 8)]
    at = []
    for k in range(9):
        end = np.array((rng.uniform(left - 0.35, right + 0.2), rng.uniform(front - 0.35, back), VINE_UP_M + 0.17))
        stems.append(stable.crooked(rng, head, end, 0.018, 0.10, 7, 9))
        t = rng.uniform(0.08, 1.0, 95)[:, None]
        at.append(head * (1 - t) + end * t + rng.normal(size=(95, 3)) * [0.24, 0.24, 0.055] + [0, 0, 0.02])
    for _ in range(7):  # shoots that hang over the front edge
        top = np.array((rng.uniform(left - 0.3, right + 0.3), front - rng.uniform(0.15, 0.35), VINE_UP_M + 0.08))
        low = top + (rng.normal() * 0.08, -0.05, -rng.uniform(0.25, 0.6))
        stems.append(stable.crooked(rng, top, low, 0.008, 0.02, 6, 6))
        t = rng.uniform(0, 1, 11)[:, None]
        at.append(top * (1 - t) + low * t + rng.normal(size=(11, 3)) * 0.04)
    at = np.concatenate(at)
    count = len(at)
    # Broad leaves with five points. They lie flat to the light, a little tipped, and the shoots' leaves hang.
    turn, long = rng.uniform(0, math.tau, count), rng.uniform(0.065, 0.105, count)
    rim = np.array([(0, -0.55), (0.62, -0.72), (0.55, -0.12), (1.0, 0.20), (0.42, 0.36), (0, 1.1), (-0.42, 0.36), (-1.0, 0.20), (-0.55, -0.12), (-0.62, -0.72)])
    up = rng.normal(size=(count, 3)) * 0.38 + [0, -0.12, 1]
    up /= np.linalg.norm(up, axis=1, keepdims=True)
    along = np.stack([np.cos(turn), np.sin(turn), np.zeros(count)], -1)
    along -= up * np.sum(along * up, 1, keepdims=True)
    along /= np.linalg.norm(along, axis=1, keepdims=True)
    across = np.cross(along, up)
    corners = at[:, None] + long[:, None, None] * (rim[None, :, :1] * across[:, None] + rim[None, :, 1:] * along[:, None]) - 0.10 * long[:, None, None] * np.linalg.norm(rim, axis=1)[None, :, None] * up[:, None]
    verts = np.concatenate([at[:, None], corners], 1).reshape(-1, 3)
    base = np.arange(count)[:, None] * 11
    faces = np.concatenate([base + [0, k + 1, (k + 1) % 10 + 1] for k in range(10)])
    lit = np.repeat(up * 0.6 + [0, 0, 0.4], 11, 0)
    lit /= np.linalg.norm(lit, axis=1, keepdims=True)
    shade = np.repeat(np.stack([rng.uniform(0, 1, count), rng.uniform(0.35, 1, count)], -1), 11, 0)
    return merge(stems), (verts, faces, lit, shade)


def mill():
    """Two round stones to grind grain by hand, and the flour bowl beside them."""
    x, y = MILL
    low = g.moved(g.lathe([(0.02, 0.0), (0.235, 0.0), (0.245, 0.03), (0.240, 0.095), (0.02, 0.105)], 40), (x, y, 0.0))
    high = g.moved(g.lathe([(0.02, 0.108), (0.205, 0.108), (0.212, 0.13), (0.200, 0.185), (0.07, 0.20), (0.045, 0.17), (0.02, 0.165)], 40), (x, y, 0.0))
    verts, faces = merge([stable.triangle_mesh(low), stable.triangle_mesh(high)])
    return stable.rough(verts, faces, [(0.10, 0.012, 3)]), faces


def main():
    os.makedirs(OUT, exist_ok=True)
    rng = np.random.default_rng(7)
    stems, (leaves, leaf_faces, lit, shade) = vine(rng)
    bowl = stable.triangle_mesh(g.moved(g.lathe([(0.05, 0), (0.08, 0.005), (0.16, 0.075), (0.148, 0.075), (0.05, 0.014)], 32), (MILL[0] + 0.48, MILL[1] - 0.12, 0.0)))
    clay = merge([bowl, jar(0.35, 7.55, 0.76, 0.23), jar(0.86, 7.40, 0.50, 0.16, 0.7), jar(4.55, 7.25, 0.62, 0.19, 0.4), jar(-0.62, 7.80, 0.44, 0.145, 1.9)])
    handle = stable.crooked(rng, (MILL[0] + 0.14, MILL[1], 0.16), (MILL[0] + 0.145, MILL[1], 0.36), 0.016, 0.003)
    parts = [(slot, *mesh, normals(*mesh)) for slot, mesh in (('Stone', merge([walls(), mill()])), ('Earth', floor()), ('Clay', clay), ('Straw', mat(-4.35, 5.65, -2.95, 7.35)),
                                                              ('Wood', merge([frame(rng), stems, handle])))]
    parts.append(('Leaf', leaves, leaf_faces, lit, shade))
    write_glb(os.path.join(OUT, 'terrace.glb'), 'terrace', parts)
    print(f'terrace: {sum(len(p[2]) for p in parts)} triangles')


if __name__ == '__main__':
    main()
