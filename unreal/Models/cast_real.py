"""Builds the realistic shepherds and their flock, and writes one Alembic file each.

    BLENDER_USER_RESOURCES=<repo>/build/tools/blender Blender --background --python-exit-code 1 \\
        --python unreal/Models/cast_real.py -- [elder] [younger] [youth] [sheep] [--frames N] [--out DIR]

Needs the MPFB add-on with its CC0 assets there, and what shepherds.py wrote; run its `ground` step first.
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
from cast import real_bake, real_people, real_sheep  # noqa: E402
from cast.stage import DATA, Floor, Stage  # noqa: E402
from cast.timeline import FPS, starts  # noqa: E402

NAMES = ('elder', 'younger', 'youth', 'sheep')
NOTE = """The realistic cast of the shepherds' field, written by unreal/Models/cast_real.py.

- One Alembic file per actor, in stage coordinates: metres, z up, x right, y forward. Frames 0 to 659 at 30 a second.
- The files hold no normals, because normals for every frame would triple their size. Let Unreal compute smooth ones.
- Clothes are single sheets: their materials must be two-sided.
- materials.json says what each face set is made of. Pictures are 8-bit; colours are sRGB, normals have green up.
- One repeat of the cloth pictures is 0.25 m; the UVs already say so.
"""


def arguments():
    parser = argparse.ArgumentParser(prog='cast_real.py')
    parser.add_argument('names', nargs='*', default=[])
    parser.add_argument('--frames', type=int)
    parser.add_argument('--out', default=os.path.join(DATA, 'real'))
    return parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])


def write(path, text):
    """Writes a whole file or none: other processes may read or write it at the same moment."""
    part = f'{path}.{os.getpid()}.part'
    with open(part, 'w') as f:
        f.write(text)
    os.replace(part, path)


def cast(name, scene, total, folder):
    """The takes of one actor and what they are made of."""
    light_at = next(tuple(c['at']) for c in scene['cast'] if c['depict'] == 'light')
    floor = Floor()
    if name == 'sheep':
        flock = real_sheep.Flock(next(p for p in scene['props'] if p['kind'] == 'sheep'), light_at, floor, folder)
        return flock.record(scene, total), flock.materials
    member = next(m for c in scene['cast'] if c['depict'] == 'figures' for m in c['members'] if m['id'] == name)
    figure = real_people.Figure(member, light_at, floor, real_people.LOOKS[member['look']], folder)
    return figure.record(scene, total), figure.materials


def main():
    args = arguments()
    folder = os.path.abspath(args.out)
    pictures, scratch = os.path.join(folder, 'textures'), os.path.join(folder, 'scratch')
    for path in (pictures, scratch):
        os.makedirs(path, exist_ok=True)
    scene = Stage().scene
    total = args.frames or starts(scene)[1]
    for name in args.names or NAMES:
        bpy.ops.wm.read_homefile(use_empty=True, use_factory_startup=False)  # keeps the add-on switched on
        bpy.context.scene.render.fps = FPS
        takes, materials = cast(name, scene, total, pictures)
        real_bake.export(name, takes, folder, FPS, scratch)
        write(os.path.join(scratch, f'{name}.materials.json'), json.dumps(materials))
    known = {}
    for path in sorted(glob.glob(os.path.join(scratch, '*.materials.json'))):
        with open(path) as f:
            known.update(json.load(f))
    write(os.path.join(folder, 'materials.json'), json.dumps(known, indent=1))
    write(os.path.join(folder, 'NOTE.txt'), NOTE)


main()
