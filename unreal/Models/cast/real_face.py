"""How somebody's own MakeHuman head blinks, speaks, smiles and looks around in a realistic scene.

Epic's heads are all of grown people, so a child keeps the head that came with his body. When and how much the face moves comes
from face_life.py, as for everybody else, and what each move is comes from face_rows.py, as in the crowd.
"""
import glob
import json
import os

import numpy as np

import face_life

from . import face_rows
from .story_face import LOUD, QUIET
from .timeline import moment

SUFFIX = '.look.json'  # where such a head is, for those who look at it. <name>.head.json is for heads that Unreal adds
FURTHEST = 0.32  # radians that an eye turns here. The points go straight on, so further than this the eyeball would bulge
OPENS = 0.6  # how much of the open mouth of face_rows.py a loud syllable takes: more looks like shouting from close by
BROW_M = 0.0015  # the brows lie this far before the skin, which would cover parts of them when it moves
SMILE = 0.5  # mouthCornerPull of face_life.py at a full smile


def along(points, skin, off):
    """How far points close to the skin go, when the skin goes `off`: as far as its nearest point does."""
    return off[np.linalg.norm(points[:, None] - skin[None], axis=2).argmin(1)]


def points_of(obj):
    at = np.empty(3 * len(obj.data.vertices), np.float32)
    obj.data.vertices.foreach_get('co', at)
    return at.reshape(-1, 3)


def add_keys(skin, brows, eyes, moves):
    """Shape keys for what the face can do. `moves` says how far each point of the skin goes for each."""
    face, hair, balls = (points_of(obj) for obj in (skin, brows, eyes))
    hair = hair - (0, BROW_M, 0)
    brows.data.vertices.foreach_set('co', hair.astype(np.float32).ravel())
    wanted = [(name, skin, face, off) for name, off in moves.items()]
    wanted += [(name, brows, hair, along(hair, face, off)) for name, off in moves.items()]
    wanted.append(('gaze', eyes, balls, face_rows.gaze(balls)))
    keys = {}
    for name, obj, at, off in wanted:
        if not obj.data.shape_keys:
            obj.shape_key_add(name='Basis')
        key = obj.shape_key_add(name=name)
        key.data.foreach_set('co', (at + off).ravel())
        key.slider_min, key.value = -1.0, 0.0
        keys.setdefault(name, []).append(key)
    return keys


def lines(does, speaks):
    """What face_life.py says, as how much of each move in every frame."""
    return {
        'blink': does['eyeBlinkL'],
        'speak': OPENS * np.clip((does['jawOpen'] - QUIET) / (LOUD - QUIET), 0, 1) * speaks,
        'smile': np.clip(does['mouthCornerPullL'] / SMILE, 0, 1),
        'gaze': np.clip(np.radians(face_life.FULL['Left'] * (does['eyeLookLeftL'] - does['eyeLookRightL'])), -FURTHEST, FURTHEST),
    }


def live(keys, who, about, stage, folder, total, first):
    """Moves the face in every frame. `about` is where his head is, and `first` the frame of Blender in which the scene begins."""
    name, now = os.path.basename(stage.folder), [moment(stage.scene, k) for k in range(total)]
    heads = {who: face_life.Head(about)}
    for file in sorted(glob.glob(os.path.join(folder, '*.head.json'))):
        with open(file) as f:
            other = json.load(f)
        if len(other['frames']) == total:
            heads[os.path.basename(file).removesuffix('.head.json')] = face_life.Head(other)
    print(f'[face] {who} can look at {", ".join(other for other in heads if other != who) or "nobody: make the others first"}', flush=True)
    does = face_life.controls(name, who, heads[who], face_life.places(stage.scene, name, heads, now), now)
    for move, line in lines(does, face_life.feelings(name, who, now)[2]).items():
        for k, value in enumerate(line):
            for key in keys[move]:
                key.value = float(value)
                key.keyframe_insert('value', frame=first + k)
