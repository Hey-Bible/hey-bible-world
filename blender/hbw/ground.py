"""The ground of the stage: real elevations, turned to the stage's heading. No bpy."""

import math


def _hash(ix, iy):
    n = (ix * 374761393 + iy * 668265263) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFF) / 0xFFFF


def noise(x, y):
    """Smooth noise from 0 to 1 with a feature size of 1. The same input always gives the same value."""
    ix, iy = math.floor(x), math.floor(y)
    fx, fy = x - ix, y - iy
    fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    top = _hash(ix, iy) * (1 - fx) + _hash(ix + 1, iy) * fx
    bottom = _hash(ix, iy + 1) * (1 - fx) + _hash(ix + 1, iy + 1) * fx
    return top * (1 - fy) + bottom * fy


def _cubic(a, b, c, d, t):
    return b + 0.5 * t * (c - a + t * (2 * a - 5 * b + 4 * c - d + t * (3 * (b - c) + d - a)))


class Ground:
    """Heights on the stage, in metres above the ground at the viewpoint.

    x points right and y along the heading. The elevation data has a cell about every 60 m; between
    cells the surface is a smooth curve, and close to the stage small invented bumps are added so
    that the land does not look like a sheet of glass.
    """

    BUMP_M = 0.1
    BUMP_FADE_M = (25.0, 220.0)

    def __init__(self, patch, heading_deg, bumps=True):
        self.w, self.h = patch["width"], patch["height"]
        self.cell = patch["cell_m"]
        self.origin = patch["origin"]
        self.data = patch["elevation_m"]
        if len(self.data) != self.w * self.h:
            raise ValueError("The terrain patch does not hold width x height elevations.")
        a = math.radians(heading_deg)
        self.sin, self.cos = math.sin(a), math.cos(a)
        self.bumps = bumps
        self.base = self._elevation(0.0, 0.0)
        self.offset = 0.0
        self.offset = self(0.0, 0.0)

    def to_stage(self, east, north):
        return east * self.cos - north * self.sin, east * self.sin + north * self.cos

    def to_map(self, x, y):
        return x * self.cos + y * self.sin, -x * self.sin + y * self.cos

    def _at(self, i, j):
        return self.data[min(max(j, 0), self.h - 1) * self.w + min(max(i, 0), self.w - 1)]

    def _elevation(self, east, north):
        px = min(max(self.origin["x"] + east / self.cell["x"], 0), self.w - 1)
        py = min(max(self.origin["y"] - north / self.cell["y"], 0), self.h - 1)
        i, j = math.floor(px), math.floor(py)
        fx, fy = px - i, py - j
        rows = [_cubic(*(self._at(i + k, j + m) for k in (-1, 0, 1, 2)), fx) for m in (-1, 0, 1, 2)]
        return _cubic(*rows, fy)

    def __call__(self, x, y):
        z = self._elevation(*self.to_map(x, y)) - self.base - self.offset
        if self.bumps:
            near, far = self.BUMP_FADE_M
            fade = 1 - min(max((math.hypot(x, y) - near) / (far - near), 0), 1)
            z += fade * self.BUMP_M * (2 * noise(x / 4.5, y / 4.5) + 0.5 * noise(x / 1.6 + 40, y / 1.6) - 1.25)
        return z


def polar_grid(ground, rings=150, spokes=288, inner=0.4, outer=11_000.0):
    """A ground mesh centred on the stage whose cells grow with distance: fine at the actors' feet,
    coarse at the horizon. Faces point up."""
    verts = [(0.0, 0.0, ground(0, 0))]
    for j in range(rings):
        # Even spacing over the stage, then geometric growth to the horizon.
        t = j / (rings - 1)
        r = inner + 28 * t + (outer - inner - 28) * (math.exp(9 * t) - 1 - 9 * t) / (math.exp(9) - 10)
        for i in range(spokes):
            a = math.tau * i / spokes
            x, y = r * math.cos(a), r * math.sin(a)
            verts.append((x, y, ground(x, y)))
    faces = [(0, 1 + i, 1 + (i + 1) % spokes) for i in range(spokes)]
    for j in range(rings - 1):
        for i in range(spokes):
            k = (i + 1) % spokes
            a, b = 1 + j * spokes, 1 + (j + 1) * spokes
            faces.append((a + i, b + i, b + k, a + k))
    return verts, faces
