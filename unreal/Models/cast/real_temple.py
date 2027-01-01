"""The realistic people of the presentation in the temple: who carries the child, who takes him, the birds, and Anna."""
import math

import numpy as np
from mathutils import Euler, Vector

from . import geometry as g
from . import real_cloth as cloth
from . import real_textures as paint
from .handover import Handover, lying
from .real_bake import Take
from .real_infant import Infant
from .real_people import LOOKS as FAMILY
from .real_people import UP, Figure
from .timeline import lerp, smoothstep

ACROSS = Vector((1, 0, 0))
AHEAD_M, UP_M = 0.315, 1.045  # where the middle of the child lies before the body
REACH_M = 0.50  # hands go no further ahead than this for him

LOOKS = {
    'mary': {**FAMILY['mary'], 'hem': 0.09, 'flare': 0.36},
    'joseph': FAMILY['joseph'],
    'simeon': {
        'face': 'metahuman', 'macro': {'age': 0.84, 'muscle': 0.46, 'weight': 0.47, 'height': 0.52}, 'mix': (0.72, 0.12, 0.16),
        'skin': ('old_caucasian_male/old_lightskinned_male_diffuse.png', (0.74, 0.60, 0.49)), 'brow': (0.62, 0.60, 0.57),
        'tunic': (0.63, 0.57, 0.46), 'hem': 0.10, 'throat': 0.015, 'mantle': (0.70, 0.66, 0.57), 'mantle_trim': (0.20, 0.25, 0.36),
        'veil': (0.77, 0.74, 0.67), 'veil_stripe': None, 'long': 0.54, 'cord': (0.24, 0.20, 0.17), 'late': 0.0,
        'lift': (0.36, 0.20, -0.33, (-0.25, 0.45, 0.85), (-0.1, 0.9, -0.35)),
    },
    'anna': {
        'face': 'metahuman', 'macro': {'gender': 0.0, 'age': 0.92, 'muscle': 0.36, 'weight': 0.44, 'height': 0.36, 'cupsize': 0.40}, 'mix': (0.70, 0.14, 0.16),
        'skin': ('old_caucasian_female/old_lightskinned_female_diffuse.png', (0.74, 0.60, 0.49)), 'brow': (0.55, 0.53, 0.50),
        'tunic': (0.23, 0.215, 0.20), 'hem': 0.06, 'close': True,
        'veil': (0.50, 0.475, 0.44), 'veil_stripe': None, 'long': 0.66, 'veil_cut': {'open_deg': 66, 'full': 1.0, 'hold': 22}, 'cord': None, 'late': 0.0,
        'lift': (0.30, 0.16, -0.12, (-0.55, 0.15, 0.80), (0.0, 1.0, 0.05)),
    },
}


def sides():
    return ('l', 1), ('r', -1)


