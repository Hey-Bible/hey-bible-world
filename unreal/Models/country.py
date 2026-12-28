"""The whole land from Nazareth to Bethlehem, from `bun run unreal:journey`, and the staged ground around each village.

Metres east, north and up. Up is above sea level, and the map is flat: over 180 km the curve of the
earth would tip the far end by a degree and a half.
"""
import json
import os

import numpy as np

from land import stage_ground
from shapes import fbm, noise, smoothstep

HALF_M = 1200  # half the width of a village patch: a whole number of country cells
ROAD_HALF_M = 3.0
STORY_ROAD_HALF_M = 7.0
RIVER_BED_M = 32.0
RIVER_DEEP_M = 5.0
# Where two pieces of land meet, each runs on under the other for five cells, this many metres lower. Unreal
# simplifies an open edge far too early, which left trenches in the land when the pieces only touched.
TUCK_M = np.array([0, 1.5, 5, 12, 25, 45.0])


class Country:
    def __init__(self, folder):
        with open(os.path.join(folder, 'journey.json')) as f:
            self.info = json.load(f)
        i = self.info
        shape = i['rows'], i['cols']
        self.step, self.west, self.north = i['spacingM'], i['west'], i['north']
        self.h = np.fromfile(os.path.join(folder, 'heights.i16'), '<i2').reshape(shape) / i['steps_per_m']
        self.water = np.fromfile(os.path.join(folder, 'water.u8'), np.uint8).reshape(shape)
        for k in range(1, len(i['waters']) + 1):  # radar sees waves and noise on open water
            wet = self.water == k
            if wet.any():
                self.h[wet] = np.median(self.h[wet])
        self.x = self.west + np.arange(i['cols']) * self.step
        self.y = self.north - np.arange(i['rows']) * self.step
        self.roads = {r['id']: wander(resample(np.array(r['path'], float), 5.0)) for r in i['roads']}
        self.river = resample(np.array(i['river'], float), 10.0)
        self.river_h = self.cut_river()

    def cut_river(self):
        """Cuts a bed for the river into the land, and returns the height of the water along it.

        The radar heights are too coarse to hold the river, and water laid on top of them breaks into pieces.
        The water never runs uphill, and the bed is only as wide as the grid allows.
        """
        ground = self.on_mesh(self.river[:, 0], self.river[:, 1])
        down = ground if ground[0] >= ground[-1] else ground[::-1]
        level = np.minimum.accumulate(down)
        wide = np.ones(41) / 41
        level = np.minimum(level, np.convolve(np.pad(level, 20, mode='edge'), wide, 'valid')) - 1.0
        level = level if down is ground else level[::-1]
        bed = np.full(self.h.shape, np.inf)
        for (x, y), z in zip(self.river, level):
            i, j = round((self.north - y) / self.step), round((x - self.west) / self.step)
            rows, cols = slice(max(0, i - 2), i + 3), slice(max(0, j - 2), j + 3)
            near = np.hypot(self.x[cols][None, :] - x, self.y[rows][:, None] - y) < RIVER_BED_M
            bed[rows, cols] = np.where(near, np.minimum(bed[rows, cols], z - RIVER_DEEP_M), bed[rows, cols])
        self.h = np.minimum(self.h, bed)
        return level

    def cell(self, x, y):
        c = np.clip((np.asarray(x, float) - self.west) / self.step, 0, self.h.shape[1] - 1.0001)
        r = np.clip((self.north - np.asarray(y, float)) / self.step, 0, self.h.shape[0] - 1.0001)
        i, j = r.astype(int), c.astype(int)
        return i, j, r - i, c - j

    def on_mesh(self, x, y):
        """The height of the country mesh itself, whose cells are cut from north-west to south-east."""
        i, j, fr, fc = self.cell(x, y)
        a, b, c, d = self.h[i, j], self.h[i, j + 1], self.h[i + 1, j], self.h[i + 1, j + 1]
        return np.where(fr >= fc, a + fr * (c - a) + fc * (d - c), a + fc * (b - a) + fr * (d - b))

    def smooth(self, x, y):
        """A curved surface through the same heights (Catmull-Rom), so close land has no facets."""
        i, j, fr, fc = self.cell(x, y)
        rows = [np.clip(i + k, 0, self.h.shape[0] - 1) for k in (-1, 0, 1, 2)]
        cols = [np.clip(j + k, 0, self.h.shape[1] - 1) for k in (-1, 0, 1, 2)]
        wr, wc = _weights(fr), _weights(fc)
        return sum(wr[a] * wc[b] * self.h[rows[a], cols[b]] for a in range(4) for b in range(4))

    def slope(self, x, y, d=8.0):
        gx = (self.smooth(x + d, y) - self.smooth(x - d, y)) / (2 * d)
        gy = (self.smooth(x, y + d) - self.smooth(x, y - d)) / (2 * d)
        return np.hypot(gx, gy)


def _weights(t):
    return (-t**3 + 2 * t**2 - t) / 2, (3 * t**3 - 5 * t**2 + 2) / 2, (-3 * t**3 + 4 * t**2 + t) / 2, (t**3 - t**2) / 2


