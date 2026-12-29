"""The ground under a scene on the journey's land, and its cameras. Shared by shepherds.py and birth.py. Needs numpy only."""
import json
import os

import numpy as np

from cast.timeline import FPS, flicker, frames_of, moment, starts
from country import HALF_M, TUCK_M, Patch
from journey import pair, up
from land import TRACK
from shapes import grid_faces, noise, write_glb

FINE_M, FINE_HALF_M = 0.35, 24.0  # cells under the actors, and how far around the stage they reach
HOME = 'place.bethlehem-judah'
EYE_M = 1.9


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
        self.h = self.shaped(h) + self.bumps(x, y)

    def shaped(self, h):
        """A scene may dig and level its own ground here."""
        return h

    def bumps(self, x, y):
        """Small ones, so that the ground at the actors' feet is not a sheet of glass."""
        near = 1 - np.clip((np.hypot(x - self.stage.x0, y - self.stage.y0) - 25) / 60, 0, 1)
        return near * 0.10 * (noise(x / 4.5, y / 4.5, 81) + 0.3 * noise(x / 1.4, y / 1.4, 82) - 0.65)

    def height(self, x, y):
        """On the mesh itself, so nothing floats."""
        c = np.interp(np.asarray(x) - self.patch.x0, self.ax, np.arange(len(self.ax)))
        r = np.interp(self.patch.y0 - np.asarray(y), -self.ay[::-1], np.arange(len(self.ay)))
        i, j = np.minimum(r.astype(int), len(self.ay) - 2), np.minimum(c.astype(int), len(self.ax) - 2)
        fr, fc, h = r - i, c - j, self.h
        return (h[i, j] * (1 - fc) + h[i, j + 1] * fc) * (1 - fr) + (h[i + 1, j] * (1 - fc) + h[i + 1, j + 1] * fc) * fr

    def standing(self, right, ahead):
        """What people and cameras stand on, at a place on the stage: the ground, unless a scene has built a floor there."""
        return self.height(*self.stage.to_map(right, ahead))

    def write(self, name):
        x, y, h, p = self.x, self.y, self.h, self.patch
        gy, gx = np.gradient(h, y[:, 0], x[0])
        verts = np.stack([x - p.x0, y - p.y0, h], -1).reshape(-1, 3)
        write_glb(os.path.join(self.stage.folder, 'models', f'{name}.glb'), name, [
            ('Land', verts, grid_faces(*h.shape), up(gx, gy), pair(self.wall, self.track), pair(self.village, 0 * h), pair(p.dry(x, y), 0 * h))])
        base = float(self.height(self.stage.x0, self.stage.y0))
        half, gap = 40.0, 0.25
        line = np.arange(-half, half + gap / 2, gap)
        sx, sy = np.meshgrid(line, line)
        np.savez(os.path.join(self.stage.folder, 'floor.npz'), h=self.standing(sx, sy) - base, gap=gap, half=half)
        print(f'{name}: {h.size * 2} triangles; the stage is {base:.1f} m up')


def actors_at(scene):
    """Where people, animals and things stand, so that no grass grows through them."""
    spots = [m['at'] for c in scene['cast'] for m in c.get('members', [])]
    return np.array(spots + [q['at'] for p in scene['props'] for q in p.get('placements', [])], float)


def shots(field):
    """The cameras in the journey's metres, on the scene's clock, with every cue frame by frame."""
    stage, scene = field.stage, field.stage.scene
    first, total = starts(scene)

    def point(at):
        x, y = stage.to_map(at[0], at[1])
        return [float(x), float(y), float(field.standing(at[0], at[1])) + at[2]]

    out = {}
    for shot in scene['shots']:
        # Look-at heights are above the ground at the viewpoint; camera heights above the ground below.
        base = float(field.height(stage.x0, stage.y0))
        keys = []
        for s, end in ((0, 'from'), ((frames_of(shot) - 1) / FPS, 'to')):
            view = shot['camera'][end]
            x, y = stage.to_map(*view['look_at'][:2])
            keys.append({'s': round(s, 4), 'at': point(view['at']), 'to': [float(x), float(y), base + view['look_at'][2]]})
        start, count = first[shot['id']], frames_of(shot)
        now = [moment(scene, start + k) for k in range(count)]
        out[shot['id'].replace('-', '_')] = {
            'lens_mm': shot['camera']['from']['lens_mm'], 'still_at_s': shot['key_frame_at'], 'start_frame': start, 'clock_frames': total, 'keys': keys,
            'cues': {'Glory': [round(m.glory, 4) for m in now], 'Host': [round(m.host, 4) for m in now],
                     'Clock': [round(m.time, 4) for m in now], 'Fire': [round(flicker(m.time), 4) for m in now]}}
    with open(os.path.join(stage.folder, 'shots.json'), 'w') as f:
        json.dump(out, f)
    print(f'{len(out)} shots, {total} frames')
