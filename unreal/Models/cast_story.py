"""Animates the storybook people and animals of a scene, and writes them as Alembic files.

    Blender --background --factory-startup --python-exit-code 1 --python unreal/Models/cast_story.py -- <shepherds | birth | magi | presentation | teachers | annunciation | visitation | naming | incense>

Reads what shepherds.py, birth.py, magi.py, presentation.py, teachers.py, annunciation.py, visitation.py, naming.py or incense.py wrote; run its `ground` step first. Stage coordinates, metres, 30 frames a second.
"""
import os
import sys

import bpy
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import face_life  # noqa: E402
from cast import story, story_annunciation, story_face, story_incense, story_magi, story_naming, story_teachers, story_temple, story_visitation  # noqa: E402
from cast.stage import MANGER_TOP_M, Floor, Stage  # noqa: E402
from cast.timeline import FPS, moment, starts  # noqa: E402

CHECKED = 40  # about how many frames of a file are read back


def moves(root):
    return [root, *root.children_recursive]


def record(actors, faces, kit, scene, total):
    """One key per frame for everything that moves: the Alembic writer skips objects without keys."""
    parts = [o for o in bpy.data.objects if o.type in ('MESH', 'EMPTY')]
    tracks = {}
    for frame in range(total):
        m = moment(scene, frame)
        for actor in actors:
            actor.update(m)
        for face in faces:
            face.update(frame, m)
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


def faces_of(name, people, kit, scene, total):
    """The faces of everybody who is awake, and what they do in every frame. People look at each other, so first it takes where all heads are."""
    who_has = {person.root.name: person for person in people if isinstance(person, story.Figure)}
    now, held = [moment(scene, frame) for frame in range(total)], {who: ([], []) for who in who_has}
    for m in now:
        for person in who_has.values():
            person.update(m)
        bpy.context.view_layer.update()
        for who, (turns, eyes) in held.items():
            at = who_has[who].neck.matrix_world
            turns.append(tuple(at.normalized().to_quaternion()))
            eyes.append(tuple(at @ Vector((0, story.HEAD_R[1], 0.018))))
    heads = {who: face_life.DrawnHead(*lists) for who, lists in held.items()}
    seen, faces = face_life.places(scene, name, heads, now), []
    for who, person in who_has.items():
        face = story_face.Face(kit, person, lambda part, who=who: bpy.data.objects[f'{who}-{part}'])
        does = face_life.controls(name, who, heads[who], seen, now)
        speaks = face_life.feelings(name, who, now)[2]
        gravely = [story_face.grave(name, who, m, loud) for m, loud in zip(now, speaks, strict=True)]
        face.learn(does, [story_face.wide_open(name, who, m) for m in now], speaks, gravely)
        faces.append(face)
        print(f'[face] {name}/{who}: {int((np.diff(face.lids) > 0.3).sum())} blinks, speaks in {int((face.says > 0.08).sum())} frames, open eyes in {int(face.awake.sum())}')
    return faces


def curves_of(owner):
    data = owner.animation_data
    bag = data.action.layers[0].strips[0].channelbag(data.action_slot)
    return bag.fcurves


def parts_of(roots):
    """Everything that belongs to some actors. The light around an angel goes into a file of its own, because both looks use it."""
    parts = [obj for root in roots for obj in moves(root)]
    light = [obj for obj in parts if obj.name.endswith('-aura')]
    return [obj for obj in parts if obj not in light], light


def export(folder, name, parts, total):
    bpy.ops.object.select_all(action='DESELECT')
    for obj in parts:
        obj.select_set(True)
    path = os.path.join(folder, f'{name}.abc')
    # Every frame needs the same triangles. By default a face is cut along its shorter side, which changes as a sleeve bends.
    # Unreal then takes each frame for a new mesh: it moves in steps of a thirtieth of a second, and it smears in the app.
    bpy.ops.wm.alembic_export(filepath=path, start=0, end=total - 1, selected=True, uvs=False, normals=True, face_sets=True, triangulate=True, quad_method='FIXED',
                              apply_subdiv=True, export_hair=False, export_particles=False, evaluation_mode='RENDER')
    print(f'{name}: {os.path.getsize(path) / 1e6:.0f} MB')


