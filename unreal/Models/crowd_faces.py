"""Teaches the faces of the crowd to blink, speak, smile and look aside.

    BLENDER_USER_RESOURCES=<repo>/build/tools/blender Blender --background --python-exit-code 1 \\
        --python unreal/Models/crowd_faces.py -- <real | story> [elder_walk ...]

Run it after cast_crowd.py. It reads the recordings in build/unreal/crowd/<look>, finds the face of each, and writes how far every
point goes when the face does something at the end of its picture (cast/face_rows.py). Nothing is recorded again. A realistic face
takes MakeHuman's own face shapes, from a bare body of the same person that is laid over the recorded head: the eyes say how.
"""
import json
import os
import sys

import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import moments  # noqa: E402
from cast import face_rows, looped, story_crowd  # noqa: E402
from cast.crowd import PEOPLE  # noqa: E402
from cast.stage import BUILD  # noqa: E402

LOOKS = ('real', 'story')
OFF_M = 0.002  # the eyes of the bare body may miss the recorded ones by this much
NEAR_M = 0.0015  # lips touch: among faces this near to each other, the one that a point faces like is its own
BELOW_M = 0.20  # below the eyes there is no face


class Bare:
    """A MakeHuman body without clothes: its points, its eyes, and how its face moves."""

    def __init__(self, who):
        from cast import real_cloth as cloth
        from cast.real_crowd import LOOKS as KNOWN
        from cast.real_people import assets, expression, service
        bpy.ops.wm.read_homefile(use_empty=True, use_factory_startup=False)
        look = KNOWN[who]
        human, targets = service('humanservice', 'HumanService'), service('targetservice', 'TargetService')
        macro = targets.get_default_macro_info_dict()
        macro.update({'gender': 1.0, **look['macro']})
        macro['race'] = dict(zip(('caucasian', 'african', 'asian'), look['mix']))
        body = human.create_human(macro_detail_dict=macro)
        targets.bake_targets(body)
        eyes = human.add_mhclo_asset(assets('eyes', 'low-poly', 'low-poly.mhclo'), body, asset_type='Eyes', subdiv_levels=0)
        self.eyes, self.points = cloth.points(eyes), cloth.points(body)
        self.moves = {name: expression(targets, body, shapes) for name, shapes in face_rows.SHAPES.items()}
        real = body.vertex_groups['body'].index
        own = np.array([any(e.group == real and e.weight > 0.5 for e in v.groups) for v in body.data.vertices])
        own &= self.points[:, 2] > self.eyes[:, 2].mean() - BELOW_M
        fans = [(f[0], f[k], f[k + 1]) for f in (tuple(p.vertices) for p in body.data.polygons) if own[list(f)].all() for k in range(1, len(f) - 1)]
        self.faces = np.array(fans)
        self.tree = BVHTree.FromPolygons(self.points.tolist(), fans)
        a, b, c = (self.points[self.faces[:, k]] for k in range(3))
        out = np.cross(b - a, c - a)
        self.facing = out / np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-12)

    def moved(self, points, facing):
        """How far points on or near this body go with it, for each thing that the face does."""
        out = np.zeros((len(face_rows.DOES), len(points), 3))
        for k, (p, way) in enumerate(zip(points.tolist(), facing)):
            _, _, first, off = self.tree.find_nearest(p)
            near = [(spot, i) for spot, _, i, _ in self.tree.find_nearest_range(p, off + NEAR_M)] or [(self.tree.find_nearest(p)[0], first)]
            spot, i = max(near, key=lambda hit: self.facing[hit[1]] @ way)
            corners = self.faces[i]
            share = weights(np.array(spot), self.points[corners])
            for row, name in enumerate(face_rows.DOES):
                if name in self.moves:
                    out[row, k] = share @ self.moves[name][corners]
        return out


def weights(p, corners):
    a, b, c = corners
    share = np.linalg.lstsq(np.stack([b - a, c - a], 1), p - a, rcond=None)[0].clip(0, 1)
    return np.array([1 - share.sum(), *share])


def read_model(path):
    """For each surface its points, where they face and their numbers, with z up."""
    doc, array = moments.opened(path)
    out = {}
    for part in doc['meshes'][0]['primitives']:
        kinds = part['attributes']
        at, facing = (array(kinds[k], '<f4', 3)[:, [0, 2, 1]] * (1, -1, 1) for k in ('POSITION', 'NORMAL'))
        out[doc['materials'][part['material']]['name']] = at, facing, array(kinds['TEXCOORD_1'], '<f4', 2)
    return out


def real_moves(name, model, bare):
    at, _, numbers = model['eyes']
    order = numbers @ (1, looped.WIDE)
    _, first = np.unique(order, return_index=True)
    if len(first) != len(bare.eyes):
        raise SystemExit(f'{name} has {len(first)} points in its eyes, and the bare body {len(bare.eyes)}.')
    turn, shift, off = face_rows.fitted(bare.eyes, at[first])
    if off > OFF_M:
        raise SystemExit(f'{name}: the eyes are off by {1000 * off:.1f} mm. Was it recorded with another body?')
    out = {}
    for slot, (points, facing, _) in model.items():
        if slot == 'eyes':
            out[slot] = np.zeros((len(face_rows.DOES), len(points), 3))
            out[slot][face_rows.DOES.index('gaze')] = face_rows.gaze(points)
        elif slot.startswith(('skin_', 'brow_', 'beard_')):
            home = (points - shift) @ turn.T
            head = home[:, 2] > bare.eyes[:, 2].mean() - BELOW_M
            out[slot] = np.zeros((len(face_rows.DOES), len(points), 3))
            out[slot][:, head] = bare.moved(home[head], facing[head] @ turn.T) @ turn
    return out, off


def write(folder, name, model, moves):
    path = os.path.join(folder, f'{name}.json')
    with open(path) as f:
        info = json.load(f)
    numbers = np.concatenate([model[slot][2] for slot in moves])
    together = np.concatenate(list(moves.values()), axis=1)
    picture = os.path.join(folder, f'{name}.exr')
    looped.write_exr(picture, face_rows.with_rows(looped.read_exr(picture), info['frames'], info['rows'], numbers, together))
    with open(path, 'w') as f:
        json.dump({**info, 'face': sorted(moves)}, f)
    return {row: round(1000 * np.linalg.norm(together[k], axis=1).max(), 1) for k, row in enumerate(face_rows.DOES)}


def main():
    words = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    known = [f'{who}_{clip}' for who, clips in PEOPLE.items() for clip in clips]
    if not words or words[0] not in LOOKS or set(words[1:]) - set(known):
        raise SystemExit(f'Say which look, {" or ".join(LOOKS)}, and then names if not all of them: {", ".join(known)}.')
    look, names = words[0], words[1:] or known
    folder, bare = os.path.join(BUILD, 'crowd', look), {}
    for name in names:
        who, model = name.split('_')[0], read_model(os.path.join(folder, f'{name}.glb'))
        if look == 'real':
            if who not in bare:
                bare[who] = Bare(who)
            moves, off = real_moves(name, model, bare[who])
        else:
            moves, off = face_rows.drawn({slot: at for slot, (at, _, _) in model.items()}, story_crowd.LOOKS[who]['hair']), 0
            moves = {slot: m for slot, m in moves.items() if m.any()}
        print(f'[faces] {look} {name}: {len(moves)} surfaces, eyes off by {1000 * off:.2f} mm, millimetres at most: {write(folder, name, model, moves)}', flush=True)


main()
