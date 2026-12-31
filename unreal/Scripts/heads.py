"""Puts the MetaHuman heads that faces.py made on the people of a scene, and lets them move as Blender said."""
import array
import importlib
import json
import os

import unreal

import headfit
import people
import scene
from looks import put, tools

for module in (headfit, people):
    importlib.reload(module)  # a live editor keeps the old module between runs

FPS = 30
NUMBERS = 7  # for each bone of a face: its shift and its turn, w first
FOLLOWS = {'Beards': 'FACIAL_C_Jaw', 'Eyebrows': 'FACIAL_C_Forehead'}  # hair that goes along with a part of the face. All other hair hangs on the head
library = unreal.EditorAssetLibrary


def about(name):
    """What faces.py wrote about a head."""
    path = os.path.join(people.ABOUT, f'{name}.json')
    if not os.path.exists(path) or not library.does_asset_exist(head_path(name)):
        raise RuntimeError(f'{name} has no head yet: run faces.py first, see docs/unreal.md')
    with open(path) as file:
        known = json.load(file)
    if 'spine_04' not in known['bones']:  # heads made before the chest could be narrowed do not have it
        raise RuntimeError(f'the head of {name} was made by an older faces.py: run faces.py again for {name}, see docs/unreal.md')
    return known


def head_path(name):
    return f'{people.GAME}/{name}/{name}_Head'


def drop_motion(name, target):
    """Deletes the animation of a head, if there is one. Without it, put_heads leaves the person his own head."""
    path = f'{target}/{name}_head'
    if library.does_asset_exist(path) and not library.delete_asset(path):
        raise RuntimeError(f'could not delete {path}')
    return path


def face_moves(file):
    """How each bone of the face moves, frame by frame, as face_life.py wrote it."""
    about_face = file.replace('.head.json', '.face.json')
    if not os.path.exists(about_face):
        raise RuntimeError(f'{about_face} is missing: run unreal/Models/face_life.py first')
    with open(about_face) as source:
        known = json.load(source)
    numbers = array.array('f')
    with open(file.replace('.head.json', '.face.bin'), 'rb') as source:
        numbers.frombytes(source.read())
    bones, frames = known['bones'], known['frames']
    if len(numbers) != len(bones) * frames * NUMBERS:
        raise RuntimeError(f'{file}: the face has {len(numbers)} numbers for {len(bones)} bones and {frames} frames')
    return bones, frames, numbers


def bones_of(head):
    rest = unreal.SkeletonModifier()
    if not rest.set_skeletal_mesh(head):
        raise RuntimeError(f'cannot read the bones of {head.get_path_name()}')
    return rest


def from_feet(head, bone):
    """Where a bone rests, as headfit.py writes a move."""
    at = bones_of(head).get_bone_transform(bone, True)
    q, shift = at.rotation, at.translation
    return (q.w, q.x, q.y, q.z), (shift.x, shift.y, shift.z), 1.0


def move_face(control, head, file, frames):
    """Adds the face to the animation of a head."""
    bones, count, numbers = face_moves(file)
    if count != frames:
        raise RuntimeError(f'{file}: the face has {count} frames and the head {frames}: run face_life.py again')
    rest = bones_of(head)
    row, one = len(bones) * NUMBERS, unreal.Vector(1, 1, 1)
    for k, bone in enumerate(bones):
        still = rest.get_bone_transform(bone, False)
        at, q = still.translation, still.rotation
        turn = (q.w, q.x, q.y, q.z)
        shifts, turns = [], []
        for start in range(k * NUMBERS, len(numbers), row):
            x, y, z, *own = numbers[start:start + NUMBERS]
            w, i, j, l = headfit.times(turn, own)
            shifts.append(unreal.Vector(at.x + x, at.y + y, at.z + z))
            turns.append(unreal.Quat(i, j, l, w))
        control.add_bone_curve(bone)
        if not control.set_bone_track_keys(bone, shifts, turns, [one] * count):
            raise RuntimeError(f'could not move {bone}')


