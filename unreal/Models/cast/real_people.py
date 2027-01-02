"""The realistic people: MakeHuman bodies in simulated wool, on their marks or walking to them."""
import importlib
import math
import os
import time

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

from . import geometry as g
from . import face_rows, real_face
from . import real_cloth as cloth
from . import real_textures as paint
from . import steady
from .real_bake import Take, tidy
from .real_rig import Skeleton
from .timeline import STRIDE_M, Walk, bearing, lerp, moment, smoothstep, turn

MPFB = 'bl_ext.user_default.mpfb'
PRE = 160  # frames in which the clothes settle before the scene starts
LONGEST = 1800  # frames a scene may have: after them the clothes would stand still
CALM_M = 0.0002  # clothes may shake this much in a frame on somebody who stands still
UP = Vector((0, 0, 1))
AWED = {'mouth-open': 0.30, 'eye-left-opened-up': 0.9, 'eye-right-opened-up': 0.9, 'eyebrows-left-inner-up': 0.8, 'eyebrows-right-inner-up': 0.8,
        'eyebrows-left-up': 0.5, 'eyebrows-right-up': 0.5}  # MakeHuman's face shapes for fear and wonder
TRUNK = ('pelvis', 'spine_01', 'spine_02', 'spine_03', 'clavicle_l', 'clavicle_r', 'neck_01')
SEATED = ('seated', 'holding-child', 'on-lap', 'asking', 'teaching', 'marvelling', 'hearing', 'writing')  # the poses of those who do not stand
LIMBS = tuple(f'{n}_{s}' for n in ('upperarm', 'lowerarm', 'thigh', 'calf') for s in 'lr')

NECK = ('spine_03', 'neck_01', 'head')  # the bones that a MetaHuman head follows

# 'face': 'metahuman' leaves the head to Unreal: see unreal/Scripts/heads.py. Without it the MakeHuman head is worn, and 'own' lets that one blink,
# speak and look around: see real_face.py.
LOOKS = {
    'shepherd-elder': {
        'face': 'metahuman',
        'macro': {'age': 0.80, 'muscle': 0.50, 'weight': 0.48, 'height': 0.50}, 'mix': (0.72, 0.14, 0.14),
        'skin': ('old_caucasian_male/old_lightskinned_male_diffuse.png', (0.74, 0.60, 0.49)),
        'beard': ('rehmanpolanski_beard_viking', 'BeardViking.png', (0.62, 0.60, 0.57), 1.0, 1.9), 'brow': (0.55, 0.53, 0.50),
        'tunic': (0.56, 0.47, 0.36), 'hem': 0.13,
        'mantle': (0.27, 0.195, 0.145), 'mantle_trim': (0.46, 0.37, 0.26),
        'veil': (0.68, 0.62, 0.52), 'veil_stripe': None, 'long': 0.60, 'cord': (0.13, 0.10, 0.08),
        'lift': (0.36, 0.20, -0.33, (-0.25, 0.45, 0.85), (-0.1, 0.9, -0.35)), 'late': 0.10,  # where his left hand goes against the light: forward, aside, up from the eyes; its fingers and its palm
    },
    'shepherd-adult': {
        'face': 'metahuman',
        'macro': {'age': 0.56, 'muscle': 0.62, 'weight': 0.45, 'height': 0.56}, 'mix': (0.66, 0.20, 0.14),
        'skin': ('middleage_caucasian_male/middleage_lightskinned_male_diffuse.png', (0.66, 0.51, 0.40)),
        'beard': ('rehmanpolanski_beard_viking', 'BeardViking.png', (0.14, 0.10, 0.08), 1.0, 1.0), 'brow': (0.10, 0.07, 0.06),
        'tunic': (0.43, 0.26, 0.17), 'hem': 0.20, 'slender': True,
        'veil': (0.66, 0.60, 0.49), 'veil_stripe': ((0.42, 0.28, 0.19), [(0.20, 0.23), (0.27, 0.28), (0.70, 0.73), (0.77, 0.78)]), 'long': 0.46, 'cord': (0.22, 0.13, 0.08),
        'lift': (0.21, 0.17, 0.03, (-0.92, 0.0, 0.38), (0.0, 1.0, -0.15)), 'late': 0.0,
    },
    'shepherd-youth': {
        'face': 'metahuman',
        'macro': {'age': 0.275, 'muscle': 0.48, 'weight': 0.42, 'height': 0.50}, 'mix': (0.68, 0.18, 0.14),
        'skin': ('young_caucasian_male/young_lightskinned_male_diffuse.png', (0.70, 0.55, 0.43)),
        'hair': ('short02', 'short02_diffuse.png', (0.17, 0.12, 0.09)), 'brow': (0.10, 0.07, 0.06),
        'tunic': (0.60, 0.54, 0.43), 'trim': (0.34, 0.24, 0.17), 'hem': 0.13, 'slender': True,
        'lift': (0.30, 0.16, -0.12, (-0.55, 0.15, 0.80), (0.0, 1.0, 0.05)), 'late': 0.05,
    },
    'mary': {
        'face': 'metahuman',
        'macro': {'gender': 0.0, 'age': 0.34, 'muscle': 0.42, 'weight': 0.46, 'height': 0.50, 'cupsize': 0.42}, 'mix': (0.66, 0.18, 0.16),
        'skin': ('young_caucasian_female/young_lightskinned_female_diffuse.png', (0.74, 0.58, 0.46)), 'brow': (0.10, 0.07, 0.06),
        'tunic': (0.16, 0.24, 0.36), 'hem': 0.06, 'close': True, 'calm': {'mouth-corner-puller': 0.55, 'eyebrows-left-inner-up': 0.35, 'eyebrows-right-inner-up': 0.35, 'eye-left-slit': 0.25, 'eye-right-slit': 0.25},
        'veil': (0.74, 0.70, 0.62), 'veil_stripe': None, 'long': 0.66, 'veil_cut': {'open_deg': 66, 'full': 1.0, 'hold': 22}, 'cord': None,
        'stoop': 13, 'nod': 24, 'late': 0.0, 'lift': (0.30, 0.16, -0.12, (-0.55, 0.15, 0.80), (0.0, 1.0, 0.05)),
    },
    'joseph': {
        'macro': {'age': 0.62, 'muscle': 0.55, 'weight': 0.50, 'height': 0.58}, 'mix': (0.68, 0.18, 0.14),
        'skin': ('middleage_caucasian_male/middleage_lightskinned_male_diffuse.png', (0.66, 0.55, 0.45)),
        'beard': ('rehmanpolanski_beard_viking', 'BeardViking.png', (0.38, 0.29, 0.22), 1.0, 1.3), 'brow': (0.14, 0.10, 0.08),
        'tunic': (0.44, 0.36, 0.26), 'hem': 0.12, 'flare': 0.25, 'clasped': True, 'calm': {'mouth-corner-puller': 0.5, 'eyebrows-left-inner-up': 0.3, 'eyebrows-right-inner-up': 0.3},
        'mantle': (0.24, 0.15, 0.10), 'mantle_trim': (0.42, 0.33, 0.22),
        'veil': (0.62, 0.54, 0.42), 'veil_stripe': None, 'long': 0.48, 'cord': (0.20, 0.12, 0.08),
        'face': 'metahuman', 'stoop': 14, 'nod': 24, 'late': 0.0, 'lift': (0.21, 0.17, 0.03, (-0.92, 0.0, 0.38), (0.0, 1.0, -0.15)),
    },
}


