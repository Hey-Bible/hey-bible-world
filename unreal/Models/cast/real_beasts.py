"""The donkey and the ox in the stable. They move as the sheep do: only the neck, the head and the flanks.

A beast stands at the origin and faces -y, like a sheep.
"""
import bpy
import numpy as np

from . import geometry as g
from . import real_cloth as cloth
from . import real_textures as paint
from .real_sheep import Flock, Sheep, leaning


class Beast(Sheep):
    """`COAT` and `DARK` are materials; the other shapes are lists of solids that are melted together."""

    def __init__(self, placement, *rest):
        super().__init__({**placement, 'pose': 'standing'}, *rest)  # a beast only stands: CALM has no other pose

    def _parts(self, materials):
        body = cloth.melt(f'body-{self.index}', self.body(), 0.026, 5, materials[self.COAT])
        head = cloth.melt(f'skull-{self.index}', self.head(), 0.0135, 3, materials[self.COAT])
        parts = [(body, *self._bend(cloth.points(body)))]
        fixed = [(head, 1.0)]
        for name, solids in self.on_head().items():
            fixed.append((cloth.mesh_object(f'{name}-{self.index}', g.merge(*solids), materials[name]), 1.0))
        fixed.append((cloth.mesh_object(f'hooves-{self.index}', g.merge(*self.low_parts()), materials[self.DARK]), 0.0))
        for obj, _ in [(body, 0), *fixed]:
            cloth.flat_uv(obj, 0.4)
        parts += [(obj, np.full(len(obj.data.vertices), share), np.full(len(obj.data.vertices), share)) for obj, share in fixed]
        for solids in self.mane():
            obj = cloth.melt(f'mane-{self.index}', solids, 0.012, 2, materials[self.DARK])
            cloth.flat_uv(obj, 0.2)
            parts.append((obj, *self._bend(cloth.points(obj))))
        return parts

    def legs(self, front, back, thick, top):
        """Solids for four legs. `front` and `back` are where they stand, forward and to the side."""
        out = []
        for side in (-1, 1):
            step = 0.03 * side
            y, x = front
            out.append(g.tube([(side * x, y, top, thick * 1.9), (side * x, y - 0.01, top * 0.62, thick * 1.15), (side * x, y - step, top * 0.50, thick * 1.05), (side * x, y - step, top * 0.26, thick * 0.68), (side * x, y - step, 0.09, thick * 0.85), (side * x, y - 0.02 - step, 0.05, thick * 0.9)], 16))
            y, x = back
            out.append(g.tube([(side * x, y - 0.03, top * 1.02, thick * 2.5), (side * x, y - 0.02, top * 0.74, thick * 1.6), (side * x, y + 0.055, top * 0.54, thick * 0.95), (side * x, y + 0.045 + step, top * 0.30, thick * 0.70), (side * x, y + 0.02 + step, 0.09, thick * 0.85), (side * x, y + step, 0.05, thick * 0.9)], 16))
        self.feet = [(side * front[1], front[0] - 0.02 - 0.03 * side) for side in (-1, 1)] + [(side * back[1], back[0] + 0.03 * side) for side in (-1, 1)]
        self.thick = thick
        return out

    def low_parts(self):
        """Hooves, and the tail with its tuft."""
        hooves = [g.tube([(x, y - 0.012, 0.0, self.thick * 1.15), (x, y, 0.065, self.thick * 0.98)], 16) for x, y in self.feet]
        y, z = self.TAIL
        tail = g.tube([(0, y, z, 0.026), (0, y + 0.07, z - 0.16, 0.018), (0, y + 0.06, z - 0.42, 0.015), (0, y + 0.05, z - 0.52, 0.032), (0, y + 0.05, z - 0.74, 0.010)], 12)
        return [*hooves, tail]


class Donkey(Beast):
    COAT, DARK = 'donkey', 'donkey_dark'
    NECK, POLL, TAIL = np.array((0.0, -0.44, 0.92)), np.array((0.0, -0.76, 1.24)), (0.62, 0.98)
    CALM = {'standing': (22, 10)}

    def body(self):
        return [g.ellipsoid((0, 0.05, 0.80), (0.225, 0.56, 0.215), 30, 20), g.ellipsoid((0, -0.32, 0.80), (0.180, 0.24, 0.235), 24, 16), g.ellipsoid((0, 0.42, 0.83), (0.205, 0.24, 0.205), 24, 16),
                g.tube([(0, -0.34, 0.86, 0.175), (0, -0.52, 0.98, 0.130), (0, -0.66, 1.12, 0.100), (0, -0.75, 1.22, 0.082)], 22), *self.legs((-0.36, 0.105), (0.46, 0.115), 0.042, 0.66)]

    def head(self):
        solids = [g.ellipsoid((0, -0.80, 1.235), (0.082, 0.125, 0.098), 24, 16), g.tube([(0, -0.78, 1.235, 0.084), (0, -0.92, 1.14, 0.070), (0, -1.04, 1.05, 0.054), (0, -1.10, 1.005, 0.056), (0, -1.135, 0.985, 0.036)], 20),
                  g.tube([(0, -0.79, 1.15, 0.074), (0, -0.92, 1.085, 0.050), (0, -1.07, 0.99, 0.036)], 16)]
        for side in (-1, 1):
            solids += [leaning((0.030, 0.016, 0.135), (side * 0.082, -0.735, 1.425), side * 16, 'Y'), g.ellipsoid((side * 0.063, -0.862, 1.225), (0.020, 0.032, 0.020), 12, 8)]
        return solids

    def on_head(self):
        pale = [g.ellipsoid((0, -1.095, 0.998), (0.057, 0.058, 0.054), 22, 14)]
        eyes = [g.ellipsoid((side * 0.0765, -0.866, 1.222), (0.0125, 0.0185, 0.0165), 14, 10) for side in (-1, 1)]
        holes = [g.ellipsoid((side * 0.030, -1.145, 1.012), (0.010, 0.008, 0.015), 10, 8) for side in (-1, 1)]
        return {'donkey_pale': pale, 'beast_eye': [*eyes, *holes]}

    def mane(self):
        return [[g.tube([(0, -0.36, 1.035, 0.020), (0, -0.52, 1.115, 0.036), (0, -0.66, 1.215, 0.038), (0, -0.755, 1.325, 0.034), (0, -0.83, 1.335, 0.020)], 12)]]