def import_motion(file, target):
    """Makes the animation of a head from <name>.head.json. It holds the place on the stage too, like the rest of the cast."""
    name = os.path.basename(file).removesuffix('.head.json')
    with open(file) as source:
        ours = json.load(source)
    theirs = about(name)
    look = people.PEOPLE[name]
    rest, seated = theirs['bones'], headfit.seat(theirs, ours, look.get('size', 1.0))
    frames = [headfit.bones(rest, seated, turns, look.get('chest', 1.0)) for turns in ours['frames']]
    path = drop_motion(name, target)
    factory = unreal.AnimSequenceFactory()
    factory.target_skeleton = unreal.load_asset(head_path(name)).get_editor_property('skeleton')
    asset = tools.create_asset(f'{name}_head', target, unreal.AnimSequence, factory)
    control = asset.controller
    control.open_bracket(f'the head of {name}', False)  # one change, or Unreal compresses the whole animation again after every bone
    control.set_frame_rate(unreal.FrameRate(FPS, 1))
    control.set_number_of_frames(unreal.FrameNumber(len(frames) - 1))
    for bone in frames[0]:
        moves = [frame[bone] for frame in frames]
        control.add_bone_curve(bone)
        done = control.set_bone_track_keys(bone, [unreal.Vector(*shift) for _, shift, _ in moves],
                                           [unreal.Quat(x, y, z, w) for (w, x, y, z), _, _ in moves], [unreal.Vector(s, s, s) for _, _, s in moves])
        if not done:
            raise RuntimeError(f'could not move the {bone} bone of {name}')
    move_face(control, unreal.load_asset(head_path(name)), file, len(frames))
    control.close_bracket(False)
    if not library.save_loaded_asset(asset):  # without it the person would stand there without a head
        raise RuntimeError(f'could not save {path}')
    unreal.log(f'MOVED {path}: {len(frames)} frames, head at {seated[2]:.3f} of its size')


def put_heads(folder, stage, heading):
    """The heads whose movement is in this folder, on the stage with the rest of the cast."""
    x, y, z = stage
    for name in people.PEOPLE:
        path = f'{folder}/{name}_head'
        if not library.does_asset_exist(path):
            continue
        motion = unreal.load_asset(path)
        actor = scene.actors.spawn_actor_from_class(unreal.SkeletalMeshActor, unreal.Vector(x * 100, -y * 100, z * 100), unreal.Rotator(0, 0, heading))
        actor.set_actor_label(f'head_{name}')
        actor.tags = ['clock']
        part = actor.skeletal_mesh_component
        part.set_skeletal_mesh_asset(unreal.load_asset(head_path(name)))
        put(part, forced_lod_model=1, bounds_scale=20.0)  # his bones carry him away from where the actor stands
        # Both of these: the first is saved with the level, the second shows it now.
        put(part, animation_mode=unreal.AnimationMode.ANIMATION_SINGLE_NODE, animation_data=unreal.SingleAnimationPlayData(anim_to_play=motion, saved_looping=False, saved_playing=False))
        part.set_animation(motion)
        part.set_position(0.0)
        known = about(name)
        for piece in known['hair']:
            if '/Eyelashes/' not in piece['groom']:  # loose lashes would stay where they are when the eyes close. The head has its own
                put_hair(part, piece, known.get('hair_material'))


def put_hair(head, piece, material):
    kind = piece['groom'].split('/')[-3]
    bone = FOLLOWS.get(kind, 'head')
    (w, x, y, z), shift, scale = headfit.seen_from(from_feet(head.get_skeletal_mesh_asset(), bone), piece['scale'], piece['shift'])
    actor = scene.actors.spawn_actor_from_class(unreal.GroomActor, unreal.Vector())
    actor.set_actor_label(f'hair_{os.path.basename(piece["groom"])}')
    part = actor.get_component_by_class(unreal.GroomComponent)
    part.set_groom_asset(unreal.load_asset(piece['groom']))
    if material:
        for slot, was in enumerate(part.get_materials()):
            if was and was.get_name() in ('MI_Hair', 'MI_Facial_Hair'):  # the other slots are for cheaper hair
                part.set_material(slot, unreal.load_asset(material))
    # Real strands however far off the head is. The cheaper hair has materials without our colours: a grey beard turns dark.
    groups = part.get_editor_property('groom_groups_desc')
    for i in range(len(groups)):
        group = groups[i]
        group.set_editor_property('lod_bias', -7.0)
        groups[i] = group
    # No hair physics: hair that hangs on a bone is left behind when the head moves, and stretches into long streaks.
    physics = part.get_editor_property('simulation_settings')
    solver = physics.get_editor_property('solver_settings')
    solver.set_editor_property('enable_simulation', False)
    put(physics, override_settings=True, solver_settings=solver)
    put(part, groom_groups_desc=groups, simulation_settings=physics)
    put(part, cast_shadow=False)  # by lamplight a beard's shadow falls on itself, and turns it into a black smudge
    rule = unreal.AttachmentRule.KEEP_RELATIVE
    if not actor.root_component.attach_to_component(head, bone, rule, rule, rule, False):
        raise RuntimeError(f'{piece["groom"]} does not stay on the head')
    actor.root_component.set_relative_transform(unreal.Transform(unreal.Vector(*shift), unreal.Quat(x, y, z, w).rotator(), unreal.Vector(*scale)), False, False)