def dryness(x, y, h):
    """From 0, farmland, to 1, desert. Staging: rain comes from the west and north, so the low ground east of the ridge is bare."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    edge = 2500 * (fbm(x / 4000, y / 4000, 61, 3) - 0.5)
    return smoothstep(3500, 11000, x + edge) * smoothstep(88000, 38000, y + 4 * edge) * smoothstep(780, 420, np.asarray(h) + edge / 25)


def resample(path, gap):
    along = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(path, axis=0).T))])
    at = np.linspace(0, along[-1], max(2, round(along[-1] / gap) + 1))
    return np.stack([np.interp(at, along, path[:, 0]), np.interp(at, along, path[:, 1])], -1)


def wander(path):
    """Feet do not walk ruler-straight lines. Moves a path by a few metres, less than its width of doubt."""
    s = np.arange(len(path)) * 5.0
    fade = np.minimum(1, np.minimum(s, s[::-1]) / 60)[:, None]
    return path + fade * np.stack([noise(s / 55, 0 * s, 3) - 0.5, noise(s / 55, 0 * s, 4) - 0.5], -1) * 14


def distance_to_path(x, y, path, within=60.0):
    """Distance to a finely sampled path, for points in an array. Infinity where it is more than `within`."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    buckets = {}
    for k, key in enumerate(zip(*np.floor(path / within).astype(int).T)):
        buckets.setdefault(key, []).append(k)
    flat = np.stack([x.ravel(), y.ravel()], -1)
    keys = np.floor(flat / within).astype(int)
    best = np.full(len(flat), np.inf)
    # Only the squares next to the path hold points near it.
    wide = {(a + i, b + j) for a, b in buckets for i in (-1, 0, 1) for j in (-1, 0, 1)}
    order = np.lexsort((keys[:, 1], keys[:, 0]))
    ordered = keys[order]
    starts = np.flatnonzero(np.concatenate([[True], np.any(np.diff(ordered, axis=0) != 0, axis=1)]))
    for start, end in zip(starts, np.append(starts[1:], len(order))):
        a, b = ordered[start]
        if (a, b) not in wide:
            continue
        near = [k for i in (-1, 0, 1) for j in (-1, 0, 1) for k in buckets.get((a + i, b + j), ())]
        points = order[start:end]
        for part in np.array_split(points, len(points) // 20000 + 1):
            gaps = np.hypot(flat[part, None, 0] - path[None, near, 0], flat[part, None, 1] - path[None, near, 1])
            best[part] = gaps.min(1)
    best[best > within] = np.inf
    return best.reshape(x.shape)


class Patch:
    """The ground around one village, in fine detail in the middle. Its rim lies exactly on the country mesh."""

    def __init__(self, country, stop, tracks=()):
        self.country, self.stop = country, stop
        self.x0, self.y0 = (round(stop[k] / country.step) * country.step for k in ('x', 'y'))
        self.middle = stop['x'] + stop.get('off_m', (0, 0))[0], stop['y'] + stop.get('off_m', (0, 0))[1]
        lines = [*country.roads.values(), *(resample(np.array(t, float), 5.0) for t in tracks)]
        near = [p[(np.abs(p - [self.x0, self.y0]) < HALF_M + 100).all(1)] for p in lines]
        self.track = np.concatenate([resample(p, 1.0) if len(p) > 1 else p for p in near])

    def village(self, x, y):
        a, b = self.stop['size_m']
        r = np.hypot((x - self.middle[0]) / a, (y - self.middle[1]) / b)
        return 1 - smoothstep(0.7, 1.15, r + 0.25 * (fbm(x / 60, y / 60, 19, 2) - 0.5))

    def dry(self, x, y):
        """As `dryness`, but green where a spring waters the ground (`oasis_m` is how far it reaches)."""
        dry = dryness(x, y, self.country.on_mesh(x, y))
        if 'oasis_m' not in self.stop:
            return dry
        r = np.hypot(x - self.middle[0], y - self.middle[1]) + 260 * (fbm(x / 210, y / 210, 23, 3) - 0.5)
        return dry * smoothstep(self.stop['oasis_m'] * 0.8, self.stop['oasis_m'], r)

    def on_track(self, x, y):
        if len(self.track) == 0:
            return np.full(np.shape(x), np.inf)
        return distance_to_path(x, y, self.track)

    def ground(self, x, y):
        """Heights, and masks from 0 to 1: terrace wall, track, village."""
        reach = np.maximum(np.abs(x - self.x0), np.abs(y - self.y0))
        rim = smoothstep(HALF_M - 260, HALF_M - 20, reach)
        away = self.on_track(x, y)
        track = 1 - smoothstep(ROAD_HALF_M * 0.5, ROAD_HALF_M, away)
        village = self.village(x, y)
        close = 1 - smoothstep(450, 800, np.hypot(x - self.x0, y - self.y0))
        dry = self.dry(x, y)
        h, wall = stage_ground(x, y, self.country.smooth(x, y), self.country.slope(x, y), track, village, close * (1 - dry), close)
        # The mask is above a half on the real track, and between a quarter and a half on the wider one that is drawn in storybook.
        track = 0.5 * track + 0.5 * (1 - smoothstep(STORY_ROAD_HALF_M * 0.7, STORY_ROAD_HALF_M * 1.2, away))
        tuck = np.interp((reach - HALF_M) / self.country.step, np.arange(len(TUCK_M)), TUCK_M)
        return h * (1 - rim) + self.country.on_mesh(x, y) * rim - tuck, wall, track, village
