"""What the app needs to play the scenes around a visitor: the clock, the floor and what blocks the way.

    <Blender's own python3> unreal/Models/moments.py

Needs numpy only. Run it after the model builders of the scenes. Reads their layout.json, shots.json, floor.npz and
models from build/unreal, and writes stages.json and one <scene>.floor each to unreal/Content/Explore. unreal/Source reads
them, so the order in `write_floor` must match FHbwGround::LoadFloor.
"""
import glob
import json
import math
import os
import struct
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from cast.stage import BUILD, Floor, Stage  # noqa: E402
from cast.timeline import FPS  # noqa: E402

OUT = os.path.join(os.path.dirname(HERE), 'Content', 'Explore')
MAGIC = b'HBWF0001'
CELL_M = 0.1  # of the map of what blocks the way
FREE_M = 0.6  # free room is measured up to here; a body is narrower
BODY_M = 0.25  # half as wide as a visitor in a scene: SlimM in HbwTraveller.cpp
KNEE_M, HEAD_M = 0.40, 1.70  # only what stands between these heights above the floor stops somebody
STEP_M = 0.6  # a step up or down between two points of the floor, 0.25 m apart, that nobody takes

# Where the visitor stands when the scene starts, and what they face: metres right of and forward from the viewpoint.
# `up` is how far they look up. `solid` are the models that people cannot walk through.
# `indoors` says that it plays inside the temple building, which the app takes for solid.
# `crowd` names the file with the people around it, crowd_<name>.json, where there are any.
SCENES = {
    'birth': {'at': (-0.9, -6.4), 'to': (0.1, 1.0), 'up': 0, 'solid': ('stable_rock', 'stable_house', 'shelter', 'manger')},
    'shepherds': {'at': (0.3, -7.6), 'to': (-0.7, 2.0), 'up': 3, 'solid': ()},
    'magi': {'at': (-3.5, 2.3), 'to': (1.6, 4.4), 'up': 6, 'solid': ('stable_rock', 'magi_house', 'shelter', 'room_things')},
    'incense': {'at': (-0.9, -3.4), 'to': (0.15, 5.0), 'up': 3, 'solid': ('holy_house', 'incense_altar', 'lampstand', 'bread_table'), 'indoors': True},
    'annunciation': {'at': (0.9, 1.5), 'to': (-0.5, 5.6), 'up': 2, 'solid': ('yard', 'house_1')},
    'visitation': {'at': (0.1, 0.9), 'to': (1.6, 5.0), 'up': 2, 'solid': ('terrace', 'house_3')},
    'naming': {'at': (0.2, 0.7), 'to': (0.5, 5.4), 'up': 2, 'solid': ('terrace', 'house_3')},
    'teachers': {'at': (0.4, -0.6), 'to': (-0.3, 5.0), 'up': 4, 'solid': (), 'crowd': 'teachers'},
    'presentation': {'at': (2.3, 0.2), 'to': (0.2, 4.6), 'up': 6, 'solid': (), 'crowd': 'presentation'},  # the app knows the walls of the temple itself
}
WIDTHS = {'campfire': 0.55, 'sheep': 0.45, 'donkey': 0.7, 'ox': 0.8, 'olive-tree': 0.35, 'rock': 0.5}  # as circles


def one_clock(shots):
    """The cues of all shots after each other: they are parts of one clock."""
    parts = sorted(shots.values(), key=lambda s: s['start_frame'])
    cues = {name: [v for part in parts for v in part['cues'][name]] for name in parts[0]['cues'] if name != 'Clock'}
    frames = parts[0]['clock_frames']
    short = [name for name, line in cues.items() if len(line) != frames]
    if short:
        raise RuntimeError(f'The shots do not cover the clock of {frames} frames: {", ".join(short)}')
    return cues, frames


def opened(path):
    """What a .glb says about itself, and a function that reads one of its lists."""
    with open(path, 'rb') as f:
        raw = f.read()
    size = struct.unpack_from('<I', raw, 12)[0]
    doc, blob = json.loads(raw[20:20 + size]), raw[28 + size:]

    def array(index, kind, width):
        accessor = doc['accessors'][index]
        start = doc['bufferViews'][accessor['bufferView']]['byteOffset']
        return np.frombuffer(blob, kind, accessor['count'] * width, start).reshape(-1, width)
    return doc, array


def read_glb_parts(path):
    """The points of a model by the name of their surface: n x 3, with z up."""
    doc, array = opened(path)
    out = {}
    for part in doc['meshes'][0]['primitives']:
        name = doc['materials'][part['material']]['name']
        points = array(part['attributes']['POSITION'], '<f4', 3)[:, [0, 2, 1]] * [1, -1, 1]
        out[name] = np.concatenate([out[name], points]) if name in out else points
    return out


