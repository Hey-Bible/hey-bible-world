"""The realistic people around Jesus at twelve in the temple: the boy, the teachers in the ring, and his parents who find him."""
import math
import os

from mathutils import Matrix, Vector

from . import geometry as g
from . import real_cloth as cloth
from . import real_face
from . import real_textures as paint
from .real_people import NECK, PRE
from .real_temple import LOOKS as TEMPLE
from .real_temple import Person, between
from .timeline import bearing, lerp, turn

OLD, GROWN_UP = 'old_caucasian_male/old_lightskinned_male_diffuse.png', 'middleage_caucasian_male/middleage_lightskinned_male_diffuse.png'
LIFT = (0.36, 0.20, -0.33, (-0.25, 0.45, 0.85), (-0.1, 0.9, -0.35))
STRIPES = [(0.14, 0.17), (0.20, 0.21), (0.79, 0.80), (0.83, 0.86)]

LOOKS = {
    'mary': TEMPLE['mary'],
    'joseph': TEMPLE['joseph'],
    'boy': {
        'face': 'own', 'macro': {'age': 0.215, 'muscle': 0.46, 'weight': 0.44, 'height': 0.52}, 'mix': (0.68, 0.18, 0.14),
        'skin': ('young_asian_male/young_lightskinned_male_diffuse3.png', (0.72, 0.60, 0.52)), 'brow': (0.10, 0.07, 0.06),  # a picture without a beard that is growing
        'hair': ('short02', 'short02_diffuse.png', (0.17, 0.12, 0.09)),
        'tunic': (0.72, 0.66, 0.54), 'trim': (0.27, 0.33, 0.44), 'hem': 0.13, 'slender': True, 'stoop': 5, 'nod': 3, 'late': 0.0, 'lift': LIFT,
    },
    'teacher-old': {
        'face': 'metahuman', 'macro': {'age': 0.82, 'muscle': 0.46, 'weight': 0.52, 'height': 0.52}, 'mix': (0.72, 0.12, 0.16), 'skin': (OLD, (0.74, 0.60, 0.49)), 'brow': (0.62, 0.60, 0.57),
        'tunic': (0.76, 0.72, 0.63), 'hem': 0.09, 'slender': True, 'stoop': 9, 'nod': 5,
        'veil': (0.80, 0.77, 0.70), 'veil_stripe': ((0.16, 0.20, 0.33), STRIPES), 'long': 0.60, 'cord': (0.16, 0.19, 0.28), 'late': 0.0, 'lift': LIFT,
    },
    'teacher-grey': {
        'face': 'metahuman', 'macro': {'age': 0.66, 'muscle': 0.52, 'weight': 0.56, 'height': 0.55}, 'mix': (0.68, 0.18, 0.14), 'skin': (GROWN_UP, (0.66, 0.53, 0.42)), 'brow': (0.30, 0.27, 0.25),
        'tunic': (0.50, 0.50, 0.40), 'hem': 0.10, 'slender': True, 'stoop': 6, 'nod': 5,
        'veil': (0.72, 0.67, 0.56), 'veil_stripe': ((0.42, 0.22, 0.15), STRIPES), 'long': 0.56, 'cord': (0.24, 0.14, 0.10), 'late': 0.0, 'lift': LIFT,
    },
    'teacher-young': {
        'face': 'metahuman', 'macro': {'age': 0.50, 'muscle': 0.56, 'weight': 0.46, 'height': 0.57}, 'mix': (0.66, 0.20, 0.14), 'skin': (GROWN_UP, (0.66, 0.51, 0.40)), 'brow': (0.10, 0.07, 0.06),
        'tunic': (0.63, 0.52, 0.34), 'hem': 0.12, 'slender': True, 'stoop': 4, 'nod': 5,
        'veil': (0.70, 0.66, 0.58), 'veil_stripe': ((0.25, 0.30, 0.20), STRIPES), 'long': 0.52, 'cord': (0.18, 0.20, 0.14), 'late': 0.0, 'lift': LIFT,
    },
}
SEAT_M = 0.28  # how high the benches are
TWIST = {'spine_01': 0.10, 'spine_02': 0.14, 'spine_03': 0.16, 'neck_01': 0.26, 'head': 0.34}  # what each bone adds when somebody turns