class Person(Figure):
    """Somebody whose arms do what the scene asks: `grips` gives wrist, elbow, fingers, palm and curl for each arm."""

    BOW, NOD = 8, 22
    STRIDE_M, GRIP = 0.9, 0.1  # short steps and smooth cloth, or a long skirt catches on a knee
    ASIDE_M = 0.17  # how far from the shoulder a hanging hand is: a mantle has to hang behind it

    LOOKS = LOOKS

    def __init__(self, member, stage, floor, folder):
        super().__init__(member, stage.focus(), floor, self.LOOKS[member['look']], folder)

    def tilts(self, m):
        """Bones that turn more than in walking and standing: how far they bend forward, in degrees."""
        return {}

    def twists(self, m):
        """Bones that turn aside: how far to the left, in degrees."""
        return {}

    def pose(self, m):
        self.now = m
        super().pose(m)
        for bone, degrees in self.tilts(m).items():
            self.bones.turn(bone, ACROSS, degrees)
        for bone, degrees in self.twists(m).items():
            self.bones.turn(bone, UP, degrees)
        stride, pace = self.walk.step(m)
        self._arms(0.0, math.sin(1.7 * m.time + self.phase), pace * math.sin(math.tau * stride))

    def _arms(self, awe, breath, swing=0.0):
        chest = (self.bones.head('upperarm_l') + self.bones.head('upperarm_r')) / 2
        for s, side in sides():
            wrist, elbow, fingers, palm, curl = self.grip(self.now, s, side, chest, breath, swing)
            self.arm(s, wrist, elbow, fingers.normalized(), palm.normalized(), curl, 8)

    def grip(self, m, s, side, chest, breath, swing):
        raise NotImplementedError

    # -- what hands do. Each returns wrist, elbow, fingers, palm and curl -----------------------

    @staticmethod
    def folded(side, chest, breath):
        """One hand in the other before the body."""
        return (chest + Vector((side * 0.075, -0.26 - 0.012 * side, -0.31 + 0.005 * breath)), Vector((side * 0.75, 0.55, -0.4)),
                Vector((-side, -0.35, -0.08)), Vector((0, 0.9, 0.5)), 18)

    def hanging(self, s, side, breath, swing):
        """Loose at his side, and swinging in time with the steps."""
        swing *= side
        return (self.bones.head(f'upperarm_{s}') + Vector((side * self.ASIDE_M, -0.09 + 0.004 * breath + 0.10 * swing, -0.49 + 0.03 * abs(swing))), Vector((side * 0.7, 0.7, -0.2)),
                Vector((side * 0.02, -0.28, -1)), Vector((-side, 0.25, 0)), 14)


class Holder(Person):
    """One of the two who hold the child."""

    def __init__(self, member, stage, floor, folder):
        self.hold = Handover(stage.figures(), AHEAD_M, UP_M)
        super().__init__(member, stage, floor, folder)

    def around_child(self, m, side):
        """The arm at his head lies under him along his back. The other hand is under his legs."""
        right, ahead, (cx, cy) = self.hold.seen_by(self.walk, m)
        ahead, right = min(ahead, REACH_M), max(-0.16, min(0.16, right))
        middle, crown = Vector((-right, -ahead, self.hold.child(m).up)), Vector((-cx, -cy, 0))
        if crown.x * side > 0:
            wrist = middle - crown * 0.045 + Vector((0, -0.005, -0.105))
            return wrist, Vector((side * 0.8, 0.25, -0.5)), -crown + Vector((0, -0.12, 0.05)), Vector((0, 0.25, 1)), 16
        wrist = middle - crown * 0.235 + Vector((0, 0.045, -0.115))
        return wrist, Vector((side * 0.75, 0.45, -0.5)), crown * 0.75 + Vector((0, -0.75, 0.05)), Vector((0, 0.15, 1)), 16


def between(a, b, t):
    """Arms on their way from one hold to another."""
    return tuple(lerp(p, q, t) if isinstance(p, (int, float)) else p.lerp(q, t) for p, q in zip(a, b))


class Giver(Holder):
    BOW, NOD = 6, 30

    def tilts(self, m):
        out, gone = self.hold.reaching(m), self.hold.gives(m)
        return {'spine_01': 4 * out, 'spine_02': 4 * out, 'head': -10 * gone, 'neck_01': -6 * gone}

    def grip(self, m, s, side, chest, breath, swing):
        return between(self.around_child(m, side), self.folded(side, chest, breath), self.hold.gives(m))


class Taker(Holder):
    BOW, NOD = 10, 18

    def tilts(self, m):
        out, has = self.hold.reaching(m), self.hold.takes(m)
        return {'spine_01': 3 * out, 'spine_02': 3 * out - 4 * m.praise, 'spine_03': -5 * m.praise, 'neck_01': 5 * has - 20 * m.praise, 'head': 6 * has - 24 * m.praise}

    def grip(self, m, s, side, chest, breath, swing):
        t = self.hold.takes(m)
        wrist, *others = between(self.hanging(s, side, breath, swing), self.around_child(m, side), t)
        return wrist + Vector((side * 0.10, -0.10, 0)) * math.sin(math.pi * t), *others  # out and round, or he takes his mantle along


