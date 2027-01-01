"""The storybook people of the visitation: Mary, who comes up the path in haste, and Elizabeth, who goes to meet her."""
import math

import bpy
import numpy as np

from . import geometry as g
from . import story
from .story_temple import HANGING, RISING, SWINGING, Person, Thankful, both, shapes
from .timeline import lerp, smoothstep

story.LOOKS['elizabeth'] = {
    'robe': 'terracotta', 'fold': 'terracotta-deep', 'under': 'cream', 'sash': 'cream', 'cloth': 'wheat', 'band': None,
    'hair': 'grey-hair', 'beard': None, 'height': 0.92, 'nod': 14, 'brow': 0.006, 'kind': 0.007,
}
BOW_DEG = 7  # how far a figure who has arrived leans ahead
APART_M = 0.776  # from one to the other when they have met
BELLY_M = 0.165  # how far it stands out
BELLY = (1.07, 0.0), (1.00, 0.22), (0.90, 0.80), (0.80, 1.0), (0.70, 0.94), (0.45, 0.62), (0.16, 0.22), (0.05, 0.1)  # how high, and how much of that the robe is out there
ROBE = [(0.285, 0.16), (0.29, 0.18), (0.25, 0.5), (0.205, 0.86), (0.215, 0.98), (0.21, 1.1), (0.17, 1.2), (0.075, 1.265)]  # as in story.py
ON_BELLY = both((0.315, 0.05, 0.93), (0.190, 0.240, 0.850), 180, 76, -40)
UNDER_BELLY = both((0.315, 0.04, 0.88), (0.180, 0.255, 0.700), 180, 98, -42)
ON_TOP, BELOW = (80, 0), (100, 180)  # which way the hands lie in each other: her palms down, and the other's palms up

SINGING = both((0.345, 0.03, 1.02), (0.385, 0.10, 1.31), 4, 18)  # wide, or her hands would come before the other's face


def clasped(height, up_m, tips):
    """Both hands held out to the other's, which they meet half way. A figure is drawn upright at full size, so the bow and the size come off."""
    bow, ahead = math.radians(BOW_DEG), (APART_M / 2 - 0.045) / height
    up = up_m / height
    hand = (0.115, ahead * math.cos(bow) - up * math.sin(bow), ahead * math.sin(bow) + up * math.cos(bow))
    return both((0.285, 0.10, 0.90), hand, *tips)


def rounded(mesh):
    """Cloth with the child under it: pushed out in front, most at the height of the belly, and hanging from there."""
    heights, shares = zip(*reversed(BELLY))

    def pushed(x, y, z):
        ahead = max(0.0, y / (math.hypot(x, y) or 1))
        out = BELLY_M * ahead ** 1.4 * float(np.interp(z, heights, shares))
        return x * (1 + 0.35 * out), y + out, z
    return [pushed(*v) for v in mesh[0]], mesh[1]


def joined(m):
    """How far their hands have met: when she has come near, and until the other lifts hers to sing."""
    return smoothstep((m.giving - 0.62) / 0.34)


TO_MARY = clasped(story.LOOKS['elizabeth']['height'], 0.985, BELOW)
TO_ELIZABETH = clasped(story.LOOKS['mary']['height'], 1.030, ON_TOP)
AT_REST = {**HANGING, 'west': UNDER_BELLY['west']}
story.POSES.update({
    'visiting': shapes(HANGING, TO_ELIZABETH, RISING, SINGING, *SWINGING),
    'welcoming': shapes(AT_REST, ON_BELLY, TO_MARY, *({**arms, 'west': UNDER_BELLY['west']} for arms in SWINGING)),
})


class Visiting(Person):
    """Mary. She comes in with quick steps, lets Elizabeth take her hands, and lifts her face and her hands for her song."""

    def reach(self, m):
        p = m.praise
        return joined(m) * (1 - p) ** 2, 2 * p * (1 - p), p * p, *self.swing(m)

    def look_up(self, m):
        return 18 + 22 * m.praise

    def update(self, m):
        super().update(m)
        self.body.rotation_euler[0] += math.radians(6 * m.praise)  # upright again


class Welcoming(Thankful):
    """Elizabeth. One hand lies under her belly. When the child leaps, both hands go to it, and then she goes to Mary."""

    def __init__(self, kit, member, stage):
        super().__init__(kit, member, stage)
        name, look = member['id'], story.LOOKS[member['look']]
        for part in ('robe', 'sash', 'sash-end0', 'sash-end1'):
            bpy.data.objects.remove(bpy.data.objects[f'{name}-{part}'])
        up = np.linspace(ROBE[1][1], ROBE[-1][1], 44)
        rows = [ROBE[0], *zip(np.interp(up, [z for _, z in ROBE], [r for r, _ in ROBE]), up)]
        kit.mesh(name + '-robe', rounded(g.lathe([tuple(map(float, row)) for row in rows], 96, 0.82, 9, 0.085)), look['robe'], self.body)
        for k in range(5):
            fold = bpy.data.objects[f'{name}-fold{k}'].data
            for v, at in zip(fold.vertices, rounded(([tuple(v.co) for v in fold.vertices], []))[0]):
                v.co = at
        girdle = g.tube([(0.224 * math.sin(a), 0.187 * math.cos(a), 1.045, 0.021) for a in (math.tau * k / 48 for k in range(49))], 10, 1)
        kit.mesh(name + '-girdle', rounded(girdle), look['sash'], self.body)

    def reach(self, m):
        held, sings = joined(m), smoothstep((m.praise - 0.15) / 0.6)
        return max(m.amazed * (1 - held), held * sings), held * (1 - sings), *self.swing(m)

    def look_up(self, m):
        return lerp(-6, 10, m.turning) - 14 * m.amazed


POSES = {'visiting': Visiting, 'welcoming': Welcoming}