def check(folder, name, total):
    """Reads a file back, and stops if a part has other triangles in one frame than in another."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.wm.alembic_import(filepath=os.path.join(folder, f'{name}.abc'), always_add_cache_reader=True)
    parts, first = [o for o in bpy.data.objects if o.type == 'MESH'], {}
    for frame in range(0, total, max(1, total // CHECKED)):
        bpy.context.scene.frame_set(frame)
        graph = bpy.context.evaluated_depsgraph_get()
        for obj in parts:
            loops = obj.evaluated_get(graph).data.loops
            corners = np.empty(len(loops), np.int32)
            loops.foreach_get('vertex_index', corners)
            if not np.array_equal(first.setdefault(obj.name, corners), corners):
                raise RuntimeError(f'{name}: {obj.name} has other triangles in frame {frame} than in the first frame')


def main():
    words = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    if len(words) != 1:
        raise SystemExit('Say which scene: -- shepherds, -- birth, -- magi, -- presentation, -- teachers, -- annunciation, -- visitation, -- naming or -- incense.')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    stage = Stage(words[0])
    scene, folder = stage.scene, os.path.join(stage.folder, 'story')
    os.makedirs(folder, exist_ok=True)
    _, total = starts(scene)
    bpy.context.scene.render.fps = FPS
    kit = story.Kit(Floor(stage.folder))
    props = {p['kind']: p for p in scene['props']}
    eyes = {s['id']: s['camera']['from']['at'] for s in scene['shots']}

    def cast_of(make, *things):
        """Makes some actors, and returns them with the objects that were added."""
        before = set(bpy.data.objects)
        actors = [make(thing) for thing in things]
        return actors, [o for o in bpy.data.objects if o not in before and o.parent is None]

    def person(member):
        if member['pose'] == 'in-manger':
            return story.Newborn(kit, member, MANGER_TOP_M)
        if member['pose'] in story_magi.POSES:
            return story_magi.POSES[member['pose']](kit, member)
        if member['pose'] in story_temple.POSES:
            return story_temple.POSES[member['pose']](kit, member, stage)
        if member['pose'] in story_teachers.POSES:
            return story_teachers.POSES[member['pose']](kit, member, stage)
        if member['pose'] in story_annunciation.POSES:
            return story_annunciation.POSES[member['pose']](kit, member, stage)
        if member['pose'] in story_visitation.POSES:
            return story_visitation.POSES[member['pose']](kit, member, stage)
        if member['pose'] in story_naming.POSES:
            return story_naming.POSES[member['pose']](kit, member, stage)
        if member['pose'] in story_incense.POSES:
            return story_incense.POSES[member['pose']](kit, member, stage)
        return story.Figure(kit, member, stage.focus())

    files = {'people': cast_of(person, *stage.figures())}
    if words[0] == 'naming':
        board, roots = cast_of(lambda people: story_naming.Board(kit, *people), story_naming.holders(files['people'][0]))
        files['people'] = files['people'][0] + board, files['people'][1] + roots
    if 'sheep' in props:
        files['sheep'] = cast_of(lambda prop: story.Flock(kit, prop, stage.focus()), props['sheep'])
    if 'campfire' in props:
        files['fire'] = cast_of(lambda prop: story.Campfire(kit, prop, eyes), props['campfire'])
    beasts = [props[kind] for kind in story.BEASTS if kind in props]
    if beasts:
        files['beasts'] = cast_of(lambda pair: story.Beast(kit, *pair), *[(prop, i) for prop in beasts for i in range(len(prop['placements']))])
    faces = faces_of(words[0], files['people'][0], kit, scene, total)
    record([actor for actors, _ in files.values() for actor in actors], faces, kit, scene, total)
    parts = {name: parts_of(roots)[0] for name, (_, roots) in files.items()}
    light = parts_of(files['people'][1])[1]
    if light:
        parts['glow'] = light
    for name, objects in parts.items():
        export(folder, name, objects, total)
    for name in parts:
        check(folder, name, total)


main()
