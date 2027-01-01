"""The realistic people of the annunciation: Gabriel, who comes in and brings his message, and Mary, who sits at her work and hears it."""
import math

import numpy as np
from mathutils import Vector

from . import geometry as g
from . import real_cloth as cloth
from .real_bake import Take
from .real_teachers import GROWN_UP, InTheRing
from .real_temple import LOOKS as TEMPLE
from .real_temple import Person, between
from .timeline import smoothstep

LOOKS = {
    'mary': {**TEMPLE['mary'], 'stoop': 8, 'nod': 20},
    'gabriel': {
        'face': 'metahuman', 'macro': {'age': 0.40, 'muscle': 0.56, 'weight': 0.45, 'height': 0.62}, 'mix': (0.68, 0.18, 0.14), 'skin': (GROWN_UP, (0.76, 0.65, 0.54)), 'brow': (0.10, 0.07, 0.06),
        'tunic': (0.86, 0.84, 0.78), 'trim': (0.66, 0.52, 0.28), 'belt': (0.74, 0.55, 0.22), 'shines': True, 'hem': 0.07, 'flare': 0.33, 'slender': True, 'throat': 0.012,
        'late': 0.0, 'lift': (0.36, 0.20, -0.33, (-0.25, 0.45, 0.85), (-0.1, 0.9, -0.35)),
    },
}


class Hearing(InTheRing):
    """Mary. She pulls wool apart in her lap, looks up when he comes, puts a hand to her heart, and opens both hands when she says yes."""

    LOOKS = LOOKS

    def __init__(self, member, stage, floor, folder):
        self.where = []
        super().__init__(member, stage, floor, folder)
        fleece = self.material('fleece', {'colour': [0.80, 0.76, 0.67], 'rough': 0.95, 'kind': 'cloth'})
        self.wool = cloth.mesh_object(f'{self.name}-wool', g.puff((0, 0, 0), (0.078, 0.062, 0.046), 34, 0.30, 3, 72, 48), fleece)
        cloth.flat_uv(self.wool, 0.12)

    def towards(self, stage):
        return next(m['at'] for m in stage.figures() if m['pose'] == 'telling')

    def turned(self, m):
        return m.turning

    def tilts(self, m):
        up, bows = m.turning, m.answer
        return {'spine_02': 2 - 3 * up + 3 * bows, 'neck_01': 4 - 13 * up + 5 * bows, 'head': 6 - 17 * up + 7 * bows}

    def lap(self):
        knees = (self.bones.head('calf_l') + self.bones.head('calf_r')) / 2
        return self.bones.head('pelvis').lerp(knees, 0.66) + Vector((0, 0, 0.125))

    def grip(self, m, s, side, chest, breath, swing):
        pull = 0.5 + 0.5 * math.sin(2.4 * m.time)
        work = (self.lap() + Vector((side * (0.105 + 0.022 * pull), 0.035, 0.050 + 0.004 * breath)), Vector((side * 0.8, 0.5, -0.3)),
                Vector((-side * 0.62, -1, -0.10)), Vector((-side * 0.75, 0.1, -0.65)), 30)
        rest = (self.lap() + Vector((side * 0.085, 0.02, 0.020 + 0.002 * breath)), Vector((side * 0.8, 0.5, -0.3)),
                Vector((-side * 0.25, -1, -0.20)), Vector((-side * 0.35, 0, -1)), 16)
        hand = between(work, rest, m.turning)
        if s == 'r':
            heart = (chest + Vector((-0.035, -0.175, -0.125 + 0.004 * breath)), Vector((-0.8, 0.1, -0.75)), Vector((0.90, -0.10, 0.50)), Vector((0.15, 1, 0.0)), 12)
            wrist, *others = between(hand, heart, m.amazed * (1 - m.answer))
            hand = wrist + Vector((0, -0.07, 0)) * math.sin(math.pi * m.amazed), *others  # round her veil, not through it
            hand = between(hand, self.explaining(side, chest, breath, math.sin(2.3 * m.time)), 0.85 * m.asking * (1 - m.amazed))
        given = (chest + Vector((side * 0.17, -0.34, -0.27 + 0.005 * breath)), Vector((side * 0.8, 0.35, -0.6)), Vector((side * 0.10, -1, 0.12)), Vector((-side * 0.18, 0.12, 1)), 3)
        return between(hand, given, m.answer)

    def _note(self, m):
        works = 1 - m.turning
        pull = 0.5 + 0.5 * math.sin(2.4 * m.time)
        self.where.append((np.array(self.lap() + Vector((0, -0.050, 0.030 + 0.022 * works))), 1 + 0.18 * pull * works))

    def _carried(self):
        take, at = Take(self.wool), cloth.points(self.wool)
        take.shape = take._shape(self.wool.data)
        take.frames = [(at * [wide, 1, 1] + spot).astype(np.float32) for spot, wide in self.where]
        return [take]


class Telling(Person):
    """Gabriel. He walks in through the gate, stops before her, and lifts one open hand when he speaks."""

    LOOKS, BOW, NOD, ASIDE_M = LOOKS, 5, 9, 0.13

    def grip(self, m, s, side, chest, breath, swing):
        loose = self.hanging(s, side, breath, swing)
        if s == 'l':
            return loose
        beat = math.sin(1.9 * m.time)
        lifted = (chest + Vector((side * (0.24 + 0.015 * beat), -0.30, -0.035 + 0.020 * beat + 0.004 * breath)), Vector((side * 0.8, 0.3, -0.75)),
                  Vector((side * 0.10, -0.55, 1)), Vector((-side * 0.45, -0.85, 0.35)), 2)
        wrist, *others = between(loose, lifted, m.telling)
        return wrist + Vector((side * 0.03, -0.13, 0)) * math.sin(math.pi * m.telling), *others  # round in front, not along his side

    def tilts(self, m):
        return {'neck_01': 2 * smoothstep(m.arrival)}


POSES = {'hearing': Hearing, 'telling': Telling}
