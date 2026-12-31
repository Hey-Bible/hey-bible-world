"""The realistic people of a crowd: MakeHuman bodies with heads of their own, in light wool that is dyed later."""
import math

import bpy
import numpy as np
from mathutils import Vector

from . import geometry as g
from . import real_cloth as cloth
from . import real_textures as paint
from . import things
from .crowd import BEASTS, CLIPS, STRIDE_M, THINGS, WALKS, OnTheSpot, plan
from .real_beasts import Herd
from .real_bake import Take
from .real_people import Figure
from .real_sheep import Flock
from .real_temple import Person

SOLE_M = 0.014
ROBE, WRAP = (0.80, 0.77, 0.72), (0.84, 0.81, 0.76)
MAN = {'slender': True, 'late': 0.0, 'lift': (0.36, 0.20, -0.33, (-0.25, 0.45, 0.85), (-0.1, 0.9, -0.35)), 'tunic': ROBE, 'veil_stripe': None}
WOMAN = {**MAN, 'close': True, 'hem': 0.06, 'long': 0.66, 'veil': WRAP, 'cord': None, 'veil_cut': {'open_deg': 66, 'full': 1.0, 'hold': 22}}

LOOKS = {
    'elder': {
        **MAN, 'macro': {'age': 0.80, 'muscle': 0.48, 'weight': 0.50, 'height': 0.50}, 'mix': (0.70, 0.15, 0.15),
        'skin': ('old_caucasian_male/old_lightskinned_male_diffuse.png', (0.70, 0.56, 0.45)),
        'beard': ('rehmanpolanski_beard_viking', 'BeardViking.png', (0.62, 0.60, 0.57), 1.0, 1.9), 'brow': (0.55, 0.53, 0.50), 'brow_gain': 17.0,
        'hem': 0.10, 'mantle': WRAP, 'mantle_trim': (0.30, 0.31, 0.38), 'veil': (0.77, 0.74, 0.67), 'long': 0.52, 'cord': (0.24, 0.20, 0.17),
    },
    'man': {
        **MAN, 'macro': {'age': 0.55, 'muscle': 0.60, 'weight': 0.47, 'height': 0.55}, 'mix': (0.64, 0.21, 0.15),
        'skin': ('middleage_caucasian_male/middleage_lightskinned_male_diffuse.png', (0.62, 0.47, 0.37)),
        'beard': ('rehmanpolanski_beard_viking', 'BeardViking.png', (0.13, 0.10, 0.08), 1.0, 1.0), 'brow': (0.10, 0.07, 0.06),
        'hem': 0.16, 'veil': WRAP, 'long': 0.46, 'cord': (0.22, 0.13, 0.08),
    },
    'merchant': {
        **MAN, 'macro': {'age': 0.64, 'muscle': 0.50, 'weight': 0.60, 'height': 0.57}, 'mix': (0.68, 0.18, 0.14),
        'skin': ('middleage_caucasian_male/middleage_lightskinned_male_diffuse.png', (0.66, 0.53, 0.42)),
        'beard': ('rehmanpolanski_beard_viking', 'BeardViking.png', (0.30, 0.25, 0.21), 1.0, 1.3), 'brow': (0.16, 0.12, 0.10),
        'hem': 0.10, 'mantle': WRAP, 'mantle_trim': (0.46, 0.37, 0.26), 'veil': (0.72, 0.66, 0.56), 'long': 0.48, 'cord': (0.20, 0.12, 0.08),
    },
    'woman': {
        **WOMAN, 'macro': {'gender': 0.0, 'age': 0.40, 'muscle': 0.42, 'weight': 0.47, 'height': 0.50, 'cupsize': 0.42}, 'mix': (0.66, 0.18, 0.16),
        'skin': ('young_caucasian_female/young_lightskinned_female_diffuse.png', (0.70, 0.54, 0.42)), 'brow': (0.10, 0.07, 0.06),
    },
    'matron': {
        **WOMAN, 'macro': {'gender': 0.0, 'age': 0.72, 'muscle': 0.42, 'weight': 0.60, 'height': 0.44, 'cupsize': 0.50}, 'mix': (0.66, 0.20, 0.14),
        'skin': ('old_caucasian_female/old_lightskinned_female_diffuse.png', (0.68, 0.53, 0.42)), 'brow': (0.30, 0.27, 0.25), 'brow_gain': 13.0,
    },
    'youth': {
        **MAN, 'macro': {'age': 0.275, 'muscle': 0.48, 'weight': 0.42, 'height': 0.50}, 'mix': (0.68, 0.18, 0.14),
        'skin': ('young_caucasian_male/young_lightskinned_male_diffuse.png', (0.68, 0.53, 0.41)),
        'hair': ('short02', 'short02_diffuse.png', (0.17, 0.12, 0.09)), 'brow': (0.10, 0.07, 0.06), 'hem': 0.13,
    },
}


