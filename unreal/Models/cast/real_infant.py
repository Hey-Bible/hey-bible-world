"""A newborn in swaddling cloths, asleep on his back in the straw of a manger. Only his face shows."""
import math

import bpy
import numpy as np
from mathutils import Euler

from . import geometry as g
from . import real_cloth as cloth
from . import real_textures as paint
from .real_bake import Take
from .real_people import assets, expression, keep_points, service, strip
from .timeline import moment

HEAD_M = 0.150  # from the neck to the crown
ASLEEP = {'eye-left-closure': 1.0, 'eye-right-closure': 1.0, 'mouth-part-later': 0.15}
ON_HIS_BACK = np.array(((0, 0, -1), (1, 0, 0), (0, -1, 0)), float)  # his crown to -x and his face up


class Infant:
    """His head is at -x. `top` is the height of the straw he lies on."""

    def __init__(self, member, floor, top, folder):
        self.folder, self.name, self.materials, self.parts = folder, member['id'], {}, []
        x, y = member['at']
        lie = np.array(Euler((math.radians(22), math.radians(12), 0)).to_matrix())
        side = math.radians(180 - member['facing_deg'])
        spin = np.array(((math.cos(side), -math.sin(side), 0), (math.sin(side), math.cos(side), 0), (0, 0, 1)))
        self.turn, self.shift = spin @ lie, np.array((x, y, floor(x, y) + top)) + spin @ np.array((0.05, 0, 0.066))
        self._head()
        self._cloths()

    def _add(self, obj, name, spec, breath=0.0):
        self.materials[name] = spec
        obj.data.materials.clear()
        obj.data.materials.append(bpy.data.materials.get(name) or bpy.data.materials.new(name))
        obj.data.polygons.foreach_set('material_index', [0] * len(obj.data.polygons))
        self.parts.append((obj, breath))

    def _head(self):
        human, targets = service('humanservice', 'HumanService'), service('targetservice', 'TargetService')
        macro = targets.get_default_macro_info_dict()
        macro.update(gender=0.5, age=0.0, muscle=0.5, weight=0.6, height=0.5)
        macro['race'] = {'caucasian': 0.7, 'african': 0.15, 'asian': 0.15}
        body = human.create_human(macro_detail_dict=macro)
        targets.bake_targets(body)
        rig = human.add_builtin_rig(body, 'game_engine')
        neck = rig.data.bones['neck_01'].head_local.copy()
        eyes = human.add_mhclo_asset(assets('eyes', 'low-poly', 'low-poly.mhclo'), body, asset_type='Eyes', subdiv_levels=0)
        asleep = expression(targets, body, ASLEEP)
        asleep = asleep[strip(body)]
        at = cloth.points(body)
        crown = at[:, 2].max()
        size = HEAD_M / (crown - neck.z)
        middle = np.array((0, neck.y, neck.z))

        def laid(p):
            return (p - middle) * size @ ON_HIS_BACK.T + np.array((-0.105, 0, 0.012))

        head = at[:, 2] > neck.z - 0.02 / size
        self.skull = laid(at[at[:, 2] > neck.z + 0.35 * (crown - neck.z)])
        body.data.vertices.foreach_set('co', laid(at + asleep).ravel())
        keep_points(body, head)
        eyes.data.vertices.foreach_set('co', laid(cloth.points(eyes)).ravel())
        for obj in (body, eyes):
            obj.modifiers.clear()
        skin = paint.tinted(self.folder, f'skin_{self.name}', assets('skins', 'young_caucasian_female', 'young_lightskinned_female_diffuse.png'), (0.80, 0.68, 0.59), 'skin', 0.5)
        self._add(body, f'skin_{self.name}', skin)
        self._add(eyes, f'eyes_{self.name}', {'colour': [0.05, 0.03, 0.02], 'rough': 0.2, 'kind': 'eye'})

    def _cloths(self):
        linen = paint.weave(self.folder, f'swaddle_{self.name}', (0.78, 0.73, 0.63), threads=150, seed=51)
        low, high = self.skull.min(0), self.skull.max(0)
        middle, half = (low + high) / 2, (high - low) / 2 + 0.007
        hood = cloth.mesh_object(f'{self.name}-hood', g.ellipsoid(tuple(middle), tuple(half), 72, 44))
        p = cloth.points(hood)
        ends = np.hypot((p[:, 0] - middle[0] - 0.036) / (half[0] * 0.80), (p[:, 1] - middle[1]) / (half[1] * 0.86)) < 1
        cloth.cut(hood, ends & (p[:, 2] > middle[2] + 0.002))
        cloth.flat_uv(hood, 0.2)
        self._add(hood, f'swaddle_{self.name}', linen)
        path = [(-0.125, 0, -0.004, 0.050), (-0.095, 0, 0.0, 0.070), (-0.03, 0, 0.002, 0.084), (0.06, 0, 0.0, 0.082), (0.17, 0, -0.004, 0.067), (0.27, 0, -0.006, 0.052), (0.335, 0, -0.004, 0.036), (0.352, 0, -0.004, 0.012)]
        roll = cloth.mesh_object(f'{self.name}-cloth', g.tube(path, 80, 16))
        p = cloth.points(roll)
        normal = np.empty(p.size)
        roll.data.vertices.foreach_get('normal', normal)
        turns = p[:, 0] / 0.050 + np.arctan2(p[:, 2], p[:, 1]) / math.tau + 0.10 * np.sin(p[:, 0] * 50)
        lap = turns % 1  # one strip of linen wound around him: each turn lies on the edge of the one before
        rise = 0.0048 * (1 - lap) ** 0.6 * np.clip(lap / 0.06, 0, 1) + 0.0012 * np.sin(p[:, 0] * 160 + 5 * np.arctan2(p[:, 2], p[:, 1]))
        roll.data.vertices.foreach_set('co', (p + normal.reshape(-1, 3) * rise[:, None]).ravel())
        cloth.flat_uv(roll, 0.2)
        self._add(roll, f'swaddle_{self.name}', linen, 0.016)

    def place(self, m):
        """How he is turned and where he lies at a moment."""
        return self.turn, self.shift

    def record(self, scene, total):
        takes = []
        for obj, breath in self.parts:
            take, at = Take(obj), cloth.points(obj)
            take.shape = take._shape(obj.data)
            for frame in range(total):
                m = moment(scene, frame)
                (turn, shift), swell = self.place(m), 1 + breath * math.sin(2.6 * m.time) * np.clip(1 - np.abs(at[:, 0] + 0.02) / 0.12, 0, 1)
                moved = at * np.stack([np.ones(len(at)), swell, swell], -1)
                take.frames.append((moved @ turn.T + shift).astype(np.float32))
            takes.append(take)
        return takes
