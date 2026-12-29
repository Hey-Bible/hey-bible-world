"""The realistic people of the visit of the wise men: the three with their gifts, and the child on Mary's lap."""
import math

import bpy
import numpy as np
from mathutils import Matrix, Vector

from . import geometry as g
from . import real_cloth as cloth
from . import real_textures as paint
from .real_bake import Take
from .real_people import UP, Figure, keep_points
from .timeline import kneeling, lerp, smoothstep

LEGS = ('thigh_l', 'thigh_r', 'calf_l', 'calf_r', 'pelvis')
FEET = ('foot_l', 'foot_r', 'ball_l', 'ball_r')
KNEELING_M = 0.52  # how high the hips are then
HALF_M = {'gold': 0.085, 'frankincense': 0.074, 'myrrh': 0.054}  # half the width of each gift, for the hands

LOOKS = {
    'magus-old': {
        'face': 'metahuman', 'macro': {'age': 0.80, 'muscle': 0.50, 'weight': 0.50, 'height': 0.52}, 'mix': (0.72, 0.12, 0.16),
        'skin': ('old_caucasian_male/old_lightskinned_male_diffuse.png', (0.72, 0.57, 0.46)), 'brow': (0.55, 0.53, 0.50),
        'tunic': (0.15, 0.17, 0.27), 'trim': (0.62, 0.47, 0.22), 'hem': 0.44, 'flare': 0.29, 'mantle': (0.33, 0.13, 0.10), 'mantle_trim': (0.62, 0.47, 0.22), 'mantle_hem': 0.62,
        'trousers': (0.36, 0.24, 0.17), 'boots': (0.21, 0.12, 0.07), 'late': 0.0,
        'veil': (0.34, 0.12, 0.09), 'veil_stripe': None, 'long': 0.27, 'veil_cut': {'open_deg': 66, 'full': 0.42}, 'cord': None, 'cap_band': (0.62, 0.47, 0.22),
    },
    'magus-middle': {
        'face': 'metahuman', 'macro': {'age': 0.56, 'muscle': 0.60, 'weight': 0.48, 'height': 0.58}, 'mix': (0.70, 0.14, 0.16),
        'skin': ('middleage_caucasian_male/middleage_lightskinned_male_diffuse.png', (0.64, 0.49, 0.38)), 'brow': (0.10, 0.07, 0.06),
        'tunic': (0.45, 0.40, 0.27), 'trim': (0.20, 0.27, 0.36), 'hem': 0.42, 'flare': 0.29,
        'trousers': (0.25, 0.17, 0.13), 'boots': (0.16, 0.10, 0.07), 'late': 0.18,
        'veil': (0.16, 0.24, 0.36), 'veil_stripe': None, 'long': 0.28, 'veil_cut': {'open_deg': 66, 'full': 0.42}, 'cord': None, 'cap_band': (0.58, 0.48, 0.28),
    },
    'magus-young': {
        'face': 'metahuman', 'macro': {'age': 0.42, 'muscle': 0.55, 'weight': 0.45, 'height': 0.55}, 'mix': (0.68, 0.14, 0.18),
        'skin': ('middleage_caucasian_male/middleage_lightskinned_male_diffuse.png', (0.68, 0.53, 0.42)), 'brow': (0.10, 0.07, 0.06),
        'tunic': (0.58, 0.40, 0.17), 'trim': (0.40, 0.13, 0.10), 'hem': 0.43, 'flare': 0.29,
        'trousers': (0.17, 0.20, 0.27), 'boots': (0.24, 0.14, 0.08), 'late': 0.30,
        'veil': (0.24, 0.27, 0.16), 'veil_stripe': None, 'long': 0.26, 'veil_cut': {'open_deg': 66, 'full': 0.42}, 'cord': None, 'cap_band': (0.45, 0.16, 0.11),
    },
    'small-child': {
        'macro': {'gender': 0.4, 'age': 0.0, 'muscle': 0.25, 'weight': 0.80, 'height': 0.5}, 'mix': (0.70, 0.15, 0.15),
        'skin': ('young_caucasian_female/young_lightskinned_female_diffuse.png', (0.76, 0.61, 0.50)),
        'hair': ('short02', 'short02_diffuse.png', (0.19, 0.13, 0.10)), 'brow': (0.22, 0.16, 0.13),
        'calm': {'mouth-corner-puller': 0.3, 'eyebrows-left-up': 0.4, 'eyebrows-right-up': 0.4, 'eye-left-opened-up': 0.4, 'eye-right-opened-up': 0.4},
        'tunic': (0.70, 0.66, 0.57), 'trim': (0.36, 0.44, 0.52), 'hem': 0.10, 'flare': 0.40, 'late': 0.0, 'slender': True,
    },
}


