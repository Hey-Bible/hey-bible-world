"""What people in a village gather around and carry: a water jar and a well. One shape each, for both looks.

A thing stands at the origin. Its parts have the colours of the storybook, or stone and clay for the realistic look.
"""
import math

import numpy as np

from . import geometry as g

JAR = [(0.045, 0.0), (0.085, 0.025), (0.128, 0.11), (0.140, 0.19), (0.122, 0.27), (0.070, 0.325), (0.046, 0.35), (0.046, 0.385), (0.062, 0.405), (0.052, 0.408), (0.036, 0.385), (0.034, 0.34)]
WELL_M, WALL_M, HIGH_M = 0.86, 0.34, 0.62  # from the middle to the outside of the wall, how thick and how high the wall is


def jar():
    """A water jar with two small handles."""
    handles = [g.tube([(s * 0.118, 0, 0.27, 0.013), (s * 0.150, 0, 0.315, 0.013), (s * 0.125, 0, 0.360, 0.013), (s * 0.050, 0, 0.365, 0.013)], 10) for s in (-1, 1)]
    return {'clay': [g.lathe(JAR, 32), *handles]}


def turned(mesh, angle, at=(0, 0, 0)):
    a, b = math.cos(angle), math.sin(angle)
    return [(x * a - y * b + at[0], x * b + y * a + at[1], z + at[2]) for x, y, z in mesh[0]], mesh[1]


def trough():
    """A hollow block, as one closed mesh. Built of several boxes, it had faces in the same place, and those flicker."""
    def ring(x, y, z):
        return [(-x, -y, z), (x, -y, z), (x, y, z), (-x, y, z)]
    points = ring(0.65, 0.26, -0.10) + ring(0.65, 0.26, 0.34) + ring(0.55, 0.17, 0.34) + ring(0.55, 0.17, 0.06)
    around = [(low + k, low + (k + 1) % 4, low + 4 + (k + 1) % 4, low + 4 + k) for low in (0, 4, 8) for k in range(4)]
    return points, [(3, 2, 1, 0), *around, (12, 13, 14, 15)]


def well():
    """A ring of rough stones around dark water, with a trough for the animals beside it."""
    rng, stones = np.random.default_rng(5), []
    middle = WELL_M - WALL_M / 2
    for course, (count, low, high) in enumerate(((11, -0.25, 0.20), (12, 0.20, 0.42), (9, 0.42, HIGH_M))):
        for k in range(count):
            wide = math.tau * middle / count * 0.985
            size = wide, WALL_M * rng.uniform(0.92, 1.08) + (0.05 if course == 2 else 0), high - low - 0.012 + rng.uniform(-0.012, 0.012)
            stones.append(turned(g.moved(g.box(size), (0, middle + rng.uniform(-0.015, 0.015), low)), math.tau * (k + 0.5 * (course % 2)) / count))
    aside = 0.35, (1.45, 0.25, 0.0)
    water = [g.lathe([(0.01, 0.10), (middle, 0.12)], 24), turned(g.box((1.12, 0.36, 0.02), (0, 0, 0.24)), *aside)]
    return {'stone': stones, 'trough': [turned(trough(), *aside)], 'water': water}


THINGS = {'jar': jar, 'well': well}
STORY = {'clay': 'terracotta', 'stone': 'stone', 'trough': 'cream-deep', 'water': 'blue-deep'}


def in_storybook(kit, what, parent, at):
    for part, meshes in THINGS[what]().items():
        kit.mesh(f'{what}-{part}', g.moved(g.merge(*meshes), at), STORY[part], parent, smooth=part in ('clay', 'water'))


def realistic(what, folder, material):
    """The objects of a thing, in clay and in stone that is worn round. `material(name, spec)` makes a material."""
    from . import real_cloth as cloth
    from . import real_textures as paint

    looks = {
        'clay': lambda: paint.grain(folder, 'clay', (0.60, 0.42, 0.30), 72, 0.9, 'clay', 5, 26, 0.25),
        'stone': lambda: paint.grain(folder, 'well_stone', (0.60, 0.54, 0.44), 73, 0.95, 'stone', 38, 34, 1.6),
        'water': lambda: {'colour': [0.06, 0.08, 0.08], 'rough': 0.08, 'kind': 'water'},
    }
    out, ready = [], {}
    for part, meshes in THINGS[what]().items():
        look = 'stone' if part == 'trough' else part  # both of one material: Blender would call a second one well_stone.001
        if look not in ready:
            ready[look] = material('well_stone' if look == 'stone' else look, looks[look]())
        made = ready[look]
        if look == 'stone':
            obj = cloth.melt(f'{what}-{part}', meshes, 0.022, 2, made)
            p = cloth.points(obj)
            bumps = np.array([math.sin(9 * x + 3 * z) * math.sin(11 * y - 4 * z) + 0.5 * math.sin(31 * x + 17 * z) * math.sin(27 * y + 13 * z) for x, y, z in p])
            obj.data.vertices.foreach_set('co', (p * (1 + 0.006 * bumps[:, None])).ravel())
        else:
            obj = cloth.mesh_object(f'{what}-{part}', g.merge(*meshes), made)
        cloth.flat_uv(obj, 0.9 if look == 'stone' else 0.45)
        out.append(obj)
    return out