def service(path, name):
    return getattr(importlib.import_module(f'{MPFB}.services.{path}'), name)


def assets(*parts):
    return os.path.join(os.environ['BLENDER_USER_RESOURCES'], 'mpfb', 'data', *parts)


def keep_points(obj, keep):
    """Deletes all points that are not marked, and leaves pictures and bone weights as they were."""
    mesh = bmesh.new()
    mesh.from_mesh(obj.data)
    bmesh.ops.delete(mesh, geom=[v for v in mesh.verts if not keep[v.index]], context='VERTS')
    mesh.to_mesh(obj.data)
    mesh.free()


def strip(body):
    """Leaves the body itself, without the helper shapes that clothes are fitted to."""
    for mod in [m for m in body.modifiers if m.type == 'MASK']:
        body.modifiers.remove(mod)
    real = body.vertex_groups['body'].index
    keep = np.array([any(e.group == real and e.weight > 0.5 for e in v.groups) for v in body.data.vertices])
    keep_points(body, keep)
    return keep


def expression(targets, body, shares):
    """How far each point of the body moves when the face takes on some of MakeHuman's face shapes."""
    folder = os.path.join(os.path.dirname(importlib.import_module(MPFB).__file__), 'data', 'targets', 'expression', 'units', 'caucasian')
    base, moved = cloth.points(body), np.zeros((len(body.data.vertices), 3))
    if not shares:
        return moved
    for name, share in shares.items():
        targets.load_target(body, os.path.join(folder, f'{name}.target.gz'), weight=0.0, name=name)
        at = np.empty(base.size, np.float32)
        body.data.shape_keys.key_blocks[name].data.foreach_get('co', at)
        moved += (at.reshape(-1, 3) - base) * share
    body.shape_key_clear()
    return moved


def outline(flat):
    """The convex outline of points in a plane, counterclockwise."""
    ordered = sorted(map(tuple, flat))

    def half(run):
        out = []
        for p in run:
            while len(out) > 1 and (out[-1][0] - out[-2][0]) * (p[1] - out[-2][1]) <= (out[-1][1] - out[-2][1]) * (p[0] - out[-2][0]):
                out.pop()
            out.append(p)
        return out[:-1]

    return half(ordered) + half(reversed(ordered))


def even(loop, count):
    """The same closed line with evenly spaced points."""
    p = np.array([*loop, loop[0]])
    at = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
    want = np.linspace(0, at[-1], count, endpoint=False)
    return np.stack([np.interp(want, at, p[:, k]) for k in range(p.shape[1])], -1)


