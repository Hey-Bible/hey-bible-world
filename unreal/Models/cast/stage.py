"""The stage: metres right of and forward from the viewpoint, on the ground of the land. No bpy."""
import json
import math
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
BUILD = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(HERE))), 'build', 'unreal')

MANGER_TOP_M = 0.50  # where the straw in the manger of stable.py is


class Stage:
    """Turns stage coordinates into the journey's metres east and north, and back."""

    def __init__(self, name):
        """`name` is the scene's folder in build/unreal, or the path of another folder."""
        self.folder = os.path.join(BUILD, name)
        try:
            with open(os.path.join(self.folder, 'scene.json')) as f:
                info = json.load(f)
        except FileNotFoundError:
            raise SystemExit(f'Unknown scene {name!r}: no {self.folder}/scene.json. Build it with bun run unreal:scene <story>/{name}, '
                             'and name the scene first: -- shepherds, -- birth, -- magi, -- presentation, -- teachers, -- annunciation, -- visitation, -- naming or -- incense.') from None
        self.scene = info['scene']
        self.x0, self.y0 = info['viewpoint_m']['x'], info['viewpoint_m']['y']
        self.heading = self.scene['staging']['viewpoint']['heading_deg']
        self.sin, self.cos = math.sin(math.radians(self.heading)), math.cos(math.radians(self.heading))

    def focus(self):
        """What the people of the scene turn to: the light, or a child on a lap or in somebody's arms, or the boy among the teachers, or Mary before the angel or Elizabeth, or the child who gets his name, or Zechariah at the altar of incense, or else the first of the props to be a manger."""
        light = next((tuple(c['at']) for c in self.scene['cast'] if c['depict'] == 'light'), None)
        child = next((tuple(m['at']) for m in self.figures() if m.get('pose') in ('on-lap', 'in-arms', 'asking', 'hearing', 'visiting', 'cradled', 'burning-incense')), None)
        return light or child or next(tuple(p['placements'][0]['at']) for p in self.scene['props'] if p['kind'] == 'manger')

    def figures(self):
        return [m for c in self.scene['cast'] if c['depict'] == 'figures' for m in c['members']]

    def to_map(self, x, y):
        return self.x0 + x * self.cos + y * self.sin, self.y0 - x * self.sin + y * self.cos

    def to_stage(self, east, north):
        e, n = east - self.x0, north - self.y0
        return e * self.cos - n * self.sin, e * self.sin + n * self.cos


class Floor:
    """Heights of the finished ground around the stage, above the ground at the viewpoint. Written by field.py."""

    def __init__(self, folder):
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