def read_glb(path):
    """The corners of every triangle of a model that write_glb made: n x 3 x 3, with z up."""
    doc, array = opened(path)
    found = []
    for part in doc['meshes'][0]['primitives']:
        points = array(part['attributes']['POSITION'], '<f4', 3)[:, [0, 2, 1]] * [1, -1, 1]
        found.append(points[array(part['indices'], '<u4', 1).reshape(-1, 3)])
    return np.concatenate(found)


def dots(triangles, gap):
    """Points all over the triangles, no further than `gap` apart."""
    a, b, c = triangles[:, 0], triangles[:, 1], triangles[:, 2]
    longest = np.max([np.linalg.norm(p - q, axis=1) for p, q in ((a, b), (b, c), (c, a))], axis=0)
    parts = np.maximum(1, np.ceil(longest / gap)).astype(int)
    out = []
    for n in np.unique(parts):
        i, j = np.meshgrid(np.arange(n + 1), np.arange(n + 1))
        u, v = (k[i + j <= n] / n for k in (i, j))
        some = parts == n
        out.append((a[some, None] + (b - a)[some, None] * u[:, None] + (c - a)[some, None] * v[:, None]).reshape(-1, 3))
    return np.concatenate(out)


def solid_dots(stage, layout, names, models):
    """Points on the models that stand on the stage, in stage metres."""
    base, found = layout['stage'][2], [np.zeros((0, 3))]
    for name in names:
        points = dots(read_glb(models[name]), CELL_M * 0.6)
        for x, y, z, yaw, scale in layout['items'][name]:
            a = math.radians(yaw)
            east = x + scale * (points[:, 0] * math.cos(a) - points[:, 1] * math.sin(a))
            north = y + scale * (points[:, 0] * math.sin(a) + points[:, 1] * math.cos(a))
            right, ahead = stage.to_stage(east, north)
            found.append(np.stack([right, ahead, z + scale * points[:, 2] - base], -1))
    return np.concatenate(found)


def at_height(floor, right, ahead):
    n = len(floor.h) - 1
    c, r = (np.clip((v + floor.half) / floor.gap, 0, n) for v in (right, ahead))
    return floor.h[np.rint(r).astype(int), np.rint(c).astype(int)]


def circles(scene):
    """Who and what stands still on the stage. Somebody who walks in (`from`) is left out: the way is free until he comes."""
    rows = [(*m['at'], 0.3) for c in scene['cast'] for m in c.get('members', []) if 'from' not in m and m.get('pose') not in ('on-lap', 'in-manger', 'in-arms', 'cradled')]
    return rows + [(*q['at'], WIDTHS[p['kind']] * q.get('scale', 1)) for p in scene['props'] if p['kind'] in WIDTHS for q in p['placements']]


def free_room(floor, points, round_things):
    """How far it is from every cell of the stage to the next thing in the way, up to FREE_M. Rows run forward."""
    count = round(2 * floor.half / CELL_M) + 1
    line = np.linspace(-floor.half, floor.half, count)
    right, ahead = np.meshgrid(line, line)
    blocked = np.zeros((count, count), bool)
    inside = points[(np.abs(points[:, :2]) < floor.half - CELL_M).all(1)]
    high = inside[:, 2] - at_height(floor, inside[:, 0], inside[:, 1])
    hit = inside[(high > KNEE_M) & (high < HEAD_M)]
    blocked[np.rint((hit[:, 1] + floor.half) / CELL_M).astype(int), np.rint((hit[:, 0] + floor.half) / CELL_M).astype(int)] = True
    steps = np.maximum(np.abs(np.diff(floor.h, axis=0, append=floor.h[-1:])), np.abs(np.diff(floor.h, axis=1, append=floor.h[:, -1:]))) > STEP_M
    n = len(floor.h) - 1
    blocked |= steps[np.minimum(((ahead + floor.half) / floor.gap).astype(int), n), np.minimum(((right + floor.half) / floor.gap).astype(int), n)]

    room = np.where(blocked, 0.0, FREE_M)
    reach = int(FREE_M / CELL_M)
    for i in range(-reach, reach + 1):
        for j in range(-reach, reach + 1):
            away = math.hypot(i, j) * CELL_M
            if 0 < away < FREE_M:
                moved = np.zeros_like(blocked)
                moved[max(0, i):count + min(0, i), max(0, j):count + min(0, j)] = blocked[max(0, -i):count - max(0, i), max(0, -j):count - max(0, j)]
                room = np.where(moved, np.minimum(room, away), room)
    for x, y, wide in round_things:
        room = np.minimum(room, np.maximum(0, np.hypot(right - x, ahead - y) - wide))
    return room