class Figure:
    """One person, built and clothed at the origin, facing -y, and set on the mark when recorded. Who walks in
    does it on the spot first; the recording moves the steps over the ground."""

    STRIDE_M, GRIP = STRIDE_M, 1.0  # the length of two steps, and how much the clothes cling, where 1 is coarse wool
    BOW, NOD = 16, 18  # how far somebody who walked in bends over and looks down to what he came for, in degrees
    APART = 0.78  # how far from the middle he sets his feet, where 1 is right under his hips
    GROWN = 1  # a child is dressed this much larger than life, because the clothes are cut for grown people

    def __init__(self, member, light_at, floor, look, folder):
        self.member, self.look, self.folder, self.name = member, look, folder, member['id']
        self.floor, self.seated = floor, member['pose'] in SEATED
        self.holds_child = member['pose'] == 'holding-child'
        self.staff = member['pose'] == 'leaning-on-staff'
        self.yaw = -math.radians(turn(0, bearing(member['at'], light_at) - member['facing_deg'], 1))
        self.phase = {'elder': 0.0, 'younger': 2.1, 'youth': 4.0}.get(self.name, 1.0)
        self.materials, self.worn, self.unseen, self.turns = {}, [], [], []
        self.walk = Walk(member)
        self.walk.stride = self.STRIDE_M
        x, y = member['at']
        self.place = Matrix.Translation((x, y, floor(x, y))) @ Matrix.Rotation(math.pi - math.radians(member['facing_deg']), 4, 'Z')
        self._person()
        self._clothes()

    # -- the body -----------------------------------------------------------------------------

    def material(self, name, spec):
        self.materials[name] = spec
        return bpy.data.materials.get(name) or bpy.data.materials.new(name)

    def wear(self, obj, material):
        obj.data.materials.clear()
        obj.data.materials.append(material)
        obj.data.polygons.foreach_set('material_index', [0] * len(obj.data.polygons))
        self.worn.append(obj)
        return obj

    def _person(self):
        human, targets = service('humanservice', 'HumanService'), service('targetservice', 'TargetService')
        macro = targets.get_default_macro_info_dict()
        macro.update({'gender': 1.0, **self.look['macro']})
        macro['race'] = dict(zip(('caucasian', 'african', 'asian'), self.look['mix']))
        body = human.create_human(macro_detail_dict=macro)
        for shape, share in self.look.get('shape', {}).items():
            targets.load_target(body, os.path.join(os.path.dirname(importlib.import_module(MPFB).__file__), 'data', 'targets', f'{shape}.target.gz'), weight=share, name=os.path.basename(shape))
        targets.bake_targets(body)
        rig = human.add_builtin_rig(body, 'game_engine')

        def asset(kind, path):
            return human.add_mhclo_asset(assets(*path), body, asset_type=kind, subdiv_levels=0)

        eyes = asset('Eyes', ('eyes', 'low-poly', 'low-poly.mhclo'))
        brows = asset('Eyebrows', ('eyebrows', 'eyebrow001', 'eyebrow001.mhclo'))
        paint_ = self.folder
        self.eyes = float(cloth.points(eyes)[:, 2].mean())
        # MakeHuman's brown eye has a red iris, so most of its colour goes.
        self.wear(eyes, self.material('eyes', {'colour': paint.tinted(paint_, 'eyes', assets('eyes', 'materials', 'brown_eye.png'), (0.98, 0.88, 0.80), 'eye', 0.15, gray=0.8)['colour'], 'rough': 0.15, 'kind': 'eye'}))
        self.wear(brows, self.material(f'brow_{self.name}', paint.tinted(paint_, f'brow_{self.name}', assets('eyebrows', 'eyebrow001', 'eyebrow001.png'), self.look['brow'], 'hair', 0.7, alpha=True, gray=1.0, gain=self.look.get('brow_gain', 2.0))))
        if 'beard' in self.look:
            folder, picture, tint, gray, gain = self.look['beard']
            beard = asset('Clothes', ('clothes', folder, f'{folder}.mhclo'))
            beard.vertex_groups.clear()  # it came with weights for the neck too, which tear it when he looks up
            cloth.group(beard, 'head', np.ones(len(beard.data.vertices)))
            self.wear(beard, self.material(f'beard_{self.name}', paint.tinted(paint_, f'beard_{self.name}', assets('clothes', folder, picture), tint, 'hair', 0.75, alpha=True, gray=gray, gain=gain)))
        if 'hair' in self.look:
            folder, picture, tint = self.look['hair']
            hair = asset('Hair', ('hair', folder, f'{folder}.mhclo'))
            self.wear(hair, self.material(f'hair_{self.name}', paint.tinted(paint_, f'hair_{self.name}', assets('hair', folder, picture), tint, 'hair', 0.7, alpha=True, gray=1.0, gain=2.4)))
        features = list(self.worn)
        wonder, calm = expression(targets, body, AWED), expression(targets, body, self.look.get('calm', {}))
        moves = {name: expression(targets, body, shapes) * self.GROWN for name, shapes in face_rows.SHAPES.items()} if self.look.get('face') == 'own' else {}
        real = strip(body)
        if self.GROWN != 1:
            wonder, calm = wonder * self.GROWN, calm * self.GROWN
            for thing in (body, rig, *features):
                thing.data.transform(Matrix.Scale(self.GROWN, 4))
            self.eyes *= self.GROWN
        self.rig, self.body = rig, body
        rig.animation_data_clear()
        self.bones = Skeleton(rig)
        self.points = cloth.points(body)
        self._masks()
        skin = body.copy()
        skin.data = body.data.copy()
        bpy.context.scene.collection.objects.link(skin)
        keep_points(skin, self.bare)
        picture, tint = self.look['skin']
        base = cloth.points(skin) + calm[real][self.bare]
        skin.data.vertices.foreach_set('co', base.ravel())
        skin.shape_key_add(name='Basis')
        self.wonder_key = skin.shape_key_add(name='wonder')
        self.wonder_key.data.foreach_set('co', (base + wonder[real][self.bare]).ravel())
        self.skin = self.wear(skin, self.material(f'skin_{self.name}', paint.tinted(paint_, f'skin_{self.name}', assets('skins', *picture.split('/')), tint, 'skin', 0.55)))
        if moves:
            self.face_keys = real_face.add_keys(self.skin, brows, eyes, {name: off[real][self.bare] for name, off in moves.items()})
        if self.look.get('face') == 'metahuman':
            self._leave_head_to_unreal(features)

    def _leave_head_to_unreal(self, features):
        """Takes off his MakeHuman head. The cloth still rests on it, so it stays as a shape that nobody sees."""
        limbs = self.skin.copy()
        limbs.data = self.skin.data.copy()
        limbs.name = f'{self.name}-limbs'
        bpy.context.scene.collection.objects.link(limbs)
        limbs.shape_key_clear()
        keep_points(limbs, ~self.near_head[self.bare])
        self.worn = [obj for obj in self.worn if obj not in [*features, self.skin]] + [limbs]
        self.unseen = [self.skin]

    def joint(self, bone):
        return self.bones.rest[bone].to_translation()

    def _masks(self):
        """Which points are trunk, skull, and skin that the clothes leave bare."""
        at, body = self.points, self.body
        part = {body.vertex_groups[i].name: i for i in range(len(body.vertex_groups))}

        def weight(names):
            wanted = {part[n] for n in names if n in part}
            return np.array([sum(e.weight for e in v.groups if e.group in wanted) for v in body.data.vertices])

        self.trunk = (weight(TRUNK) + weight(('thigh_l', 'thigh_r')) > 0.6) & (np.abs(at[:, 0]) < self.joint('upperarm_l').x * 1.02)
        self.skull = weight(('head',)) > 0.6
        neck = self.joint('neck_01')
        bare = weight(('head',)) > 0.05
        bare |= (np.hypot(at[:, 0] / 0.105, (at[:, 1] - neck.y + 0.02) / 0.12) < 1) & (at[:, 2] > neck.z - 0.16)
        self.near_head = bare.copy()
        bare |= at[:, 2] < self.joint('calf_l').z * (1.0 if self.seated else 0.80)
        for s in 'lr':
            t, far = cloth.along(at, self.joint(f'lowerarm_{s}'), self.joint(f'hand_{s}'))
            outside = np.abs(at[:, 0]) > self.joint('upperarm_l').x
            bare |= (far < 0.2) & (t > 0.42) & outside
            if self.look.get('slender'):  # the whole arm, so that no gap in the cloth shows an arm that is not there
                bare |= (far < 0.2) & outside
                t, far = cloth.along(at, self.joint(f'upperarm_{s}'), self.joint(f'lowerarm_{s}'))
                bare |= (far < 0.2) & (t > 0.1) & outside
        self.bare = bare

    # -- the clothes --------------------------------------------------------------------------

    def _clothes(self):
        look, name = self.look, self.name
        weave = paint.weave(self.folder, f'tunic_{name}', look['tunic'], seed=len(name), **({'threads': look['threads']} if 'threads' in look else {}))
        wool = self.material(f'tunic_{name}', {**weave, 'kind': 'shining'} if look.get('shines') else weave)
        leather = self.material('leather', paint.grain(self.folder, 'leather', (0.24, 0.145, 0.085), 40, 0.6, 'leather', 30, 20, 1.5))
        self.core = cloth.plain_copy(self.body, 0.16)
        if look.get('light_hands'):
            self._without_hands(self.core)
        self._bones(self.core)
        cloth.solid(self.core, 0.012, 8.0 * self.GRIP)
        self.floor_parts = self._ground()
        self.layers = []  # what lies on what: the outer thing, the inner thing, the gap, and how deep it may have sunk in
        tunic, waist = cloth.tunic(f'{name}-tunic', self, wool, hem=look['hem'], flare=look.get('flare', 0.31))
        cloth.flat_uv(tunic)
        if 'trim' in look:
            band = self.material(f'trim_{name}', paint.weave(self.folder, f'trim_{name}', look['trim'], seed=9))
            cloth.trim(tunic, band, [(look['hem'] + 0.04, look['hem'] + 0.08), (look['hem'] + 0.11, look['hem'] + 0.13)])
        cloth.share_weights(tunic, self.body, TRUNK + LIMBS)
        held = cloth.cinch(tunic, waist, self)
        p, neck = cloth.points(tunic), self.joint('neck_01')
        collar = np.clip(1 - (np.hypot(p[:, 0], p[:, 1] - neck.y) - 0.105) / 0.02, 0, 1) * (p[:, 2] > neck.z - 0.08)
        lap = 0.40 * np.clip((waist - 0.12 - p[:, 2]) / 0.20, 0, 1) if self.seated else 0.0  # keeps his skirt over his knees
        cloth.group(tunic, 'pin', np.maximum.reduce([held, collar, self._cuffs(p) * 0.6, self._sleeves(p), np.zeros(len(p)) + lap]))
        self.room = {tunic.name: cloth.at_throat(p, neck) * look['throat']} if 'throat' in look else {}
        self.belt_key = tunic.data.shape_keys.key_blocks['belt']
        self._bones(tunic)
        cloth.hang(tunic, 'pin', (1, PRE + LONGEST), [self.core, *self.floor_parts], friction=6.0 * self.GRIP)
        self.worn.append(tunic)
        self.outermost = tunic
        self.layers.append((tunic, self.skin, 0.004, 0.03))

        a, m, d = cloth.belt_line(self, waist, 0.020)
        girdle = self.material(f'belt_{name}', paint.weave(self.folder, f'belt_{name}', look['belt'], seed=5)) if 'belt' in look else leather
        belt = cloth.cord(f'{name}-belt', (a, m, d), waist, 0.006, girdle, tall=3.4)
        cloth.flat_uv(belt, 0.1)
        cloth.share_weights(belt, self.body, TRUNK)
        self._bones(belt)
        self.worn.append(belt)
        self._sandals(leather)
        if 'mantle' in look:
            self._mantle()
        if 'veil' in look:
            self._veil()
        if self.staff:
            self._staff()

    def _without_hands(self, obj):
        """For somebody whose hands lie on her own clothes: the cloth would cling to them and be pulled along."""
        hands = {g.index for g in obj.vertex_groups if g.name.startswith(('hand_', 'thumb_', 'index_', 'middle_', 'ring_', 'pinky_'))}
        keep_points(obj, np.array([sum(e.weight for e in v.groups if e.group in hands) < 0.3 for v in obj.data.vertices]))

    def _cuffs(self, p):
        """1 at the ends of the sleeves: they are held a little, so that the sleeves do not ride up."""
        out, near = np.zeros(len(p)), 0.13 if self.look.get('light_hands') else 0.2  # a wide skirt comes close to the wrists
        for s in 'lr':
            t, far = cloth.along(p, self.joint(f'lowerarm_{s}'), self.joint(f'hand_{s}'))
            out = np.maximum(out, (far < near) * np.clip((t - 0.55) / 0.2, 0, 1))
        return out

    def _sleeves(self, p):
        """Slender arms slip through loose cloth when they bend far, so there the sleeves follow the arms more closely."""
        out = np.zeros(len(p))
        if not any(self.look.get(k) for k in ('close', 'clasped', 'slender')):
            return out
        for s in 'lr':
            for a, b in (('upperarm', 'lowerarm'), ('lowerarm', 'hand')):
                t, far = cloth.along(p, self.joint(f'{a}_{s}'), self.joint(f'{b}_{s}'))
                out = np.maximum(out, 0.5 * (far < 0.16) * (np.abs(p[:, 0]) > self.joint(f'upperarm_{s}').x * (1 if s == 'l' else -1)) * (t > 0) * (t < 1.1))
        return out

    def _bones(self, obj):
        mod = obj.modifiers.new('Armature', 'ARMATURE')
        mod.object = self.rig

    def _on_head(self, obj):
        cloth.group(obj, 'head', np.ones(len(obj.data.vertices)))
        self._bones(obj)

    def _padding(self):
        """The body below the neck, thicker by what is worn under the outer cloth. Cheaper to rest on than the cloth itself."""
        name = f'{self.name}-padding'
        if name in bpy.data.objects:
            return bpy.data.objects[name]
        padding = self.core.copy()
        padding.data = self.core.data.copy()
        padding.name = name
        bpy.context.scene.collection.objects.link(padding)
        keep_points(padding, cloth.points(padding)[:, 2] < self.joint('neck_01').z - 0.01)
        padding.collision.thickness_outer = 0.042 if 'mantle' in self.look else 0.026
        return padding

    def _mantle(self):
        look, name, neck = self.look, self.name, self.joint('neck_01')
        wool = self.material(f'mantle_{name}', paint.weave(self.folder, f'mantle_{name}', look['mantle'], threads=80, seed=33))
        hem = look.get('mantle_hem', 0.34)
        mantle = cloth.mantle(f'{name}-mantle', self, wool, hem=hem)
        cloth.flat_uv(mantle, 0.35)
        band = self.material(f'trim_{name}', paint.weave(self.folder, f'trim_{name}', look['mantle_trim'], threads=80, seed=34))
        cloth.trim(mantle, band, [(hem + 0.06, hem + 0.13), (hem + 0.16, hem + 0.18)])
        cloth.share_weights(mantle, self.body, TRUNK + LIMBS)
        p = cloth.points(mantle)
        collar = np.clip(1 - (np.hypot(p[:, 0], p[:, 1] - neck.y) - 0.135) / 0.03, 0, 1) * (p[:, 2] > neck.z - 0.10) * (p[:, 1] > neck.y - 0.03)
        cloth.group(mantle, 'pin', collar)
        self._bones(mantle)
        cloth.hang(mantle, 'pin', (1, PRE + LONGEST), [self._padding(), *self.floor_parts], mass=0.5, bend=4.0)
        self.worn.append(mantle)
        self.layers.append((mantle, self.outermost, 0.016, 0.17, bool(look.get('mantle_hem'))))
        self.outermost = mantle

    def _veil(self):
        look, name = self.look, self.name
        wool = self.material(f'veil_{name}', paint.weave(self.folder, f'veil_{name}', look['veil'], look['veil_stripe'], threads=140, seed=20 + len(name)))
        crown, veil, held, line = cloth.head_cloth(f'{name}-veil', self, wool, long=look['long'], **look.get('veil_cut', {}))
        for piece in (crown, veil):
            cloth.flat_uv(piece)
            self._on_head(piece)
            self.worn.append(piece)
        cloth.group(veil, 'pin', held)
        cloth.hang(veil, 'pin', (1, PRE + LONGEST), [self.core, self._padding()], mass=0.25, bend=0.6)
        self.layers.append((veil, self.skin, 0.006, 0.05))
        if 'cap_band' not in look:  # the short flap of a cap hangs free of the shoulders
            self.layers.append((veil, self.outermost, 0.010, 0.09))
        if not look['cord']:
            return
        rope = self.material(f'cord_{name}', paint.grain(self.folder, f'cord_{name}', look['cord'], 60, 0.95, 'cloth', 40, 40, 2.0))
        a, m, d, brow = line
        band = cloth.cord(f'{name}-cord', (a + 0.006, m, d + 0.006), brow + 0.004, 0.008, rope, tall=1.0, turns=30)
        cloth.flat_uv(band, 0.1)
        self._on_head(band)
        self.worn.append(band)

    def _sandals(self, leather):
        """A sole under each foot and two straps over it, shaped from the foot itself."""
        for s in 'lr':
            side = 1 if s == 'l' else -1
            ankle = self.joint(f'foot_{s}')
            foot = self.points[(self.points[:, 0] * side > 0) & (self.points[:, 2] < ankle.z + 0.02)]
            low = foot[foot[:, 2] < 0.03]
            edge = even(outline(low[:, :2]), 36)
            mid = edge.mean(0)
            edge = mid + (edge - mid) * 1.05
            verts, faces, n = [], [], len(edge)
            for z, grow in ((0.003, 0.97), (-0.002, 1.0), (-0.012, 1.0), (-0.014, 0.97)):
                verts += [(*(mid + (e - mid) * grow), z) for e in edge]
            for j in range(3):
                faces += [(j * n + k, (j + 1) * n + k, (j + 1) * n + (k + 1) % n, j * n + (k + 1) % n) for k in range(n)]
            faces += [tuple(range(n)), tuple(reversed(range(3 * n, 4 * n)))]
            parts = [(verts, faces)]
            front, back = foot[:, 1].min(), foot[:, 1].max()
            for t, lean in ((0.28, 0.10), (0.55, 0.25)):
                y = front + (back - front) * t
                cut = foot[np.abs(foot[:, 1] + lean * foot[:, 2] - y) < 0.012]
                ring = even(outline(cut[:, [0, 2]]), 26)
                centre = ring.mean(0)
                strap, bands = [], ((-0.011, 0.002), (-0.011, 0.006), (0.011, 0.006), (0.011, 0.002))
                for dy, lift in bands:
                    for x, z in ring:
                        out = np.array([x, z]) - centre
                        x1, z1 = np.array([x, z]) + out / np.linalg.norm(out) * lift
                        strap.append((x1, y - lean * z1 + dy, z1))
                m = len(ring)
                parts.append((strap, [(j * m + k, j * m + (k + 1) % m, (j + 1) % 4 * m + (k + 1) % m, (j + 1) % 4 * m + k) for j in range(4) for k in range(m)]))
            sandal = cloth.mesh_object(f'{self.name}-sandal-{s}', g.merge(*parts), leather)
            cloth.flat_uv(sandal, 0.1)
            cloth.share_weights(sandal, self.body, (f'foot_{s}', f'ball_{s}'))
            self._bones(sandal)
            self.worn.append(sandal)

    def _staff(self):
        """His staff stands on the ground beside his right foot and leans in to his hand."""
        wood = self.material('wood', paint.grain(self.folder, 'wood', (0.30, 0.20, 0.12), 50, 0.75, 'wood', 60, 3))
        self.foot_of_staff = Vector((-0.40, -0.34, self.below(-0.40, -0.34) - 0.02))
        self.top_of_staff = Vector((-0.33, -0.30, 1.72))
        up, wave = self.top_of_staff - self.foot_of_staff, (0, 0.006, -0.005, 0.004, 0.009, -0.004, 0.003, 0)
        path = [(*(self.foot_of_staff + up * (k / 7) + Vector((w, -w * 0.6, 0))), 0.0135 + 0.004 * k / 7) for k, w in enumerate(wave)]
        path.append((*(self.top_of_staff + Vector((0, 0, 0.02))), 0.010))
        staff = cloth.mesh_object(f'{self.name}-staff', g.tube(path, 14), wood)
        cloth.flat_uv(staff, 0.2)
        self.worn.append(staff)

    # -- the ground ---------------------------------------------------------------------------

    def below(self, x, y):
        """Height of the ground under a point beside the figure, seen from his mark."""
        at = self.place @ Vector((x, y, 0))
        return self.floor(at.x, at.y) - self.place.translation.z

    def _ground(self):
        n, gap = 25, 0.12
        verts = [((i - n // 2) * gap, (j - n // 2) * gap, 0) for j in range(n) for i in range(n)]
        verts = [(x, y, self.below(x, y)) for x, y, _ in verts]
        ground = cloth.mesh_object('ground', (verts, [(j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i) for j in range(n - 1) for i in range(n - 1)]))
        cloth.solid(ground, 0.008)
        if self.holds_child:
            self._bench()
        elif self.seated:
            self._log()  # his skirt does not rest on it: caught between him and the log, it would be pulled up over his knees
        return [ground]

    def _bench(self):
        """A plain wooden bench, as high as the log."""
        wood = self.material('bark', paint.grain(self.folder, 'bark', (0.27, 0.19, 0.12), 70, 0.85, 'wood', 26, 5, 3.0))
        parts = [g.box((1.0, 0.34, 0.045), (0, 0.07, 0.255))] + [g.box((0.055, 0.28, 0.27), (x, 0.07, -0.01)) for x in (-0.40, 0.40)]
        bench = cloth.mesh_object(f'{self.name}-bench', g.merge(*parts), wood)
        bench.data.polygons.foreach_set('use_smooth', [False] * len(bench.data.polygons))
        cloth.flat_uv(bench, 0.5)
        self.worn.append(bench)

    def _log(self):
        """A piece of an olive trunk to sit on."""
        bark = self.material('bark', paint.grain(self.folder, 'bark', (0.27, 0.215, 0.16), 70, 0.95, 'wood', 26, 5, 9.0))
        wobble = np.random.default_rng(4).uniform(-1, 1, 9)
        path = [(-0.46 + 0.92 * k / 8, 0.06 + 0.012 * wobble[k], 0.145 + 0.008 * wobble[8 - k], 0.155 + 0.012 * wobble[(k * 3) % 9]) for k in range(9)]
        log = cloth.mesh_object(f'{self.name}-log', g.tube(path, 26), bark)
        cloth.flat_uv(log, 0.5)
        self.worn.append(log)

    # -- the pose -----------------------------------------------------------------------------

    def level(self, name, yaw=0.0, pitch=0.0):
        """Sets a bone as it was at rest, turned by some degrees."""
        carried = (self.bones.carried(name).to_3x3() @ self.bones.rest[name].to_3x3().inverted()).to_quaternion()
        self.bones.pose[name] = Quaternion(UP, math.radians(yaw)) @ Quaternion((1, 0, 0), math.radians(pitch)) @ carried.inverted()

    def arm(self, side, wrist, elbow, fingers, palm, curl, thumb=10):
        self.bones.limb(f'upperarm_{side}', f'lowerarm_{side}', f'hand_{side}', wrist, elbow)
        self.bones.hand(side, fingers, palm)
        self.bones.curl(side, curl, thumb)

    def awe(self, m):
        """His own share of the awe, because they do not all start at the same moment."""
        late = self.look['late']
        return min(max((m.awe - late) / (0.9 - late), 0), 1)

    def pose(self, m):
        """Breathes and shifts his weight at rest; with awe he turns to the light, leans away and lifts an arm."""
        b, awe = self.bones, self.awe(m)
        breath, sway = math.sin(1.7 * m.time + self.phase), math.sin(0.55 * m.time + self.phase)
        stride, pace = self.walk.step(m)
        beat = math.tau * stride
        b.clear()
        if self.seated:
            b.shift = Vector((0, 0.06, 0.415 - self.joint('pelvis').z))
        else:
            b.shift = Vector((0.018 * (1 - awe) * (1 if self.staff else -1) + 0.004 * sway, 0.03 * awe, -0.022 - 0.02 * awe))
            b.shift += Vector((0.012 * math.sin(beat), 0, -0.030 + 0.016 * math.cos(2 * beat))) * pace
        yaw = self.yaw * (0.80 if self.seated else 0.92) * awe
        shares = {'pelvis': 0.0 if self.seated else 0.22, 'spine_01': 0.14, 'spine_02': 0.16, 'spine_03': 0.16, 'neck_01': 0.12, 'head': 0.20}
        stoop = self.look.get('stoop') or {'elder': 12, 'younger': 3, 'youth': 16}.get(self.name, 4)
        if self.walk.long:
            stoop = lerp(self.BOW, 7, pace)  # he bows a little to what he came for
        lean = lerp(stoop, -9, awe) + 0.6 * breath
        down = self.look.get('nod') or {'elder': 4, 'younger': 7, 'youth': -4}.get(self.name, 0)
        if self.walk.long:
            down = lerp(self.NOD, 2, pace)
        nod = lerp(down + 1.5 * sway, -8, awe)
        glance = (1 - awe) * math.radians(9) * math.sin(0.6 * m.time + self.phase)
        facing = 0.0
        for bone, share in shares.items():
            facing += yaw * share
            b.turn(bone, UP, math.degrees(yaw * share) + (4 * pace * math.sin(beat) * {'pelvis': 1, 'spine_02': -1, 'spine_03': -1}.get(bone, 0)))
            across = Quaternion(UP, facing) @ Vector((1, 0, 0))
            if bone.startswith('spine'):
                b.turn(bone, across, lean / 3)
            if bone in ('neck_01', 'head'):
                b.turn(bone, across, nod / 2 - (lean * 0.35 if awe < 1 else 0) * (1 - awe))
                b.turn(bone, UP, math.degrees(glance) / 2)
        for s, side in (('l', 1), ('r', -1)):
            self._leg(s, side, (stride + (0 if side > 0 else 0.5)) % 1, pace)
            b.turn(f'clavicle_{s}', Vector((0, 1, 0)), -side * (0.8 * breath + 5 * awe))
        self._arms(awe, breath, pace * math.sin(beat))

    def _leg(self, s, side, phase=0.0, pace=0.0):
        """Puts a foot on its mark. In a step it stands for 0.6 of the stride, moving back under him, and then swings forward."""
        ankle = self.joint(f'foot_{s}')
        if self.seated:
            x, y = side * (0.13 if side > 0 else 0.17), (-0.40 if side > 0 else -0.52)
            if self.look.get('close'):  # she sits with her knees together
                x, y = side * 0.075, (-0.33 if side > 0 else -0.37)
        else:
            x, y = ankle.x * self.APART, ankle.y + (-0.10 if side > 0 else 0.03)
        swing = max(0.0, (phase - 0.6) / 0.4)
        ahead = lerp(0.5, -0.5, phase / 0.6) if phase < 0.6 else lerp(-0.5, 0.5, smoothstep(swing))
        y, lift = lerp(y, ankle.y - ahead * 0.6 * self.walk.stride, pace), 0.085 * math.sin(math.pi * swing) * pace
        target = Vector((x, y, ankle.z + self.below(x, y - 0.06) + 0.014 + lift))
        self.bones.limb(f'thigh_{s}', f'calf_{s}', f'foot_{s}', target, (side * (0.45 if self.seated and not self.look.get('close') else 0.12), -1, 0.1))
        self.level(f'foot_{s}', side * 8, pace * (18 * math.sin(math.pi * swing) - 10 * max(0.0, ahead - 0.3)))

    def _arms(self, awe, breath, swing=0.0):
        """The left arm goes up against the light; the right one holds on."""
        b = self.bones
        raised = smoothstep(awe)
        to_light = Quaternion(UP, self.yaw) @ Vector((0, -1, 0))
        left = UP.cross(to_light)  # his left when he faces the light
        eyes = b.head('head') + Vector((0, 0, 0.09))
        reach, aside, high, fingers, palm = self.look['lift']
        lifted = eyes + to_light * reach + left * aside + UP * high
        lifted_fingers = (left * fingers[0] + to_light * fingers[1] + UP * fingers[2]).normalized()
        lifted_palm = (left * palm[0] + to_light * palm[1] + UP * palm[2]).normalized()
        if self.seated:
            knees = [b.head(f'calf_{s}') for s in 'lr']
            rest = knees[0] + Vector((0.0, 0.10, 0.105))
            calm = (Vector((-0.1, -1, -0.45)), Vector((0, -0.4, -1)))
            hold = (knees[1] + Vector((0.01, 0.08, 0.13)), Vector((-0.6, 0.6, -0.4)), Vector((0.15, -1, -0.45)), Vector((0, -0.4, -1)), 12)
            if self.look.get('close'):  # one hand on the edge of the manger, the other in her lap
                lap = b.head('pelvis').lerp((knees[0] + knees[1]) / 2, 0.62) + Vector((0, 0, 0.115))
                rest, calm = Vector((0.06, -0.50 + 0.004 * breath, 0.60)), (Vector((-0.1, -1, -0.12)), Vector((-0.1, -0.1, -1)))
                hold = (lap + Vector((-0.05, 0, 0)), Vector((-0.6, 0.5, -0.5)), Vector((0.8, -0.6, -0.1)), Vector((0, -0.1, -1)), 16)
            if self.holds_child:  # one hand on each side of the child
                rest, calm = Vector((0.150, -0.27, 0.62 + 0.003 * breath)), (Vector((-0.45, -1, -0.10)), Vector((-1, 0.35, 0.1)))
                hold = (Vector((-0.150, -0.28, 0.585 + 0.003 * breath)), Vector((-0.7, 0.4, -0.4)), Vector((0.45, -1, -0.10)), Vector((1, 0.35, 0.1)), 14)
        else:
            shoulder = b.head('upperarm_l')
            rest = shoulder + Vector((0.10, -0.09 + 0.006 * breath + 0.13 * swing, -0.50 + 0.03 * abs(swing)))
            calm = (Vector((0.02, -0.28, -1)), Vector((-1, 0.25, 0)))
            shoulder = b.head('upperarm_r')
            hold = (shoulder + Vector((-0.10, -0.12 - 0.13 * swing, -0.49 + 0.07 * raised)), Vector((-0.5, 0.8, 0)), Vector((-0.05, -0.35 - 0.5 * raised, -1)), Vector((1, 0.2, 0)), 14 + 14 * raised)
        if self.look.get('clasped'):  # his hands lie in each other before him
            chest = (b.head('upperarm_l') + b.head('upperarm_r')) / 2
            rest, calm = chest + Vector((0.075, -0.27, -0.33 + 0.005 * breath)), (Vector((-1, -0.35, -0.1)), Vector((0, 0.9, 0.5)))
            hold = (chest + Vector((-0.075, -0.255, -0.335 + 0.005 * breath)), Vector((-0.8, 0.5, -0.5)), Vector((1, -0.35, -0.1)), Vector((0, 0.9, 0.5)), 20)
        middle = rest.lerp(lifted, 0.5) + to_light * 0.12 + left * 0.06
        wrist = rest.lerp(middle, raised).lerp(middle.lerp(lifted, raised), raised)
        fingers = calm[0].normalized().lerp(lifted_fingers, raised)
        palm = calm[1].normalized().lerp(lifted_palm, raised)
        elbow = Vector((0.7, 0.7, -0.2)).lerp(left * 0.8 - UP * 0.8 + to_light * 0.1, raised)
        self.arm('l', wrist, elbow, fingers, palm, lerp(14, 7, raised), lerp(8, 0, raised))
        if self.staff:
            line = (self.top_of_staff - self.foot_of_staff).normalized()
            grip = self.foot_of_staff + line * 1.24
            along, palm = Vector((0.35, -0.90, 0.12)).normalized(), Vector((0.93, 0.35, 0)).normalized()
            hold = (grip - along * 0.085 - palm * 0.034, Vector((-0.75, 0.55, -0.7)), along, palm, 58)
        self.arm('r', *hold, thumb=45 if self.staff else 8)

    # -- the recording ------------------------------------------------------------------------

    def record(self, scene, total):
        """Poses him at every frame, lets the clothes follow, and reads everything back on his mark."""
        if total > LONGEST:
            raise ValueError(f'The scene has {total} frames, and clothes move for {LONGEST} only')
        b, still = self.bones, moment(scene, 0)
        self.pose(still)
        first = {n: q.copy() for n, q in b.pose.items()}
        shift = b.shift.copy()
        settle = 100
        for frame in range(1, PRE + 1, 3):
            t = smoothstep((frame - 6) / settle)
            b.clear()
            b.pose = {n: Quaternion().slerp(q, t) for n, q in first.items()}
            b.shift = shift * t
            b.key(frame)
        for frame in range(total):
            self.pose(moment(scene, frame))
            b.key(PRE + 1 + frame)
            self.turns.append(self._turns(moment(scene, frame)))
            self._note(moment(scene, frame))
            self.wonder_key.value = self.awe(moment(scene, frame))
            self.wonder_key.keyframe_insert('value', frame=PRE + 1 + frame)
        self._live(total)
        self.belt_key.value = 0
        self.belt_key.keyframe_insert('value', frame=4)
        self.belt_key.value = 1
        self.belt_key.keyframe_insert('value', frame=40)
        takes = [Take(obj) for obj in (*self.worn, *self.unseen)]
        guides = {obj.name: Take(cloth.guide(obj)) for obj in self.worn if 'Cloth' in obj.modifiers}
        stage = bpy.context.scene
        stage.frame_start, stage.frame_end = 1, PRE + total
        print(f'[cast] {self.name}: ' + ', '.join(f'{o.name} {len(o.data.vertices)}' for o in self.worn), flush=True)
        begin = time.monotonic()
        for frame in range(1, PRE + total + 1):
            stage.frame_set(frame)
            if frame % 50 == 0:
                print(f'[cast] {self.name}: frame {frame} after {time.monotonic() - begin:.0f} s', flush=True)
            if frame <= PRE:
                continue
            graph = bpy.context.evaluated_depsgraph_get()
            for take in (*takes, *guides.values()):
                take.grab(graph)
        by_object = {take.obj.name: take for take in takes}
        tidy(by_object, guides, [(outer.name, inner.name, *room) for outer, inner, *room in self.layers], self.room)
        self._check_calm([(by_object[name], guide) for name, guide in guides.items()])
        self._clear(by_object)
        marks = [self.mark(moment(scene, frame)) for frame in range(total)]
        takes = takes[:len(self.worn)] + self._carried()
        for take in takes:
            take.frames = [at @ spin.T + shift for at, (spin, shift) in zip(take.frames, marks)]
        return takes

    def _check_calm(self, garments):
        """Stops when clothes twitch on somebody who stands still. Measured in the size that the scene shows."""
        for take, guide in garments:
            unrest = steady.unrest(np.array(take.frames) / self.GROWN, np.array(guide.frames) / self.GROWN)
            if unrest is None:
                print(f'[cast] {self.name}: {take.obj.name} is not checked for shaking, as its wearer never stands still', flush=True)
                continue
            print(f'[cast] {self.name}: {take.obj.name} shakes {unrest * 1000:.3f} mm a frame at rest', flush=True)
            if unrest > CALM_M:
                raise ValueError(f'{take.obj.name} shakes {unrest * 1000:.2f} mm a frame at rest, more than {CALM_M * 1000:.2f}')

    def _live(self, total):
        """For a face of his own that moves: called once, when he is posed in every frame."""

    def _note(self, m):
        """For who carries something: called at every frame, when the pose is set."""

    def _clear(self, takes):
        """For who carries something: moves the points of his body, in takes by the name of the thing, that would go through it."""

    def _carried(self):
        """Takes of what somebody carries, as seen from his mark."""
        return []

    def _turns(self, m):
        """How the bones that carry the head have moved since rest, on the stage: a quaternion and a shift each."""
        spin, shift = self.mark(m)
        out = {}
        for bone in NECK:
            moved = Matrix.Translation(shift) @ Matrix(spin).to_4x4() @ self.bones.solve(bone) @ self.bones.rest[bone].inverted()
            out[bone] = [round(float(v), 6) for v in (*moved.to_quaternion(), *moved.to_translation())]
        return out

    def head(self):
        """Where his head is in every frame, for whoever looks at it and for the one that Unreal may put in its place. None without a face that moves. Metres, facing -y."""
        if 'face' not in self.look:
            return None
        skull = self.points[self.skull]
        brow = skull[np.abs(skull[:, 2] - self.eyes - 0.065) < 0.012]
        return {'eyes': self.eyes, 'front': float(brow[:, 1].min()), 'back': float(brow[:, 1].max()), 'frames': self.turns}

    def mark(self, m):
        """Where he stands at a moment, as a rotation and a shift. Before he walks in he is far under the ground."""
        x, y = self.walk.at(m)
        turned = Matrix.Rotation(math.pi - math.radians(self.walk.turned(m)), 3, 'Z')
        height = self.floor(x, y) if self.walk.seen(m) else -90.0
        return np.array(turned, np.float32), np.array((x, y, height), np.float32)