def weights(body, names):
    """How strongly each point of the body follows the named bones."""
    wanted = {body.vertex_groups[n].index for n in names if n in body.vertex_groups}
    return np.array([sum(e.weight for e in v.groups if e.group in wanted) for v in body.data.vertices])


class Clad(Figure):
    """Somebody with close clothes under his tunic."""

    def _shell(self, name, part, material, gap, fold, worn_smooth=0):
        """Close cloth or leather: a part of the body itself, a little thicker, with a few soft folds. `worn_smooth`
        rounds until toes no longer show."""
        shell = self.body.copy()
        shell.data = self.body.data.copy()
        shell.name = f'{self.name}-{name}'
        shell.modifiers.clear()
        bpy.context.scene.collection.objects.link(shell)
        keep_points(shell, part)
        p, n = cloth.points(shell), np.empty(len(shell.data.vertices) * 3)
        shell.data.vertices.foreach_get('normal', n)
        crease = np.sin(p[:, 2] * 62 + 3.0 * np.sin(p[:, 0] * 30 + p[:, 1] * 24)) + 0.6 * np.sin(p[:, 2] * 27 + p[:, 1] * 40)
        shell.data.vertices.foreach_set('co', (p + n.reshape(-1, 3) * (gap + fold * crease)[:, None]).ravel())
        if worn_smooth:
            soft = shell.modifiers.new('soft', 'SMOOTH')
            soft.factor, soft.iterations = 0.6, worn_smooth
            cloth.apply(shell, soft)
        shell.data.materials.clear()
        shell.data.materials.append(material)
        shell.data.polygons.foreach_set('material_index', [0] * len(shell.data.polygons))
        cloth.flat_uv(shell)
        self._bones(shell)
        self.worn.append(shell)
        return shell


