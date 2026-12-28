"""The stage: metres right of and forward from the viewpoint, on the ground of the land. No bpy."""
import json
import math
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(HERE))), 'build', 'unreal', 'shepherds')


class Stage:
    """Turns stage coordinates into the journey's metres east and north, and back."""

    def __init__(self, folder=DATA):
        with open(os.path.join(folder, 'scene.json')) as f:
            info = json.load(f)
        self.scene = info['scene']
        self.x0, self.y0 = info['viewpoint_m']['x'], info['viewpoint_m']['y']
        self.heading = self.scene['staging']['viewpoint']['heading_deg']
        self.sin, self.cos = math.sin(math.radians(self.heading)), math.cos(math.radians(self.heading))

    def to_map(self, x, y):
        return self.x0 + x * self.cos + y * self.sin, self.y0 - x * self.sin + y * self.cos

    def to_stage(self, east, north):
        e, n = east - self.x0, north - self.y0
        return e * self.cos - n * self.sin, e * self.sin + n * self.cos


class Floor:
    """Heights of the finished ground around the stage, above the ground at the viewpoint. Written by shepherds.py."""

    def __init__(self, folder=DATA):
        with np.load(os.path.join(folder, 'floor.npz')) as f:
            self.h, self.gap, self.half = f['h'], float(f['gap']), float(f['half'])

    def __call__(self, x, y):
        n = len(self.h) - 1
        c = min(max((x + self.half) / self.gap, 0), n - 1e-6)
        r = min(max((y + self.half) / self.gap, 0), n - 1e-6)
        i, j = int(r), int(c)
        fr, fc = r - i, c - j
        h = self.h
        return float((h[i, j] * (1 - fc) + h[i, j + 1] * fc) * (1 - fr) + (h[i + 1, j] * (1 - fc) + h[i + 1, j + 1] * fc) * fr)
