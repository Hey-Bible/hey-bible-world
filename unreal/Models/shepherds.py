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
from cast.timeline import FPS, flicker, frames_of, moment, starts  # noqa: E402
from country import HALF_M, TUCK_M, Country, Patch  # noqa: E402
from journey import DATA as JOURNEY, Items, pair, up  # noqa: E402
from land import TRACK  # noqa: E402
from shapes import fbm, grid_faces, noise, write_glb  # noqa: E402

FINE_M, FINE_HALF_M = 0.35, 24.0  # cells under the actors, and how far around the stage they reach
HOME = 'place.bethlehem-judah'
CLEAR_M = 17.0  # around the actors only what the scene plan names, and grass
REACH_M = 6000.0  # houses, trees and rocks farther off than this are lost in the dark
EYE_M = 1.9
TREE_M = 4.2  # height of an olive tree at scale 1
LAMPS = 26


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


def actors_at(scene):
    """Where people, animals and things stand, so that no grass grows through them."""
    spots = [m['at'] for c in scene['cast'] for m in c.get('members', [])]
    return np.array(spots + [q['at'] for p in scene['props'] for q in p.get('placements', [])], float)


def thinned(kind, rows, field, village_deg):
    """The items of the journey that stay: not on the stage, not too far, not in front of the village."""
    side, ahead = field.stage.to_stage(rows[:, 0], rows[:, 1])
    far = np.hypot(side, ahead)
    keep = (far > CLEAR_M) & (far < REACH_M) & ~((np.abs(side) < 9) & (ahead < 0) & (ahead > -40))
    if kind.startswith(('olive', 'palm', 'shrub')):
        base = float(field.height(field.stage.x0, field.stage.y0))
        top = np.degrees(np.arctan2(rows[:, 2] + TREE_M * rows[:, 4] - base - EYE_M, far))
        keep &= ~((ahead > 0) & (ahead < 700) & (np.abs(np.degrees(np.arctan2(side, ahead)) - 1) < 15) & (top > village_deg - 0.9))
    return rows[keep]