class InTheRing(Person):
    """Somebody who sits on a low bench of stone, and turns to whoever `towards` gives."""

    LOOKS = LOOKS

    def __init__(self, member, stage, floor, folder):
        self.aside = turn(0, bearing(member['at'], self.towards(stage)) - member['facing_deg'], 1)
        super().__init__(member, stage, floor, folder)

    def towards(self, stage):
        return stage.focus()

    def turned(self, m):
        """How far he has turned that way, 0 to 1."""
        return 1.0

    def twists(self, m):
        return {bone: -self.aside * share * self.turned(m) for bone, share in TWIST.items()}

    def _log(self):
        """A block of the pale stone of the temple."""
        stone = self.material('limestone', paint.grain(self.folder, 'limestone', (0.70, 0.64, 0.53), 72, 0.9, 'stone', 14, 11, 1.6))
        block = cloth.mesh_object(f'{self.name}-bench', g.box((0.86, 0.44, SEAT_M + 0.02), (0, 0.10, -0.02)), stone)
        block.data.polygons.foreach_set('use_smooth', [False] * len(block.data.polygons))
        cloth.flat_uv(block, 0.6)
        self.worn.append(block)

    def on_knee(self, s, side, breath):
        knee = self.bones.head(f'calf_{s}')
        return knee + Vector((side * 0.005, 0.10, 0.108 + 0.002 * breath)), Vector((side * 0.7, 0.7, -0.2)), Vector((-side * 0.10, -1, -0.42)), Vector((0, -0.4, -1)), 14

    @staticmethod
    def explaining(side, chest, breath, beat):
        """A hand before the chest with the palm half up, moving as he speaks."""
        return (chest + Vector((side * (0.19 + 0.02 * beat), -0.37, -0.17 + 0.030 * beat + 0.004 * breath)), Vector((side * 0.75, 0.35, -0.7)),
                Vector((-side * 0.20, -1, 0.38)), Vector((-side * 0.70, 0.12, 0.72)), 17)

    @staticmethod
    def open(side, chest, breath):
        """A hand held out with the palm up."""
        return (chest + Vector((side * 0.25, -0.34, -0.23 + 0.005 * breath)), Vector((side * 0.8, 0.35, -0.6)), Vector((side * 0.16, -1, 0.26)), Vector((-side * 0.22, 0.25, 1)), 15)


class Teaching(InTheRing):
    """The old teacher. He speaks first, and then he marvels too."""

    def grip(self, m, s, side, chest, breath, swing):
        speaks = (1 - m.asking) * (1 - m.amazed) if s == 'r' else 0.0
        hand = between(self.on_knee(s, side, breath), self.explaining(side, chest, breath, math.sin(2.2 * m.time)), speaks)
        return between(hand, self.open(side, chest, breath), 0.8 * m.amazed * (1 - m.pleading) * (1 - m.answer))


class Marvelling(InTheRing):
    LATE = {'teacher-grey': 0.0, 'teacher-young': 0.3}

    def share(self, m):
        late = self.LATE.get(self.name, 0.0)
        return min(1.0, max(0.0, (m.amazed - late) / (1 - late)))

    def tilts(self, m):
        return {'spine_01': 3 * m.asking - 3 * self.share(m), 'spine_02': 3 * m.asking - 3 * self.share(m)}

    def grip(self, m, s, side, chest, breath, swing):
        both = 1.0 if self.name == 'teacher-grey' or s == 'l' else 0.0
        return between(self.on_knee(s, side, breath), self.open(side, chest, breath), both * self.share(m) * (1 - 0.8 * m.pleading) * (1 - m.answer))