class Ox(Beast):
    COAT, DARK = 'ox', 'ox_dark'
    NECK, POLL, TAIL = np.array((0.0, -0.58, 1.02)), np.array((0.0, -0.98, 1.16)), (0.86, 1.18)
    CALM = {'standing': (14, 12)}

    def body(self):
        return [g.ellipsoid((0, 0.05, 0.94), (0.310, 0.74, 0.290), 32, 20), g.ellipsoid((0, -0.44, 0.97), (0.255, 0.32, 0.330), 26, 18), g.ellipsoid((0, 0.56, 1.00), (0.275, 0.32, 0.270), 26, 18),
                g.ellipsoid((0, -0.46, 1.25), (0.10, 0.20, 0.10), 18, 12), g.tube([(0, -0.46, 1.02, 0.245), (0, -0.72, 1.07, 0.195), (0, -0.96, 1.13, 0.135)], 24),
                g.tube([(0, -0.52, 0.78, 0.09), (0, -0.74, 0.84, 0.065), (0, -0.94, 0.98, 0.05)], 14), *self.legs((-0.46, 0.155), (0.62, 0.165), 0.058, 0.74)]

    def head(self):
        solids = [g.ellipsoid((0, -1.02, 1.165), (0.125, 0.140, 0.125), 24, 16), g.tube([(0, -1.00, 1.165, 0.122), (0, -1.16, 1.06, 0.096), (0, -1.29, 0.955, 0.076), (0, -1.355, 0.905, 0.074), (0, -1.40, 0.88, 0.046)], 22),
                  g.tube([(0, -1.02, 1.06, 0.095), (0, -1.18, 0.975, 0.066), (0, -1.33, 0.875, 0.048)], 16)]
        for side in (-1, 1):
            solids += [leaning((0.105, 0.018, 0.046), (side * 0.205, -0.965, 1.185), side * 14, 'Y'), g.ellipsoid((side * 0.100, -1.105, 1.135), (0.026, 0.038, 0.026), 12, 8)]
        return solids

    def on_head(self):
        horns = [g.tube([(side * 0.07, -0.975, 1.275, 0.034), (side * 0.17, -0.985, 1.315, 0.030), (side * 0.25, -1.02, 1.385, 0.021), (side * 0.255, -1.05, 1.47, 0.006)], 16) for side in (-1, 1)]
        nose = [g.ellipsoid((0, -1.362, 0.915), (0.071, 0.060, 0.052), 22, 14)]
        eyes = [g.ellipsoid((side * 0.1185, -1.111, 1.132), (0.0145, 0.022, 0.0195), 14, 10) for side in (-1, 1)]
        holes = [g.ellipsoid((side * 0.036, -1.418, 0.925), (0.012, 0.008, 0.014), 10, 8) for side in (-1, 1)]
        return {'horn': horns, 'ox_dark': nose, 'beast_eye': [*eyes, *holes]}

    def mane(self):
        return [[g.ellipsoid((0, -1.03, 1.285), (0.055, 0.075, 0.032), 14, 10)]]


KINDS = {'donkey': Donkey, 'ox': Ox}


class Herd(Flock):
    """All the donkeys and oxen of a scene."""

    def __init__(self, props, light_at, floor, folder):
        hair = {'rough': 0.9, 'kind': 'wool', 'across': 160, 'along': 60, 'strength': 0.5}
        self.materials = {
            'donkey': paint.grain(folder, 'donkey', (0.36, 0.32, 0.28), 90, **hair), 'donkey_dark': paint.grain(folder, 'donkey_dark', (0.09, 0.075, 0.065), 91, **hair),
            'donkey_pale': paint.grain(folder, 'donkey_pale', (0.62, 0.57, 0.50), 92, **hair), 'ox': paint.grain(folder, 'ox', (0.36, 0.25, 0.17), 93, **hair),
            'ox_dark': paint.grain(folder, 'ox_dark', (0.13, 0.08, 0.055), 94, **hair), 'horn': {'colour': [0.52, 0.45, 0.33], 'rough': 0.45, 'kind': 'horn'},
            'beast_eye': {'colour': [0.012, 0.007, 0.004], 'rough': 0.1, 'kind': 'eye'},
        }
        made = {name: bpy.data.materials.new(name) for name in self.materials}
        places = [(KINDS[prop['kind']], place) for prop in props for place in prop['placements']]
        self.flock = [kind(place, index, light_at, floor, made) for index, (kind, place) in enumerate(places)]
