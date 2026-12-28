"""The flock: Awassi sheep, the fat-tailed breed of the region, with white wool and brown faces.

A sheep stands at the origin and faces -y. Only its neck, head and flanks move, so every frame is worked out from the points.
"""
import math

import bpy
import numpy as np
from mathutils import Matrix, noise

from . import geometry as g
from . import real_cloth as cloth
from . import real_textures as paint
from .real_bake import Take
from .timeline import bearing, moment, turn

SIZES = (1.0, 1.04, 0.95, 1.0, 1.02, 0.92, 0.98, 1.03)


def leaning(radii, center, degrees, axis):
    """An ellipsoid, tilted."""
    spin = Matrix.Rotation(math.radians(degrees), 3, axis)
    verts, faces = g.ellipsoid((0, 0, 0), radii, 18, 12)
    return [tuple(np.array(spin @ Matrix.Identity(3)) @ np.array(v) + np.array(center)) for v in verts], faces


def smooth(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


def spun(at, pivot, down, side, share):
    """Turns points about a pivot: down by some degrees and to the side by some, each by its own share."""
    a, b = np.radians(down) * share, np.radians(side) * share
    p = at - pivot
    y, z = p[:, 1] * np.cos(a) - p[:, 2] * np.sin(a), p[:, 1] * np.sin(a) + p[:, 2] * np.cos(a)
    x, y = p[:, 0] * np.cos(b) - y * np.sin(b), p[:, 0] * np.sin(b) + y * np.cos(b)
    return np.stack([x, y, z], -1) + pivot


class Sheep:
    NECK, POLL = np.array((0.0, -0.33, 0.62)), np.array((0.0, -0.52, 0.86))  # where the neck and the head turn
    DROP = 0.37  # how much lower the body is when it lies
    CALM = {'grazing': (112, -62), 'lying': (6, 4), 'standing': (14, 6)}  # degrees down at the neck and at the head

    def __init__(self, placement, index, light_at, floor, materials):
        self.pose, self.index = placement.get('pose', 'standing'), index
        self.phase = index * 1.7
        facing = placement.get('facing_deg', 0)
        look = turn(0, bearing(placement['at'], light_at) - facing, 1)
        self.look = -min(max(look, -80), 80)
        self.size = placement.get('scale', 1) * SIZES[index % len(SIZES)]
        x, y = placement['at']
        a = math.pi - math.radians(facing)
        self.spin = np.array(((math.cos(a), -math.sin(a), 0), (math.sin(a), math.cos(a), 0), (0, 0, 1)))
        self.at, self.floor = np.array((x, y, 0)), floor
        self.low = self.DROP if self.pose == 'lying' else 0.0
        self.parts = self._parts(materials)
        self.takes = [Take(obj) for obj, _, _ in self.parts]
        for take, (obj, _, _) in zip(self.takes, self.parts):
            take.shape = take._shape(obj.data)

    def _parts(self, materials):
        """Objects, each with how far every point turns with the neck and with the head."""
        return [self._wool(materials['fleece']), self._head(materials['sheep_face']), self._legs(materials['sheep_face']), self._eyes(materials['sheep_eye'])]

    def _wool(self, material):
        low = self.low
        wide = 1.12 if low else 1.0
        solids = [
            g.ellipsoid((0, 0.02, 0.60 - low), (0.205 * wide, 0.46, 0.215), 30, 20),
            g.ellipsoid((0, -0.24, 0.585 - low), (0.180 * wide, 0.225, 0.225), 26, 18),
            g.ellipsoid((0, 0.28, 0.60 - low), (0.205 * wide, 0.235, 0.215), 26, 18),
            g.tube([(0, -0.22, 0.60 - low, 0.17), (0, -0.36, 0.69 - low, 0.135), (0, -0.46, 0.79 - low, 0.100), (0, -0.505, 0.865 - low, 0.078)], 20),
            leaning((0.105, 0.065, 0.165), (0, 0.505, 0.50 - low * 0.72), 8, 'X'),  # the fat tail
        ]
        for side in (-1, 1):
            if low:
                solids += [leaning((0.095, 0.20, 0.12), (side * 0.15, 0.25, 0.15), -8, 'X'), leaning((0.075, 0.14, 0.09), (side * 0.13, -0.27, 0.14), 10, 'X')]
                continue
            solids += [g.tube([(side * 0.10, 0.27, 0.56, 0.125), (side * 0.115, 0.29, 0.42, 0.085), (side * 0.112, 0.325, 0.33, 0.048)], 14),
                       g.tube([(side * 0.09, -0.25, 0.52, 0.10), (side * 0.10, -0.265, 0.40, 0.068), (side * 0.10, -0.268, 0.31, 0.043)], 14)]
        obj = cloth.melt(f'fleece-{self.index}', solids, 0.028, 4, material)
        p = cloth.points(obj)
        normal = np.empty(p.size)
        obj.data.vertices.foreach_get('normal', normal)
        normal = normal.reshape(-1, 3)
        rise = np.array([0.013 * (0.6 - abs(noise.noise((v * 13 + self.index * 7).tolist()))) * 2 + 0.007 * noise.noise((v * 34).tolist()) + 0.012 * noise.noise((v * 4 + self.index).tolist()) for v in p])
        p = p + normal * rise[:, None]
        obj.data.vertices.foreach_set('co', p.ravel())
        cloth.flat_uv(obj, 0.45)
        return obj, *self._bend(p + np.array((0, 0, low)))

    def _bend(self, p):
        """How far points of the body and the neck turn with the neck and with the head."""
        axis = self.POLL - self.NECK
        t = (p - self.NECK) @ axis / (axis @ axis)
        neck = smooth((t + 0.35) / 1.15) * smooth((self.NECK[1] + 0.17 - p[:, 1]) / 0.14)
        return neck, smooth((t - 0.72) / 0.35) * neck

    def _head(self, material):
        solids = [
            g.ellipsoid((0, -0.565, 0.905), (0.066, 0.092, 0.078), 22, 16),
            g.tube([(0, -0.56, 0.90, 0.066), (0, -0.64, 0.868, 0.056), (0, -0.715, 0.825, 0.043), (0, -0.765, 0.795, 0.036), (0, -0.785, 0.782, 0.024)], 18),
            g.tube([(0, -0.55, 0.85, 0.052), (0, -0.65, 0.822, 0.038), (0, -0.745, 0.777, 0.026)], 14),
            g.tube([(0, -0.47, 0.82, 0.068), (0, -0.55, 0.89, 0.062)], 14),
        ]
        for side in (-1, 1):
            solids += [leaning((0.032, 0.013, 0.092), (side * 0.112, -0.53, 0.872), -side * 48, 'Y'), g.ellipsoid((side * 0.050, -0.605, 0.912), (0.018, 0.028, 0.018), 12, 8)]
        obj = cloth.melt(f'head-{self.index}', solids, 0.0125, 3, material)
        self._lower(obj)
        cloth.flat_uv(obj, 0.3)
        n = len(obj.data.vertices)
        return obj, np.ones(n), np.ones(n)

    def _lower(self, obj):
        p = cloth.points(obj)
        p[:, 2] -= self.low
        obj.data.vertices.foreach_set('co', p.ravel())

    def _eyes(self, material):
        parts = [g.ellipsoid((side * 0.0625, -0.608, 0.908), (0.0105, 0.0145, 0.0135), 12, 8) for side in (-1, 1)]
        obj = cloth.mesh_object(f'eyes-{self.index}', g.merge(*parts), material)
        self._lower(obj)
        n = len(obj.data.vertices)
        return obj, np.ones(n), np.ones(n)

    def _legs(self, material):
        parts = []
        for side in (-1, 1):
            if self.low:  # folded under the body, with the hooves showing
                parts += [g.tube([(side * 0.14, -0.38, 0.10, 0.034), (side * 0.13, -0.45, 0.045, 0.030), (side * 0.12, -0.36, 0.028, 0.021), (side * 0.11, -0.25, 0.028, 0.024)], 12),
                          g.tube([(side * 0.20, 0.20, 0.09, 0.035), (side * 0.215, 0.10, 0.032, 0.024), (side * 0.21, -0.02, 0.028, 0.020), (side * 0.20, -0.09, 0.026, 0.026)], 12)]
                continue
            step = 0.03 * side * (1 if self.index % 2 else -1)
            parts += [g.tube([(side * 0.112, 0.31, 0.42, 0.050), (side * 0.112, 0.345, 0.31, 0.028), (side * 0.110, 0.325 + step, 0.16, 0.0195), (side * 0.110, 0.312 + step, 0.065, 0.024), (side * 0.110, 0.300 + step, 0.0, 0.031)], 12),
                      g.tube([(side * 0.10, -0.265, 0.40, 0.045), (side * 0.10, -0.268 - step, 0.27, 0.030), (side * 0.10, -0.262 - step, 0.15, 0.019), (side * 0.10, -0.270 - step, 0.06, 0.024), (side * 0.10, -0.282 - step, 0.0, 0.031)], 12)]
        obj = cloth.mesh_object(f'legs-{self.index}', g.merge(*parts), material)
        cloth.flat_uv(obj, 0.3)
        n = len(obj.data.vertices)
        return obj, np.zeros(n), np.zeros(n)

    def update(self, m):
        breath, sway = math.sin(1.9 * m.time + self.phase), math.sin(0.5 * m.time + self.phase)
        awe = min(max(m.awe * 1.25 - 0.05 * (self.index % 5), 0), 1)  # they do not all look up at the same moment
        down, nod = self.CALM[self.pose]
        nibble = 5 * math.sin(2.6 * m.time + self.phase) if self.pose == 'grazing' else 1.5 * breath
        down, nod = down * (1 - awe) - 4 * awe, (nod + nibble) * (1 - awe) - 8 * awe
        side = (1 - awe) * 14 * sway + awe * self.look
        low = np.array((0, 0, self.low))
        for take, (_, neck, head) in zip(self.takes, self.parts):
            p = self.rest(take)
            swell = 1 + 0.013 * breath * np.clip(1 - np.abs(p[:, 1]) / 0.4, 0, 1) * (1 - neck)
            p = p * np.stack([swell, np.ones(len(p)), np.ones(len(p))], -1)
            p = spun(p, self.POLL - low, nod, side * 0.5, head)
            p = spun(p, self.NECK - low, down, side * 0.5, neck)
            p = p * self.size @ self.spin.T + self.at
            ground = np.array([self.floor(x, y) for x, y in self.marks(p)])
            p[:, 2] += self.plane(p, ground)
            take.frames.append(p.astype(np.float32))

    def rest(self, take):
        if not hasattr(take, 'rest'):
            take.rest = cloth.points(take.obj)
        return take.rest

    def marks(self, p):
        """Three places under the sheep that tell how the ground slopes."""
        return self.at[:2] + np.array(((0, 0), (0.3, 0), (0, 0.3)))

    def plane(self, p, h):
        return h[0] + (p[:, 0] - self.at[0]) * (h[1] - h[0]) / 0.3 + (p[:, 1] - self.at[1]) * (h[2] - h[0]) / 0.3 - 0.008


class Flock:
    def __init__(self, prop, light_at, floor, folder):
        self.materials = {
            'fleece': paint.fleece(folder, 'fleece', (0.86, 0.79, 0.67)),
            'fleece_b': paint.fleece(folder, 'fleece_b', (0.52, 0.37, 0.26), seed=15),
            'sheep_face': {**paint.grain(folder, 'sheep_face', (0.33, 0.20, 0.125), 80, 0.9, 'wool', 110, 40, 0.4)},
            'sheep_eye': {'colour': [0.012, 0.007, 0.004], 'rough': 0.1, 'kind': 'eye'},
        }
        made = {name: bpy.data.materials.new(name) for name in self.materials}
        self.flock = []
        for index, placement in enumerate(prop['placements']):
            fleece = made['fleece_b' if index == 1 else 'fleece']
            self.flock.append(Sheep(placement, index, light_at, floor, {**made, 'fleece': fleece}))

    def record(self, scene, total):
        for frame in range(total):
            m = moment(scene, frame)
            for sheep in self.flock:
                sheep.update(m)
        return [take for sheep in self.flock for take in sheep.takes]
