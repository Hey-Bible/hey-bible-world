"""The realistic people of the visitation: Mary, who comes up the path in haste, and Elizabeth, who goes to meet her."""
import math

import numpy as np
from mathutils import Vector

from .real_temple import LOOKS as TEMPLE
from .real_temple import Person, between
from .timeline import lerp, smoothstep

APART_M = 0.776  # from one to the other when they have met

LOOKS = {
    'mary': TEMPLE['mary'],
    'elizabeth': {
        **TEMPLE['anna'], 'macro': {'gender': 0.0, 'age': 0.80, 'muscle': 0.40, 'weight': 0.50, 'height': 0.42, 'cupsize': 0.45},
        'shape': {'stomach/stomach-pregnant-incr': 1.0}, 'belt_up': 0.11, 'light_hands': True, 'tunic': (0.35, 0.21, 0.15), 'veil': (0.46, 0.37, 0.25), 'hem': 0.07, 'flare': 0.34,
    },
}


def joined(m):
    """How far their hands have met: when she has come near, and until the other lifts hers to sing."""
    return smoothstep((m.giving - 0.62) / 0.34)


class Meeting(Person):
    """One of the two. Hands that meet lie in each other half way between them, one pair with the palms up and the other on top."""

    LOOKS = LOOKS
    BOW, NOD, ASIDE_M = 3, 5, 0.13
    UP_M, PALM = 1.02, 1  # how high the hands are held, and where the palms look

    def clasped(self, side, breath):
        wrist = Vector((side * 0.105, -(APART_M / 2 - 0.085), self.UP_M + 0.002 * breath))
        return wrist, Vector((side * 0.75, 0.45, -0.55)), Vector((-side * 0.10, -1, -0.03 * self.PALM)), Vector((0, -0.05, self.PALM)), 14


class Visiting(Meeting):
    """Mary. She comes in with quick steps, lets Elizabeth take her hands, and lifts her face and her hands for her song."""

    UP_M, PALM = 1.065, -1

    def tilts(self, m):
        return {'spine_03': -4 * m.praise, 'neck_01': -9 * m.praise, 'head': -13 * m.praise}

    def grip(self, m, s, side, chest, breath, swing):
        loose, held = self.hanging(s, side, breath, swing), joined(m)
        wrist, *others = between(loose, self.clasped(side, breath), held)
        hand = wrist + Vector((side * 0.02, -0.08, 0)) * math.sin(math.pi * held), *others
        lifted = (chest + Vector((side * 0.34, -0.17, 0.04 + 0.006 * breath)), Vector((side * 0.8, 0.2, -0.8)), Vector((side * 0.22, -0.30, 1)), Vector((-side * 0.25, -0.8, 0.35)), 12)
        wrist, *others = between(hand, lifted, m.praise)
        return wrist + Vector((side * 0.06, -0.04, 0)) * math.sin(math.pi * m.praise), *others


class Welcoming(Meeting):
    """Elizabeth. One hand lies on her belly. When the child leaps, both hands go to it, and then she goes to Mary."""

    def tilts(self, m):
        down = 1 - m.turning + 0.9 * m.amazed
        return {'spine_02': 2 * down, 'neck_01': 6 * down, 'head': 9 * down - 3 * m.turning}

    def belly(self, side, up):
        """The wrist of a hand that lies on her belly, `up` metres above its middle. It is measured on the body. There is room for the cloth under the hand, or it would be caught there."""
        if not hasattr(self, 'front'):
            at = self.points[self.trunk & (np.abs(self.points[:, 0]) < 0.03)]
            self.front = Vector(at[np.argmin(np.where((at[:, 2] > 0.75) & (at[:, 2] < 1.2), at[:, 1], 9.0))]) - self.joint('pelvis')
            print(f'{self.name}: her belly is {-self.front.y:.3f} m before her hips and {self.front.z:.3f} m above them')
        return self.bones.head('pelvis') + self.front + Vector((side * 0.140, 0.016, up))

    def grip(self, m, s, side, chest, breath, swing):
        # One hand lies a little higher than the other, both flat and with the fingers round her.
        on = (self.belly(side, (0.055 if s == 'r' else -0.045) + 0.003 * breath), Vector((side * 0.85, 0.45, -0.3)), Vector((-side, -0.34, -0.20 if s == 'r' else 0.02)), Vector((-side * 0.34, 1, -0.05 if s == 'r' else 0.25)), 6)
        under = (self.belly(side, -0.060 + 0.003 * breath), Vector((side * 0.85, 0.45, -0.3)), Vector((-side, -0.34, 0.02)), Vector((-side * 0.34, 1, 0.30)), 6)
        rest = self.hanging(s, side, breath, swing) if s == 'r' else under
        held, sings = joined(m), smoothstep((m.praise - 0.15) / 0.6)
        felt = m.amazed * (1 - held)
        wrist, *others = between(rest, on, felt)
        hand = wrist + Vector((side * 0.03, -0.09 if s == 'r' else -0.03, 0)) * math.sin(math.pi * felt), *others
        wrist, *others = between(hand, self.clasped(side, breath), held)
        hand = wrist + Vector((side * 0.02, -0.06 * (1 - lerp(0, 1, held)), 0)) * math.sin(math.pi * held), *others
        wrist, *others = between(hand, on, sings * held)
        return wrist + Vector((side * 0.02, -0.03, 0)) * math.sin(math.pi * sings * held), *others


POSES = {'visiting': Visiting, 'welcoming': Welcoming}