class Thankful(Person):
    """Anna: she comes with her arms at her sides, and then she lifts her open hands."""

    BOW, NOD = 13, 12
    ASIDE_M = 0.12

    def tilts(self, m):
        return {'spine_02': 4 - 6 * m.thanks, 'spine_03': 4 - 6 * m.thanks, 'neck_01': -10 * m.thanks, 'head': -14 * m.thanks}

    def grip(self, m, s, side, chest, breath, swing):
        lifted = (chest + Vector((side * 0.33, -0.25, 0.05 + 0.006 * breath)), Vector((side * 0.8, 0.2, -0.8)), Vector((side * 0.22, -0.30, 1)), Vector((-side * 0.25, -0.8, 0.35)), 12)
        t = m.thanks
        wrist, *others = between(self.hanging(s, side, breath, swing), lifted, t)
        return wrist + Vector((side * 0.02, -0.17, 0)) * math.sin(math.pi * t), *others  # round in front, not along her side


class WithBirds(Person):
    """Joseph with a wicker basket, and two doves in it."""

    BOW, NOD = 6, 14
    HALF_M = 0.150

    def __init__(self, member, stage, floor, folder):
        self.where, self.times = [], []
        super().__init__(member, stage, floor, folder)
        self.parts = [(cloth.mesh_object(f'{self.name}-{name}', mesh, self.material(kind, spec)), dove) for name, kind, spec, mesh, dove in self._load()]
        for obj, _ in self.parts:
            cloth.flat_uv(obj, 0.12)

    def _middle(self, chest, breath):
        return Vector((0, chest.y - 0.36, chest.z - 0.37 + 0.004 * breath))

    def grip(self, m, s, side, chest, breath, swing):
        wrist = self._middle(chest, breath) + Vector((side * (self.HALF_M + 0.022), 0.07, 0.030))
        return wrist, Vector((side * 0.7, 0.5, -0.5)), Vector((-side * 0.30, -1, -0.12)), Vector((-side, -0.25, 0.45)), 20

    def _load(self):
        """Name, material, look and mesh of its parts, and which dove's head it belongs to. The basket stands on z = 0."""
        wicker = paint.grain(self.folder, 'wicker', (0.42, 0.29, 0.16), 60, 0.85, 'wood', 24, 6, 4.0)
        out = []
        rods, rim = 20, []
        for k in range(rods):  # upright rods, and withes woven in and out of them
            a = math.tau * k / rods
            rim.append(g.tube([(0.112 * math.cos(a), 0.096 * math.sin(a), 0.0, 0.0032), (0.146 * math.cos(a), 0.124 * math.sin(a), 0.105, 0.0032)], 6, 2))
        for row in range(7):
            up = 0.008 + 0.0148 * row
            wide = 0.112 + 0.034 * up / 0.105
            ring = []
            for i in range(rods * 3 + 1):
                a = math.tau * i / (rods * 3)
                r = wide + 0.0042 * math.cos(rods * a / 2 + math.pi * row)
                ring.append((r * math.cos(a), 0.85 * r * math.sin(a), up, 0.0070))
            rim.append(g.tube(ring, 6, 1))
        for r, up, thick in ((0.149, 0.110, 0.009),):
            rim.append(g.tube([(r * math.cos(a), 0.85 * r * math.sin(a), up, thick) for a in (math.tau * i / 48 for i in range(49))], 9, 1))
        rim.append(g.lathe([(0.108, 0.002), (0.110, 0.008), (0.002, 0.009)], 40, 0.85))
        for turn in (0.0, 0.05):  # the handle, of two withes
            rim.append(g.tube([(0.147 * math.cos(a), 0.010 * math.sin(9 * a + 60 * turn), 0.105 + 0.185 * math.sin(a), 0.0055) for a in (math.pi * i / 40 for i in range(41))], 8, 1))
        out.append(('basket', 'wicker', wicker, g.merge(*rim), None))
        straw = np.random.default_rng(12)
        blades = []
        for _ in range(70):
            a, r, t = straw.uniform(0, math.tau), 0.105 * math.sqrt(straw.random()), straw.uniform(0, math.tau)
            x, y, z, long = r * math.cos(a), 0.85 * r * math.sin(a), 0.045 + 0.016 * straw.random(), 0.030
            blades.append(g.tube([(x - long * math.cos(t), y - long * math.sin(t), z, 0.0020), (x + long * math.cos(t), y + long * math.sin(t), z + 0.006, 0.0018)], 4, 1))
        out.append(('straw', 'straw_basket', {'colour': [0.66, 0.54, 0.32], 'rough': 0.8, 'kind': 'cloth'}, g.merge(*blades, g.ellipsoid((0, 0, 0.028), (0.112, 0.094, 0.034), 24, 8)), None))
        for k, side in enumerate((-1, 1)):
            out += self._dove(k, side)
        return out

    def _dove(self, k, side):
        """A turtledove, about 27 cm from beak to tail: grey-pink breast, brown scaled wings, a dark tail with a pale edge."""
        turn, at = math.radians(180 - side * 14), Vector((side * 0.056, 0.012, 0.106))

        def placed(mesh):
            spin = np.array(Euler((0, 0, turn)).to_matrix())
            return [tuple(spin @ np.array(v) + np.array(at)) for v in mesh[0]], mesh[1]

        def feathers(rows, reach, width, lift, s):
            """Rows of small flat feathers that lie over each other from shoulder to tip."""
            out = []
            for row in range(rows):
                t = row / (rows - 1)
                for j in range(4):
                    u = (j - 1.5) / 1.5
                    y = 0.030 - reach * t + 0.008 * abs(u)
                    x = s * (0.034 + 0.012 * math.sin(math.pi * min(1, t * 1.2)) - 0.012 * u * u - 0.018 * t)
                    z = 0.014 + lift * u * (1 - 0.6 * t) + 0.012 * t
                    out.append(g.ellipsoid((x + s * 0.0012 * row, y, z), (0.0035, 0.019 + 0.010 * t, width * (1 - 0.35 * t)), 8, 5))
            return g.merge(*out)

        body = g.merge(g.ellipsoid((0, 0.004, 0), (0.042, 0.070, 0.044), 28, 18), g.tube([(0, 0.040, 0.012, 0.031), (0, 0.062, 0.036, 0.024), (0, 0.068, 0.056, 0.019)], 20))
        tail = g.merge(*(g.ellipsoid((0.006 * j, -0.112 + 0.004 * abs(j), 0.010 - 0.001 * abs(j)), (0.0085, 0.048, 0.003), 10, 6) for j in range(-3, 4)))
        edge = g.merge(*(g.ellipsoid((0.006 * j, -0.150 + 0.004 * abs(j), 0.0085 - 0.001 * abs(j)), (0.0075, 0.011, 0.0032), 10, 6) for j in range(-3, 4)))
        wings = g.merge(*(feathers(7, 0.105, 0.0160, 0.015, s) for s in (-1, 1)))
        quills = g.merge(*(g.ellipsoid((s * (0.026 - 0.004 * j), -0.088 - 0.008 * j, 0.020 + 0.003 * j), (0.0035, 0.036, 0.008), 10, 6) for s in (-1, 1) for j in range(3)))
        head = g.merge(g.ellipsoid((0, 0.074, 0.070), (0.0175, 0.0215, 0.0185), 22, 14), g.ellipsoid((0, 0.066, 0.056), (0.0175, 0.0185, 0.020), 18, 12))
        beak = g.tube([(0, 0.092, 0.068, 0.0042), (0, 0.103, 0.0665, 0.0030), (0, 0.111, 0.063, 0.0010)], 10, 3)
        eyes = g.merge(*(g.ellipsoid((s * 0.0158, 0.080, 0.0735), (0.0030, 0.0040, 0.0040), 12, 8) for s in (-1, 1)))
        bars = g.merge(*(g.ellipsoid((s * 0.0185, 0.060, 0.050 + 0.0045 * j), (0.0030, 0.0085, 0.0013), 10, 6) for s in (-1, 1) for j in range(3)))
        self.necks = getattr(self, 'necks', []) + [Vector(placed(([(0, 0.060, 0.045)], []))[0][0])]
        shades = {'breast': (0.60, 0.50, 0.47), 'wing': (0.42, 0.30, 0.20), 'quill': (0.17, 0.14, 0.12), 'tail': (0.22, 0.19, 0.17), 'pale': (0.80, 0.77, 0.72), 'crown': (0.52, 0.51, 0.54), 'beak': (0.16, 0.13, 0.13), 'eye': (0.04, 0.02, 0.01)}
        rows = [('body', 'breast', body, None), ('wings', 'wing', wings, None), ('quills', 'quill', quills, None), ('tail', 'tail', tail, None), ('edge', 'pale', edge, None),
                ('head', 'crown', head, k), ('beak', 'beak', beak, k), ('eyes', 'eye', eyes, k), ('bars', 'quill', bars, k)]
        return [(f'dove{k}-{name}', f'dove_{shade}', {'colour': list(shades[shade]), 'rough': 0.25 if shade == 'eye' else 0.75, 'kind': 'eye' if shade == 'eye' else 'cloth'}, placed(mesh), dove)
                for name, shade, mesh, dove in rows]

    def _note(self, m):
        chest = (self.bones.head('upperarm_l') + self.bones.head('upperarm_r')) / 2
        self.where.append(np.array(self._middle(chest, math.sin(1.7 * m.time + self.phase))))
        self.times.append(m.time)

    def _glance(self, dove, t):
        """Doves look about in small quick turns, and hold still between them."""
        beat = t * 1.1 + 0.55 * dove
        n, rest = int(beat), beat - int(beat)
        angles = [38 * math.sin(2.4 * (i + 3 * dove) + 0.9 * i * i) for i in (n, n + 1)]
        turn = lerp(*angles, smoothstep(rest / 0.22))
        return np.array(Euler((0, 0, math.radians(turn))).to_matrix())

    def _carried(self):
        takes = []
        for obj, dove in self.parts:
            take, at = Take(obj), cloth.points(obj)
            take.shape = take._shape(obj.data)
            for spot, t in zip(self.where, self.times):
                now = at
                if dove is not None:
                    neck = np.array(self.necks[dove])
                    now = (at - neck) @ self._glance(dove, t).T + neck
                take.frames.append((now + spot).astype(np.float32))
            takes.append(take)
        return takes


class Carried(Infant):
    """Jesus at forty days, still in swaddling cloths, in somebody's arms."""

    SIZE = 1.08  # since his birth he has grown

    def __init__(self, member, stage, floor, folder):
        super().__init__(member, floor, 0.0, folder)
        self.hold, self.floor = Handover(stage.figures(), AHEAD_M, UP_M), floor

    def place(self, m):
        child = self.hold.child(m)
        spin = np.array(Euler((0, 0, lying(child.crown_deg))).to_matrix())
        lie = np.array(Euler((math.radians(lerp(-16, 16, child.over)), math.radians(15), 0)).to_matrix())
        middle = np.array((child.x, child.y, self.floor(child.x, child.y) + child.up))
        return spin @ lie * self.SIZE, middle - spin @ lie @ np.array((0.05, 0, 0)) * self.SIZE


POSES = {'carrying-child': Giver, 'taking-child': Taker, 'giving-thanks': Thankful, 'carrying-birds': WithBirds}