def layout(field, journey):
    stage, scene, rng = field.stage, field.stage.scene, np.random.default_rng(8)
    base = float(field.height(stage.x0, stage.y0))
    homes = np.concatenate([np.array(v) for k, v in journey['items'].items() if k.startswith('house')])
    homes = homes[np.hypot(homes[:, 0], homes[:, 1]) < 600]
    side, ahead = stage.to_stage(homes[:, 0], homes[:, 1])
    village_deg = float(np.median(np.degrees(np.arctan2(homes[:, 2] - base - EYE_M, np.hypot(side, ahead)))))
    items = Items()
    for kind, rows in journey['items'].items():
        rows = thinned(kind, np.array(rows), field, village_deg)
        near = np.hypot(rows[:, 0] - stage.x0, rows[:, 1] - stage.y0) < 160
        rows[near, 2] = field.height(rows[near, 0], rows[near, 1])  # the ground here has new bumps
        if len(rows):
            items.put(kind, *rows.T)

    props = {p['kind']: p for p in scene['props']}
    for prop, kinds in (('olive-tree', ('olive_0', 'olive_1', 'olive_2')), ('rock', ('rock_0', 'rock_1', 'rock_2', 'rock_3'))):
        for k, place in enumerate(props[prop]['placements']):
            x, y = stage.to_map(*place['at'])
            size = place.get('scale', 1) * (1 if prop == 'olive-tree' else 0.62)
            sunk = 0 if prop == 'olive-tree' else 0.12 * size
            items.put(kinds[k % len(kinds)], x, y, float(field.height(x, y)) - sunk, 90 - stage.heading - place.get('facing_deg', 0), size)

    n = 26000
    x, y = rng.uniform(-30, 30, n), rng.uniform(-24, 36, n)
    spots = actors_at(scene)
    free = np.hypot(x[:, None] - spots[:, 0], y[:, None] - spots[:, 1]).min(1) > 0.62
    keep = free & (fbm(x / 3.5 + 50, y / 3.5 + 50, 50, 3) > rng.uniform(0.38, 0.62, n))
    x, y = stage.to_map(x[keep], y[keep])
    items.spread(rng, [f'tuft_{k}' for k in range(3)], x, y, field.height(x, y), rng.uniform(0.55, 1.35, len(x)))

    # Lamps in doorways and on roofs, on the side that faces the field.
    lit = homes[rng.choice(len(homes), min(LAMPS, len(homes)), replace=False)]
    to = np.stack([stage.x0 - lit[:, 0], stage.y0 - lit[:, 1]], -1)
    to /= np.linalg.norm(to, axis=1, keepdims=True)
    items.put('lamp', lit[:, 0] + to[:, 0] * 7, lit[:, 1] + to[:, 1] * 7, lit[:, 2] + rng.uniform(2.0, 3.6, len(lit)), 0, rng.uniform(0.7, 1.2, len(lit)))

    fx, fy = props['campfire']['placements'][0]['at']
    angel = next(c['at'] for c in scene['cast'] if c['depict'] == 'light')
    spot = {name: [*map(float, stage.to_map(*at)), float(field.height(*stage.to_map(*at)))] for name, at in (('fire', (fx, fy)), ('angel', angel))}
    spot['village'] = [float(v) for v in np.median(homes[:, :3], axis=0)]
    land = dict(journey['land'])
    x, y = land.pop('ground_bethlehem_judah')
    done = items.done()
    with open(os.path.join(DATA, 'layout.json'), 'w') as f:
        json.dump({'note': 'Metres east and north of Bethlehem and above sea level; [x, y, z, yaw, scale]. Staging, not claims.',
                   'land': land | {'ground_fields': [x, y]}, 'stage': [stage.x0, stage.y0, base], 'heading_deg': stage.heading, 'spots': spot, 'items': done}, f)
    print(f'{sum(map(len, done.values()))} things, {len(lit)} lamps; the village is {village_deg:.1f} degrees up')


def cards(folder):
    """Flat upright pieces that carry light: UV0 is metres from the middle for the angel, 0 to 1 for a flame."""
    def card(name, slot, half, foot, high, uv):
        verts = np.array([[-half, 0, foot], [half, 0, foot], [half, 0, high], [-half, 0, high]])
        up_ = np.tile([0.0, -1.0, 0.0], (4, 1))
        write_glb(os.path.join(folder, f'{name}.glb'), name, [(slot, verts, np.array([[0, 1, 2], [0, 2, 3]]), up_, np.array(uv, float))])

    card('card_glory', 'Glory', 7, -7, 7, [[-7, -7], [7, -7], [7, 7], [-7, 7]])
    card('card_flame', 'Flame', 0.36, 0, 0.85, [[0, 0], [1, 0], [1, 1], [0, 1]])
    verts, faces = np.array([[1, 0, 0], [0, 1, 0], [-1, 0, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1]]) * 0.3, []
    for k in range(4):
        faces += [[k, (k + 1) % 4, 4], [(k + 1) % 4, k, 5]]
    write_glb(os.path.join(folder, 'lamp.glb'), 'lamp', [('Lamp', verts, np.array(faces), verts / 0.3, np.zeros((6, 2)))])


def shots(field):
    """The cameras in the journey's metres, on the scene's clock, with every cue frame by frame."""
    stage, scene = field.stage, field.stage.scene
    first, total = starts(scene)

    def point(at):
        x, y = stage.to_map(at[0], at[1])
        return [float(x), float(y), float(field.height(x, y)) + at[2]]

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
    with open(os.path.join(DATA, 'shots.json'), 'w') as f:
        json.dump(out, f)
    print(f'{len(out)} shots, {total} frames')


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
        cards(os.path.join(DATA, 'models'))
    if 'layout' in only:
        with open(os.path.join(JOURNEY, 'layout.json')) as f:
            layout(field, json.load(f))
    if 'shots' in only:
        shots(field)


if __name__ == '__main__':
    main()
