"""Builds the ground, the props and the shots of the shepherds' field (Luke 2:8-14).

    <Blender's own python3> unreal/Models/shepherds.py [ground layout shots]

Needs numpy only. Reads build/unreal/shepherds/scene.json (from `bun run unreal:scene nativity/shepherds`)
and build/unreal/journey, and writes to build/unreal/shepherds. The people and animals are made by
cast_story.py and cast_real.py.
"""
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from cast.stage import DATA, Floor, Stage  # noqa: E402
from cast.timeline import FPS, frames_of, moment, starts  # noqa: E402
from country import HALF_M, TUCK_M, Country, Patch  # noqa: E402
from journey import DATA as JOURNEY, Items, pair, slug, up  # noqa: E402
from land import TRACK  # noqa: E402
from shapes import fbm, grid_faces, noise, write_glb  # noqa: E402

FINE_M, FINE_HALF_M = 0.35, 24.0  # cells under the actors, and how far around the stage they reach
HOME = 'place.bethlehem-judah'


def axis_with_stage(at):
    """Lines of the Bethlehem patch: fine in the village and on the stage, coarse between, out to the rim."""
    def gap(t):
        village = 1.6 + 0.022 * max(0.0, abs(t) - 420)
        stage = FINE_M + 0.05 * max(0.0, abs(t - at) - FINE_HALF_M)
        return min(village, stage)

    line = [-HALF_M]
    while line[-1] < HALF_M:
        step = gap(line[-1])
        line.append(line[-1] + min(step, gap(line[-1] + step)))
    line = np.array(line[:-1] if line[-1] - HALF_M > HALF_M - line[-2] else line)
    line = -HALF_M + (line + HALF_M) * (2 * HALF_M / (line[-1] + HALF_M))
    rim = HALF_M + 30.0 * np.arange(1, len(TUCK_M))
    return np.concatenate([-rim[::-1], line, rim])


class Field:
    """The Bethlehem patch again, with fine ground under the actors."""

    def __init__(self, country, stage):
        self.country, self.stage = country, stage
        stop = next(s for s in country.info['stops'] if s['place'] == HOME)
        self.patch = Patch(country, stop, [TRACK])
        self.ax, self.ay = axis_with_stage(stage.x0 - self.patch.x0), axis_with_stage(stage.y0 - self.patch.y0)
        x, y = np.meshgrid(self.patch.x0 + self.ax, self.patch.y0 + self.ay[::-1])
        h, self.wall, self.track, self.village = self.patch.ground(x, y)
        self.x, self.y = x, y
        # Small bumps, so that the ground at the actors' feet is not a sheet of glass.
        near = 1 - np.clip((np.hypot(x - stage.x0, y - stage.y0) - 25) / 60, 0, 1)
        self.h = h + near * 0.10 * (noise(x / 4.5, y / 4.5, 81) + 0.3 * noise(x / 1.4, y / 1.4, 82) - 0.65)

    def height(self, x, y):
        """On the mesh itself, so nothing floats."""
        c = np.interp(np.asarray(x) - self.patch.x0, self.ax, np.arange(len(self.ax)))
        r = np.interp(self.patch.y0 - np.asarray(y), -self.ay[::-1], np.arange(len(self.ay)))
        i, j = np.minimum(r.astype(int), len(self.ay) - 2), np.minimum(c.astype(int), len(self.ax) - 2)
        fr, fc, h = r - i, c - j, self.h
        return (h[i, j] * (1 - fc) + h[i, j + 1] * fc) * (1 - fr) + (h[i + 1, j] * (1 - fc) + h[i + 1, j + 1] * fc) * fr

    def write(self):
        x, y, h, p = self.x, self.y, self.h, self.patch
        gy, gx = np.gradient(h, y[:, 0], x[0])
        verts = np.stack([x - p.x0, y - p.y0, h], -1).reshape(-1, 3)
        name = 'ground_fields'
        write_glb(os.path.join(DATA, 'models', f'{name}.glb'), name, [
            ('Land', verts, grid_faces(*h.shape), up(gx, gy), pair(self.wall, self.track), pair(self.village, 0 * h), pair(p.dry(x, y), 0 * h))])
        base = float(self.height(self.stage.x0, self.stage.y0))
        half, gap = 40.0, 0.25
        line = np.arange(-half, half + gap / 2, gap)
        sx, sy = np.meshgrid(line, line)
        np.savez(os.path.join(DATA, 'floor.npz'), h=self.height(*self.stage.to_map(sx, sy)) - base, gap=gap, half=half)
        print(f'{name}: {h.size * 2} triangles; the stage is {base:.1f} m up')


def main():
    steps = ('ground', 'layout', 'shots')
    only = sys.argv[1:] or steps
    unknown = set(only) - set(steps)
    if unknown:
        raise SystemExit(f'Unknown: {", ".join(sorted(unknown))}. Choose from {", ".join(steps)}.')
    os.makedirs(os.path.join(DATA, 'models'), exist_ok=True)
    stage = Stage()
    field = Field(Country(JOURNEY), stage)
    if 'ground' in only:
        field.write()


if __name__ == '__main__':
    main()