class Magus(Clad):
    """A wise man in a belted tunic, trousers, boots and a soft cap. He walks in with his gift, and kneels down."""

    def __init__(self, member, light_at, floor, look, folder):
        self.where = []  # the middle of the gift at every frame
        super().__init__(member, light_at, floor, look, folder)
        self._cap()
        self.gift = [cloth.mesh_object(f'{self.name}-gift{k}', mesh, self.material(name, spec)) for k, (name, spec, mesh) in enumerate(self._gift(member['gift']))]
        for part in self.gift:
            cloth.flat_uv(part, 0.2)

    # -- clothes ------------------------------------------------------------------------------

    def _masks(self):
        super()._masks()
        self.bare &= weights(self.body, LEGS) + weights(self.body, FEET) < 0.5  # his legs are covered

    def _sandals(self, leather):
        """He wears trousers and soft boots instead."""
        look, name, at = self.look, self.name, self.points
        knee, ankle = self.joint('calf_l').z, self.joint('foot_l').z
        wool = self.material(f'trousers_{name}', paint.weave(self.folder, f'trousers_{name}', look['trousers'], threads=130, seed=61))
        hide = self.material(f'boots_{name}', paint.grain(self.folder, f'boots_{name}', look['boots'], 44, 0.6, 'leather', 30, 20, 1.5))
        leg = weights(self.body, LEGS) + weights(self.body, FEET)
        loose = 0.016 + 0.012 * np.clip((at[:, 2] - ankle - 0.10) / 0.15, 0, 1)
        part = (leg > 0.55) & (at[:, 2] > ankle + 0.10)
        self.trousers = self._shell('trousers', part, wool, loose[part], 0.0045)
        part = (leg > 0.55) & (at[:, 2] < ankle + 0.20) & (at[:, 2] < knee)
        self._shell('boots', part, hide, np.where(at[part][:, 2] > ankle + 0.05, 0.036, 0.016), 0.0010, worn_smooth=14)
        self.layers.append((self.outermost, self.trousers, 0.010, 0.07, True))

    def _cap(self):
        """The crown of a soft felt cap, whose point falls forward. The flap over neck and ears is the head cloth."""
        name = self.name
        felt = bpy.data.materials[f'veil_{name}']
        *_, (a, mid, deep, brow) = cloth.head_cloth(f'{name}-measure', self, felt, long=0.1)
        rows, columns, verts, faces = [], 72, [], []
        for up, size, ahead, tip in ((-0.012, 1.075, 0.0, 0), (0.0, 1.09, 0.0, 0), (0.03, 1.10, 0.0, 0), (0.07, 1.06, 0.0, 4), (0.11, 0.94, 0.002, 10), (0.145, 0.78, 0.008, 20), (0.175, 0.62, 0.022, 38),
                                     (0.195, 0.48, 0.046, 62), (0.200, 0.38, 0.075, 88), (0.188, 0.29, 0.102, 118), (0.165, 0.20, 0.118, 140), (0.150, 0.08, 0.122, 150)):
            rows.append((up, size, ahead, math.radians(tip)))
        fine = [tuple(np.interp(t, range(len(rows)), [r[k] for r in rows]) for k in range(4)) for t in np.linspace(0, len(rows) - 1, 45)]
        for j, (up, size, ahead, tip) in enumerate(fine):
            for i in range(columns):
                t = math.tau * i / columns
                soft = 1 + 0.012 * math.sin(5 * t + j * 0.35) + 0.010 * math.sin(3 * t - j * 0.5)
                y = deep * size * soft * math.sin(t)
                verts.append((a * size * soft * math.cos(t), mid - ahead + y * math.cos(tip), brow + up + y * math.sin(tip) * 0.9 + 0.003 * math.sin(4 * t + j)))
        faces = [(j * columns + i, j * columns + (i + 1) % columns, (j + 1) * columns + (i + 1) % columns, (j + 1) * columns + i) for j in range(len(fine) - 1) for i in range(columns)]
        faces.append(tuple(range((len(fine) - 1) * columns, len(fine) * columns)))
        cap = cloth.mesh_object(f'{name}-cap', (verts, faces), felt)
        band = cloth.cord(f'{name}-cap-band', (a * 1.10, mid, deep * 1.10), brow + 0.008, 0.0045, self.material(f'band_{name}', paint.weave(self.folder, f'band_{name}', self.look['cap_band'], threads=130, seed=62)), tall=3.6)
        for piece in (cap, band):
            soft = piece.modifiers.new('soft', 'SMOOTH')
            soft.factor, soft.iterations = 0.5, 2
            cloth.flat_uv(piece, 0.2)
            self._on_head(piece)
            self.worn.append(piece)

    # -- the gift -----------------------------------------------------------------------------

    @staticmethod
    def _gift(kind):
        """Name, look and mesh of its parts. The middle of its underside is at the origin."""
        gold = ('gold', {'colour': [0.95, 0.70, 0.22], 'rough': 0.22, 'kind': 'metal'})
        if kind == 'gold':
            long, wide, high = 0.170, 0.115, 0.080
            chest = g.merge(g.box((long, wide, 0.012)), *(g.box((long, 0.012, high), (0, s * (wide / 2 - 0.006), 0)) for s in (-1, 1)), *(g.box((0.012, wide - 0.024, high), (s * (long / 2 - 0.006), 0, 0)) for s in (-1, 1)))
            rng = np.random.default_rng(4)
            coins = []
            for k in range(90):
                (x, y), tilt, turn = rng.uniform(-1, 1, 2) * (0.066, 0.040), rng.uniform(-0.5, 0.5), rng.uniform(0, math.tau)
                spin = np.array(Matrix.Rotation(turn, 3, 'Z') @ Matrix.Rotation(tilt, 3, 'X'))
                verts, faces = g.lathe([(0.0105, 0), (0.0115, 0.0008), (0.0105, 0.0018)], 16)
                heap = 0.020 * (1 - (x / 0.08) ** 2) * (1 - (y / 0.05) ** 2)
                coins.append(([tuple(spin @ np.array(v) + (x, y, 0.066 + heap + 0.004 * rng.random())) for v in verts], faces))
            bands = [g.box((0.010, wide + 0.004, high + 0.002), (x, 0, -0.001)) for x in (-0.055, 0.055)]
            fill = g.ellipsoid((0, 0, 0.050), (0.072, 0.045, 0.030), 24, 12)
            return [('chest', {'colour': [0.30, 0.17, 0.09], 'rough': 0.6, 'kind': 'wood'}, chest), (*gold, g.merge(*coins, *bands, fill))]
        if kind == 'frankincense':
            bowl = g.lathe([(0.034, 0.0), (0.036, 0.006), (0.024, 0.018), (0.060, 0.040), (0.076, 0.072), (0.080, 0.076), (0.074, 0.076), (0.060, 0.050)], 48)
            rng = np.random.default_rng(5)
            tears = [g.ellipsoid((r * math.cos(t), r * math.sin(t), 0.062 + 0.024 * (1 - (r / 0.07) ** 2) + rng.uniform(0, 0.006)), tuple(rng.uniform(0.005, 0.010, 3)), 10, 7)
                     for r, t in zip(0.068 * np.sqrt(rng.random(170)), rng.uniform(0, math.tau, 170))]
            return [('bronze', {'colour': [0.55, 0.36, 0.17], 'rough': 0.32, 'kind': 'metal'}, bowl), ('resin', {'colour': [0.88, 0.74, 0.47], 'rough': 0.35, 'kind': 'stone'}, g.merge(*tears, g.ellipsoid((0, 0, 0.055), (0.062, 0.062, 0.02), 24, 10)))]
        jar = g.lathe([(0.030, 0.0), (0.034, 0.004), (0.052, 0.036), (0.056, 0.066), (0.046, 0.098), (0.024, 0.118), (0.020, 0.134), (0.030, 0.142), (0.030, 0.148), (0.012, 0.149)], 48)
        lid = g.merge(g.lathe([(0.026, 0.147), (0.028, 0.152), (0.018, 0.160), (0.004, 0.163)], 32), g.ellipsoid((0, 0, 0.168), (0.008, 0.008, 0.008), 14, 10))
        return [('alabaster', {'colour': [0.80, 0.72, 0.58], 'rough': 0.28, 'kind': 'stone'}, jar), ('stopper', {'colour': [0.36, 0.20, 0.12], 'rough': 0.6, 'kind': 'wood'}, lid)]

    def _holding(self, m):
        """Where the underside of his gift is: before his chest, and held out when he kneels."""
        down, chest = kneeling(m, self.look['late']), (self.bones.head('upperarm_l') + self.bones.head('upperarm_r')) / 2
        breath = math.sin(1.7 * m.time + self.phase)
        return chest + Vector((0, lerp(-0.31, -0.44, down), lerp(-0.27, -0.20, down) + 0.004 * breath))

    def _note(self, m):
        self.where.append(np.array(self._holding(m)))

    def _carried(self):
        takes = []
        for part in self.gift:
            take, at = Take(part), cloth.points(part)
            take.shape = take._shape(part.data)
            take.frames = [(at + spot).astype(np.float32) for spot in self.where]
            takes.append(take)
        return takes

    # -- the pose -----------------------------------------------------------------------------

    def pose(self, m):
        self.now = m
        super().pose(m)
        down = kneeling(m, self.look['late'])
        if not down:
            return
        b = self.bones
        b.shift.z = lerp(b.shift.z, KNEELING_M - self.joint('pelvis').z, down)
        b.shift.y = lerp(b.shift.y, 0.05, down)
        for bone, degrees in (('spine_01', 5), ('spine_02', 5), ('spine_03', 4), ('neck_01', 4), ('head', 5)):
            b.turn(bone, Vector((1, 0, 0)), degrees * down)
        for s, side, begin in (('r', -1, 0.0), ('l', 1, 0.35)):  # the right knee goes first
            self._kneel_leg(s, side, smoothstep((down - begin) / 0.65))
        self._arms(0.0, math.sin(1.7 * m.time + self.phase))

    def _kneel_leg(self, s, side, t):
        ankle = self.joint(f'foot_{s}')
        stood = Vector((ankle.x * 0.78, ankle.y + (-0.10 if side > 0 else 0.03), ankle.z + 0.014))
        back = Vector((side * 0.115, 0.44, 0.165))
        at = stood.lerp(back, t)
        self.bones.limb(f'thigh_{s}', f'calf_{s}', f'foot_{s}', at + Vector((0, 0, 0.03 * math.sin(math.pi * t))), Vector((side * 0.12, -1, 0.1)).lerp(Vector((side * 0.10, -1, -0.6)), t))
        self.level(f'foot_{s}', side * 8 * (1 - t), 74 * t)

    def _arms(self, awe, breath, swing=0.0):
        """Both hands hold the gift."""
        middle, wide = self._holding(self.now), HALF_M[self.member['gift']]
        for s, side in (('l', 1), ('r', -1)):
            wrist = middle + Vector((side * (wide + 0.034), 0.085, 0.026))
            self.arm(s, wrist, Vector((side * 0.65, 0.55, -0.5)), Vector((-side * 0.22, -1, 0.02)), Vector((-side, -0.12, 0.30)), 13, 6)