def metres_to(there, cell=CELL_M):
    """How far it is from every cell to the nearest one that is `there`."""
    rows = np.arange(len(there))[:, None]
    before = np.maximum.accumulate(np.where(there, rows, -np.inf))
    after = np.minimum.accumulate(np.where(there, rows, np.inf)[::-1])[::-1]
    along = np.minimum(rows - before, after - rows) ** 2  # first along the columns, then along the rows
    nearest = along.copy()
    i, j = np.nonzero(along)
    for k in range(1, len(there)):
        open_ = nearest[i, j] > k * k  # nothing further away is nearer to the others
        i, j = i[open_], j[open_]
        if not len(i):
            break
        aside = np.minimum(along[i, np.maximum(j - k, 0)], along[i, np.minimum(j + k, len(there) - 1)])
        nearest[i, j] = np.minimum(nearest[i, j], aside + k * k)
    return np.sqrt(nearest) * cell


def lead_out(room, half, at, cell=CELL_M, body=BODY_M):
    """The same room, but where nobody can walk to it shrinks below zero on the way in. The inside of a rock is hollow to
    `free_room`, and somebody who lands there would be shut in: the app pushes along the slope of this map, so out again.
    People walk in from where the visitor arrives, `at`, and from the edge of the stage."""
    wide = room > body - cell  # a gap may be a cell wider than the map says
    found = np.zeros_like(wide)
    found[[0, -1]], found[:, [0, -1]] = wide[[0, -1]], wide[:, [0, -1]]
    found[tuple(round((v + half) / cell) for v in (at[1], at[0]))] = True
    count = len(room) + 2  # with a rim of cells that are not free, so that no step leads off the map
    left, seen = np.pad(wide & ~found, 1).ravel(), np.pad(found, 1).ravel()
    front = np.flatnonzero(seen)
    while len(front):
        near = np.concatenate([front + step for step in (1, -1, count, -count)])
        front = np.unique(near[left[near]])
        left[front], seen[front] = False, True
    found = seen.reshape(count, count)[1:-1, 1:-1]
    return np.where(found, room, np.minimum(room, body - metres_to(found, cell)))


def write_floor(path, floor, room, cell=CELL_M):
    with open(path, 'wb') as f:
        f.write(MAGIC + struct.pack('<idid', len(floor.h), floor.gap, len(room), cell))
        f.write(floor.h.astype('<f4').tobytes())
        f.write(room.astype('<f4').tobytes())


def main():
    out = {}
    models = {os.path.basename(f)[:-4]: f for name in ('bethlehem-judah', *SCENES) for f in glob.glob(os.path.join(BUILD, name, 'models', '*.glb'))}
    for name, about in SCENES.items():
        stage = Stage(name)
        with open(os.path.join(stage.folder, 'layout.json')) as f:
            layout = json.load(f)
        with open(os.path.join(stage.folder, 'shots.json')) as f:
            cues, frames = one_clock(json.load(f))
        floor = Floor(stage.folder)
        at, to = about['at'], about['to']
        room = lead_out(free_room(floor, solid_dots(stage, layout, about['solid'], models), circles(stage.scene)), floor.half, at)
        write_floor(os.path.join(OUT, f'{name}.floor'), floor, room)
        cell = tuple(round((v + floor.half) / CELL_M) for v in (at[1], at[0]))
        if room[cell] < FREE_M - CELL_M:
            raise RuntimeError(f'Something stands where the visitor of {name} arrives, {room[cell]:.1f} m away')
        out[stage.scene['id']] = {
            'level': name.capitalize(), 'floor': f'{name}.floor', 'stage': layout['stage'], 'heading': stage.heading, 'fps': FPS, 'frames': frames, 'cues': cues,
            'arrive': [float(v) for v in stage.to_map(*at)], 'face': (stage.heading + math.degrees(math.atan2(to[0] - at[0], to[1] - at[1]))) % 360, 'up': about['up'], 'crowd': about.get('crowd', ''), 'indoors': about.get('indoors', False)}
        print(f'{name}: {frames / FPS:.1f} s, {(room <= 0).sum() * CELL_M ** 2:.0f} square metres in the way')
    with open(os.path.join(OUT, 'stages.json'), 'w') as f:
        json.dump({'format': 1, 'stages': out}, f)


if __name__ == '__main__':
    main()