class Asking(InTheRing):
    """Jesus at twelve. He listens, asks with one hand lifted, and turns to his mother when she has found him. He is dressed larger than he
    is, since the clothes are cut for grown people, and made small again when recorded."""

    GROWN = 1.14

    def __init__(self, member, stage, floor, folder):
        self.stage = stage
        super().__init__(member, stage, floor, folder)
        old = next(m['at'] for m in stage.figures() if m['pose'] == 'teaching')
        self.listens = turn(0, bearing(member['at'], old) - member['facing_deg'], 1) / self.aside

    def towards(self, stage):
        return next(m['at'] for m in stage.figures() if m['pose'] == 'finding')

    def turned(self, m):
        """First to the old teacher, and then to his mother. His eyes go the rest of the way."""
        return lerp(0.55 * self.listens, 0.8, m.turning)

    def tilts(self, m):
        return {'spine_01': 3 * m.asking, 'spine_02': 3 * m.asking, 'neck_01': -3 * m.asking - 7 * m.turning, 'head': -3 * m.asking - 9 * m.turning}

    def grip(self, m, s, side, chest, breath, swing):
        hand = self.on_knee(s, side, breath)
        if s == 'r':
            hand = between(hand, self.explaining(side, chest, breath, math.sin(2.6 * m.time)), m.asking)
        return between(hand, self.open(side, chest, breath), m.answer)

    def _person(self):
        super()._person()
        print(f'[cast] {self.name}: {self.points[:, 2].max() / self.GROWN:.2f} m tall', flush=True)

    def below(self, x, y):
        return super().below(x / self.GROWN, y / self.GROWN) * self.GROWN

    def mark(self, m):
        spin, shift = super().mark(m)
        return spin / self.GROWN, shift

    def _turns(self, m):
        """As for the others, but in his own size."""
        spin, shift = super().mark(m)
        out = {}
        for bone in NECK:
            own = self.bones.solve(bone) @ self.bones.rest[bone].inverted()
            own.translation = own.translation / self.GROWN
            moved = Matrix.Translation(shift) @ Matrix(spin).to_4x4() @ own
            out[bone] = [round(float(v), 6) for v in (*moved.to_quaternion(), *moved.to_translation())]
        return out

    def _live(self, total):
        real_face.live(self.face_keys, self.name, self.head(), self.stage, os.path.dirname(self.folder), total, PRE + 1)

    def head(self):
        about = super().head()
        return {**about, **{key: about[key] / self.GROWN for key in ('eyes', 'front', 'back')}}


class Finding(Person):
    """Mary, who comes up to him and holds out her hands."""

    LOOKS, BOW, NOD, ASIDE_M = LOOKS, 8, 4, 0.12

    def tilts(self, m):
        return {'spine_01': 2 * m.pleading, 'spine_02': 3 * m.pleading, 'neck_01': 4 * m.pleading}

    def grip(self, m, s, side, chest, breath, swing):
        out = (chest + Vector((side * 0.20, -0.29, -0.25 + 0.005 * breath)), Vector((side * 0.6, 0.55, -0.6)), Vector((side * 0.22, -1, 0.10)), Vector((-side * 0.25, 0.10, 1)), 9)
        t = m.pleading
        wrist, *others = between(self.hanging(s, side, breath, swing), out, t)
        return wrist + Vector((side * 0.02, -0.12, 0)) * math.sin(math.pi * t), *others  # round in front, not along her side


class Following(Person):
    """Joseph, a step behind her."""

    LOOKS, BOW, NOD = LOOKS, 6, 6

    def grip(self, m, s, side, chest, breath, swing):
        return self.hanging(s, side, breath, swing)


POSES = {'asking': Asking, 'teaching': Teaching, 'marvelling': Marvelling, 'finding': Finding, 'following': Following}