class SmallChild(Clad):
    """Jesus at about a year old, sitting on his mother's lap in a small tunic. Built 2.2 times as large, since the
    clothes are cut for grown people, and made small again when recorded."""

    GROWN = 2.2
    LAP_M = 0.490  # the top of Mary's clothes over their knees, above the floor

    def below(self, x, y):
        return 0.0  # the lap is taken as flat

    def _sandals(self, leather):
        """His feet are bare. Under the tunic he wears a linen wrap down to the knees."""
        linen = self.material(f'wrap_{self.name}', paint.weave(self.folder, f'wrap_{self.name}', (0.66, 0.62, 0.53), threads=150, seed=63))
        part = (weights(self.body, LEGS) > 0.55) & (self.points[:, 2] > self.joint('calf_l').z + 0.02)
        wrap = self._shell('wrap', part, linen, 0.016, 0.003)
        self.layers.append((self.outermost, wrap, 0.008, 0.06))

    def _log(self):
        """He sits on a lap."""

    def _masks(self):
        super()._masks()
        self.bare |= weights(self.body, ('calf_l', 'calf_r')) > 0.4  # so that no gap shows under the tunic

    def pose(self, m):
        b = self.bones
        breath, slow, look = math.sin(2.4 * m.time), math.sin(0.9 * m.time), math.sin(0.62 * m.time + 0.6)
        b.clear()
        b.shift = Vector((0, 0.05, self.seat - self.joint('pelvis').z))
        for bone, degrees in (('pelvis', -6), ('spine_01', 4), ('spine_02', 5), ('spine_03', 4 + 0.6 * breath), ('neck_01', 3), ('head', 5 + 3 * m.worship + 2 * slow)):
            b.turn(bone, Vector((1, 0, 0)), degrees)
        b.turn('neck_01', UP, 7 * look)
        b.turn('head', UP, 8 * look)
        for s, side in (('l', 1), ('r', -1)):
            root = b.head(f'thigh_{s}')
            foot = Vector((root.x + side * 0.05, root.y - self.leg * 0.90, 0.075 + 0.012 * math.sin(1.3 * m.time + side)))
            b.limb(f'thigh_{s}', f'calf_{s}', f'foot_{s}', foot, (side * 0.25, -0.2, 1))
            self.level(f'foot_{s}', side * 22, -38 + 5 * math.sin(1.1 * m.time + 2 * side))
            shoulder = b.head(f'upperarm_{s}')
            rest = shoulder + Vector((side * 0.02, -0.52, -0.40)) * self.arm_long / 0.75
            wish = shoulder + Vector((-side * 0.03, -0.70, -0.06 + 0.03 * slow)) * self.arm_long / 0.75
            reach = (0.85 if side > 0 else 0.35) * smoothstep(m.worship)
            self.arm(s, rest.lerp(wish, reach), Vector((side, 0.4, -0.6)), Vector((-side * 0.15, -1, -0.15 + 0.2 * reach)), Vector((-side * 0.5, 0.0, -1)), 13, 6)

    def _person(self):
        super()._person()
        hip, knee, foot = (self.joint(f'{n}_l') for n in ('thigh', 'calf', 'foot'))
        self.leg = (knee - hip).length + (foot - knee).length
        shoulder, elbow, hand = (self.joint(f'{n}_l') for n in ('upperarm', 'lowerarm', 'hand'))
        self.arm_long = (elbow - shoulder).length + (hand - elbow).length
        behind = self.points[self.trunk & (np.abs(self.points[:, 2] - hip.z) < 0.05)][:, 1].max()
        self.seat = 0.9 * (behind - self.joint('pelvis').y)  # from the hips down to what he sits on
        print(f'[cast] {self.name}: {self.points[:, 2].max() / self.GROWN:.2f} m tall, seat {self.seat:.2f}, leg {self.leg:.2f}, arm {self.arm_long:.2f}', flush=True)

    def mark(self, m):
        spin, shift = super().mark(m)
        return spin / self.GROWN, shift + np.array((0, 0, self.LAP_M), np.float32)


POSES = {'bringing-gift': Magus, 'on-lap': SmallChild}
