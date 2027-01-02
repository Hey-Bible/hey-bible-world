"""Builds the realistic people and animals of a scene, and writes one Alembic file each.

    BLENDER_USER_RESOURCES=<repo>/build/tools/blender Blender --background --python-exit-code 1 \\
        --python unreal/Models/cast_real.py -- <shepherds | birth | magi | presentation | teachers | annunciation | visitation | naming | incense> [names of people, sheep, beasts ...] [--frames N] [--out DIR]

Needs the MPFB add-on with its CC0 assets there, and what shepherds.py, birth.py, magi.py, presentation.py, teachers.py, annunciation.py, visitation.py, naming.py or incense.py wrote; run its `ground` step first.
Without names it makes everybody. Every name is made on its own, so several can run at the same time.
Stage coordinates, metres, 30 frames a second. Every actor has a materials file; they are joined into materials.json.
"""
import argparse
import glob
import json
import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
from cast import real_annunciation, real_bake, real_beasts, real_face, real_incense, real_infant, real_magi, real_naming, real_people, real_sheep, real_teachers, real_temple, real_visitation  # noqa: E402
from cast.stage import MANGER_TOP_M, Floor, Stage  # noqa: E402
from cast.timeline import FPS, starts  # noqa: E402

NOTE = """The realistic cast of a scene, written by unreal/Models/cast_real.py.

- One Alembic file per actor, in stage coordinates: metres, z up, x right, y forward. Frame 0 is the scene's first, at 30 a second.
- The files hold no normals, because normals for every frame would triple their size. Let Unreal compute smooth ones.
- Clothes are single sheets: their materials must be two-sided.
- materials.json says what each face set is made of. Pictures are 8-bit; colours are sRGB, normals have green up.
- <name>.head.json says how the head moves of someone whose head Unreal adds: see unreal/Scripts/heads.py.
- <name>.look.json says the same of someone who keeps his own head, for those who look at him.
- One repeat of the cloth pictures is 0.25 m; the UVs already say so.
"""


def arguments():
    parser = argparse.ArgumentParser(prog='cast_real.py')
    parser.add_argument('scene')
    parser.add_argument('names', nargs='*', default=[])
    parser.add_argument('--frames', type=int)
    parser.add_argument('--out')
    return parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])


def write(path, text):
    """Writes a whole file or none: other processes may read or write it at the same moment."""
    part = f'{path}.{os.getpid()}.part'
    with open(part, 'w') as f:
        f.write(text)
    os.replace(part, path)


def cast(name, stage, total, folder):
    """The takes of one actor, what they are made of, how the head moves, and whether it is his own. Unreal adds the others."""
    scene, floor = stage.scene, Floor(stage.folder)
    props = {p['kind']: p for p in scene['props']}
    if name == 'sheep':
        actor = real_sheep.Flock(props['sheep'], stage.focus(), floor, folder)
    elif name == 'beasts':
        actor = real_beasts.Herd([props[k] for k in real_beasts.KINDS if k in props], stage.focus(), floor, folder)
    else:
        member = next(m for m in stage.figures() if m['id'] == name)
        if member['pose'] == 'in-manger':
            actor = real_infant.Infant(member, floor, MANGER_TOP_M, folder)
        elif member['pose'] == 'in-arms':
            actor = real_temple.Carried(member, stage, floor, folder)
        elif member['pose'] in real_temple.POSES:
            actor = real_temple.POSES[member['pose']](member, stage, floor, folder)
        elif member['pose'] in real_teachers.POSES:
            actor = real_teachers.POSES[member['pose']](member, stage, floor, folder)
        elif member['pose'] in real_annunciation.POSES:
            actor = real_annunciation.POSES[member['pose']](member, stage, floor, folder)
        elif member['pose'] in real_visitation.POSES:
            actor = real_visitation.POSES[member['pose']](member, stage, floor, folder)
        elif member['pose'] in real_naming.POSES:
            actor = real_naming.POSES[member['pose']](member, stage, floor, folder)
        elif member['pose'] in real_incense.POSES:
            actor = real_incense.POSES[member['pose']](member, stage, floor, folder)
        else:
            kind = real_magi.POSES.get(member['pose'], real_people.Figure)
            look = {**real_people.LOOKS, **real_magi.LOOKS}[member['look']]
            actor = kind(member, stage.focus(), floor, look, folder)
    takes = actor.record(scene, total)
    if not isinstance(actor, real_people.Figure):
        return takes, actor.materials, None, False
    return takes, actor.materials, actor.head(), actor.look.get('face') == 'own'


def everybody(stage):
    kinds = {p['kind'] for p in stage.scene['props']}
    herds = [name for name, found in (('sheep', {'sheep'}), ('beasts', set(real_beasts.KINDS))) if kinds & found]
    figures = sorted(stage.figures(), key=lambda m: m['pose'] == 'asking')  # he looks at the others, so they come first
    return [m['id'] for m in figures] + herds


def main():
    args = arguments()
    stage = Stage(args.scene)
    folder = os.path.abspath(args.out or os.path.join(stage.folder, 'real'))
    pictures, scratch = os.path.join(folder, 'textures'), os.path.join(folder, 'scratch')
    for path in (pictures, scratch):
        os.makedirs(path, exist_ok=True)
    total = args.frames or starts(stage.scene)[1]
    for name in args.names or everybody(stage):
        bpy.ops.wm.read_homefile(use_empty=True, use_factory_startup=False)  # keeps the add-on switched on
        bpy.context.scene.render.fps = FPS
        takes, materials, head, own = cast(name, stage, total, pictures)
        real_bake.export(name, takes, folder, FPS, scratch)
        write(os.path.join(scratch, f'{name}.materials.json'), json.dumps(materials))
        for suffix, wanted in (('.head.json', head and not own), (real_face.SUFFIX, head and own)):
            motion = os.path.join(folder, name + suffix)
            if wanted:
                write(motion, json.dumps(head))
            elif os.path.exists(motion):
                os.remove(motion)  # left from when he had the other kind of head; he would get two
    known = {}
    for path in sorted(glob.glob(os.path.join(scratch, '*.materials.json'))):
        with open(path) as f:
            known.update(json.load(f))
    write(os.path.join(folder, 'materials.json'), json.dumps(known, indent=1))
    write(os.path.join(folder, 'NOTE.txt'), NOTE)


main()
