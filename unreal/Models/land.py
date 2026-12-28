"""The land around Bethlehem: measured heights, plus staging that is ours (terraces, a track, small bumps).

The staging moves the ground by at most about a metre, far less than the error of the SRTM heights.
It is a guess at how a farmed Judean hillside looks, not a claim about this one.
"""
import json
import os

import numpy as np

from shapes import fbm, noise, smoothstep

EARTH_RADIUS_M = 6371000
REFRACTION = 0.87  # light bends a little with the curve of the earth
TERRACE_M = 2.6

# A track up from the valley to the village, as (east, north) metres from the cited location.
TRACK = [(-420, -640), (-352, -520), (-300, -430), (-232, -372), (-190, -300), (-172, -232), (-128, -170), (-70, -120), (-20, -84), (45, -72), (120, -78)]


class HeightMap:
    def __init__(self, folder):
        with open(os.path.join(folder, 'area.json')) as f:
            info = json.load(f)
        n = info['samples']
        raw = np.fromfile(os.path.join(folder, info['file']), '<u2').reshape(n, n)
        self.base = info['base_elevation_m']
        self.metres = (raw.astype(float) - 32768) / info['steps_per_m'] + self.base
        self.step, self.half, self.n = info['spacing_m'], (n - 1) * info['spacing_m'] / 2, n

    def at(self, x, y):
        """Elevation at (east, north) metres from the centre."""
        c = np.clip((np.asarray(x, float) + self.half) / self.step, 0, self.n - 1.001)
        r = np.clip((self.half - np.asarray(y, float)) / self.step, 0, self.n - 1.001)
        i, j = r.astype(int), c.astype(int)
        fr, fc = r - i, c - j
        m = self.metres
        return (m[i, j] * (1 - fc) + m[i, j + 1] * fc) * (1 - fr) + (m[i + 1, j] * (1 - fc) + m[i + 1, j + 1] * fc) * fr


def distance_to_track(x, y):
    x, y = np.asarray(x, float), np.asarray(y, float)
    best = np.full(np.broadcast(x, y).shape, np.inf)
    wander = 5 * (noise(x / 24, y / 24, 91) - 0.5)
    for (ax, ay), (bx, by) in zip(TRACK, TRACK[1:]):
        dx, dy = bx - ax, by - ay
        t = np.clip(((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy), 0, 1)
        best = np.minimum(best, np.hypot(x - ax - t * dx, y - ay - t * dy))
    return np.abs(best + wander)


def stage_ground(x, y, h, slope, track, village, terraced, rough):
    """Adds terraces, small bumps and a worn track to measured heights. The last four are masks from 0 to 1.

    Returns the new heights and a mask of the terrace walls.
    """
    farmed = smoothstep(0.46, 0.56, fbm(x / 95, y / 95, 7, 3) + 0.03) * smoothstep(0.30, 0.42, fbm(x / 21, y / 21, 15, 2))
    amount = farmed * smoothstep(0.07, 0.13, slope) * (1 - smoothstep(0.42, 0.6, slope))
    amount = amount * terraced * (1 - smoothstep(0.15, 0.6, village)) * (1 - track)
    t = h / TERRACE_M + 1.5 * (fbm(x / 75, y / 75, 21, 3) - 0.5)
    part = t - np.floor(t)
    rise = smoothstep(0.86, 0.985, part)
    h = h + amount * TERRACE_M * (0.12 * part + 0.88 * rise - part)
    bumps = (fbm(x / 9, y / 9, 3) - 0.5) * 0.7 + (fbm(x / 1.7, y / 1.7, 5, 3) - 0.5) * 0.16
    h = h + bumps * rough * (1 - 0.75 * np.maximum(track, village)) - 0.18 * track
    return h, amount * smoothstep(0.80, 0.92, part)


class Land:
    def __init__(self, near_folder, wide_folder, village=lambda x, y: 0.0):
        self.near, self.wide, self.village = HeightMap(near_folder), HeightMap(wide_folder), village
        self.base = self.near.base

    def measured(self, x, y):
        """Measured height above the base elevation, before staging."""
        far = smoothstep(0.8, 0.97, np.maximum(np.abs(x), np.abs(y)) / self.near.half)
        return self.near.at(x, y) * (1 - far) + self.wide.at(x, y) * far - self.base

    def slope(self, x, y, d=8.0):
        gx = (self.measured(x + d, y) - self.measured(x - d, y)) / (2 * d)
        gy = (self.measured(x, y + d) - self.measured(x, y - d)) / (2 * d)
        return np.hypot(gx, gy)

    def staged(self, x, y):
        """Returns the height above the base, and masks from 0 to 1: terrace wall, track, village."""
        x, y = np.asarray(x, float), np.asarray(y, float)
        r = np.hypot(x, y)
        h = self.measured(x, y)
        track = 1 - smoothstep(0.5, 2.6, distance_to_track(x, y))
        village = np.broadcast_to(self.village(x, y), h.shape)
        h, wall = stage_ground(x, y, h, self.slope(x, y), track, village, 1 - smoothstep(900, 1500, r), 1 - smoothstep(1200, 2500, r))
        return h - r * r / (2 * EARTH_RADIUS_M) * REFRACTION, wall, track, village