class Passer(Person):
    """Somebody in the crowd, who does one thing over and over."""

    BOW, NOD = 5, 8

    def __init__(self, who, clip, folder):
        self.clip, walks = clip, clip in WALKS
        member = {'id': who, 'look': who, 'pose': 'seated' if clip == 'sit' else 'standing', 'at': (0.0, 0.0), 'facing_deg': 180.0}
        look = {'stoop': 4, 'nod': 8, **LOOKS[who]}
        Figure.__init__(self, member, (0.0, -5.0), lambda x, y: 0.0, look, folder)
        self.ASIDE_M = 0.13 if 'mantle' in look else 0.12 if look.get('close') else 0.08  # a mantle hangs behind his hands, and her skirt must not catch on them
        if walks:
            self.APART = 0.55 if look.get('close') else 0.42  # who walks sets one foot nearly before the other
        self.walk = OnTheSpot(STRIDE_M, walks)
        if clip == 'carry':
            self._jar()

    def _jar(self):
        """A water jar on the right shoulder, as Rebekah carried hers (Genesis 24:15)."""
        shoulder = self.joint('upperarm_r')
        for obj in things.realistic('jar', self.folder, self.material):
            p = cloth.points(obj) + np.array((shoulder.x - 0.045, shoulder.y - 0.015, shoulder.z + 0.055))
            obj.data.vertices.foreach_set('co', p.ravel())
            cloth.group(obj, 'spine_03', np.ones(len(p)))
            self._bones(obj)
            self.worn.append(obj)

    def _log(self):
        """A block of stone to sit on, beside a door."""
        stone = self.material('seat', paint.grain(self.folder, 'seat', (0.56, 0.50, 0.41), 71, 0.95, 'stone', 14, 11, 5.0))
        block = cloth.melt(f'{self.name}-seat', [g.box((0.72, 0.36, 0.33), (0, 0.10, -0.03))], 0.03, 3, stone)
        cloth.flat_uv(block, 0.8)
        self.worn.append(block)

    def _sandals(self, leather):
        """Nobody goes up to the temple in shoes (Mishnah, Berakhot 9.5)."""

    def mark(self, m):
        """The bones leave room for soles, and there are none."""
        spin, shift = super().mark(m)
        return spin, shift - np.array((0, 0, SOLE_M), np.float32)

    def tilts(self, m):
        if self.clip == 'pray':
            return {'spine_02': -3, 'neck_01': -12, 'head': -16}
        if self.clip == 'talk':
            return {'head': 3 * math.sin(math.tau * m.time / 4)}
        return {}

    def grip(self, m, s, side, chest, breath, swing):
        if self.clip == 'sit':
            knee = self.bones.head(f'calf_{s}')
            return knee + Vector((-side * 0.01, 0.09, 0.12)), Vector((side * 0.6, 0.6, -0.4)), Vector((-side * 0.12, -1, -0.45)), Vector((0, -0.4, -1)), 14
        if self.clip == 'carry' and side < 0:
            shoulder = self.bones.head(f'upperarm_{s}')
            return shoulder + Vector((-0.17, -0.13, 0.17)), Vector((-0.8, -0.35, -0.6)), Vector((0.25, 0.1, 1)), Vector((1, 0.55, 0)), 16
        if self.clip in WALKS:
            wrist, _, *hand = self.hanging(s, side, 0.0, 1.3 * swing)
            return wrist, Vector((side * 0.35, 0.9, -0.2)), *hand
        if self.clip == 'pray':
            return (chest + Vector((side * 0.31, -0.27, 0.02 + 0.006 * breath)), Vector((side * 0.8, 0.2, -0.8)), Vector((side * 0.22, -0.30, 1)),
                    Vector((-side * 0.25, -0.8, 0.35)), 12)
        if self.clip == 'talk' and side < 0:
            beat, slow = math.sin(math.tau * m.time / 2), math.sin(math.tau * m.time / 8)
            wrist = chest + Vector((-0.20 - 0.05 * slow, -0.33 - 0.03 * beat, -0.19 + 0.045 * beat + 0.04 * slow))
            return wrist, Vector((-0.8, 0.35, -0.6)), Vector((0.10 - 0.2 * slow, -1, 0.35 + 0.25 * beat)), Vector((0.5, 0.1, 0.9)), 16
        wrist, *others = self.folded(side, chest, breath)
        return wrist + Vector((0, -0.02, 0)), *others


def takes(who, clip, folder):
    """The recording of one person doing one thing, and what it is made of."""
    scene, total = plan(CLIPS[clip])
    if who in THINGS:
        materials = {}

        def material(name, spec):
            materials[name] = spec
            return bpy.data.materials.new(name)
        found = [Take(obj) for obj in things.realistic(who, folder, material)]
        for _ in range(total):
            for take in found:
                take.grab(bpy.context.evaluated_depsgraph_get())
        return found, materials
    if who in BEASTS:
        prop = {'kind': who, 'placements': [{'at': (0.0, 0.0), 'facing_deg': 180.0, 'pose': {'graze': 'grazing', 'lie': 'lying'}.get(clip, 'standing')}]}
        actor = Flock(prop, (0.0, -5.0), lambda x, y: 0.0, folder) if who == 'sheep' else Herd([prop], (0.0, -5.0), lambda x, y: 0.0, folder)
        return actor.record(scene, total), actor.materials
    actor = Passer(who, clip, folder)
    return actor.record(scene, total), actor.materials
