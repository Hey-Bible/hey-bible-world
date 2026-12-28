"""Animates the storybook shepherds, their flock and the fire, and writes them as Alembic files.

    Blender --background --factory-startup --python-exit-code 1 --python unreal/Models/cast_story.py

Reads what shepherds.py wrote; run its `ground` step first. Stage coordinates, metres, 30 frames a second.
"""
import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
from cast import story  # noqa: E402
from cast.stage import DATA, Floor, Stage  # noqa: E402
from cast.timeline import FPS, moment, starts  # noqa: E402

OUT = os.path.join(DATA, 'story')


def moves(root):
    return [root, *root.children_recursive]


def record(actors, kit, scene, total):
    """One key per frame for everything that moves: the Alembic writer skips objects without keys."""
    parts = [o for o in bpy.data.objects if o.type in ('MESH', 'EMPTY')]
    tracks = {}
    for frame in range(total):
        m = moment(scene, frame)
        for actor in actors:
            actor.update(m)
        for obj in parts:
            for path in ('location', 'rotation_euler', 'scale'):
                tracks.setdefault((obj, path), []).append(tuple(getattr(obj, path)))
        for key in kit.moving:
            tracks.setdefault((key, 'value'), []).append((key.value,))
    for (thing, path), values in tracks.items():
        if len(set(values)) == 1:
            continue
        thing.keyframe_insert(path, frame=0)  # makes the curves, which are then filled in one go
        owner = thing.id_data
        prefix = path if owner == thing else thing.path_from_id(path)
        for curve in curves_of(owner):
            if curve.data_path != prefix:
                continue
            curve.keyframe_points.clear()
            curve.keyframe_points.add(total)
            flat = [v for f in range(total) for v in (f, values[f][curve.array_index])]
            curve.keyframe_points.foreach_set('co', flat)
            curve.keyframe_points.foreach_set('interpolation', [1] * total)
            curve.update()


def curves_of(owner):
    data = owner.animation_data
    bag = data.action.layers[0].strips[0].channelbag(data.action_slot)
    return bag.fcurves


def export(name, roots, total):
    bpy.ops.object.select_all(action='DESELECT')
    for root in roots:
        for obj in moves(root):
            obj.select_set(True)
    path = os.path.join(OUT, f'{name}.abc')
    bpy.ops.wm.alembic_export(filepath=path, start=0, end=total - 1, selected=True, uvs=False, normals=True, face_sets=True, triangulate=True,
                              apply_subdiv=True, export_hair=False, export_particles=False, evaluation_mode='RENDER')
    print(f'{name}: {os.path.getsize(path) / 1e6:.0f} MB')


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    os.makedirs(OUT, exist_ok=True)
    scene = Stage().scene
    _, total = starts(scene)
    bpy.context.scene.render.fps = FPS
    kit = story.Kit(Floor())
    light_at = next(tuple(c['at']) for c in scene['cast'] if c['depict'] == 'light')
    props = {p['kind']: p for p in scene['props']}

    figures = [story.Figure(kit, member, light_at) for c in scene['cast'] if c['depict'] == 'figures' for member in c['members']]
    flock = story.Flock(kit, props['sheep'], light_at)
    fire = story.Campfire(kit, props['campfire'], {s['id']: s['camera']['from']['at'] for s in scene['shots']})
    record([*figures, flock, fire], kit, scene, total)

    tops = {o.name: o for o in bpy.data.objects if o.parent is None}
    people = [figure.root for figure in figures]
    fires = [o for name, o in tops.items() if name.startswith('fire-')]
    export('people', people, total)
    export('fire', fires, total)
    export('sheep', [o for o in tops.values() if o not in people and o not in fires], total)


main()
