"""The storybook people of the annunciation: Gabriel, who comes in and brings his message, and Mary, who sits at her work and hears it."""
import math

from . import geometry as g
from . import story
from .story_teachers import ON_KNEES, SEAT_M, InTheRing
from .story_temple import HANGING, SWINGING, Person, both, shapes
from .timeline import lerp, smoothstep

story.LOOKS['gabriel'] = {
    'robe': 'light-core_glow', 'fold': 'paper-shade', 'under': 'cream', 'sash': 'wheat', 'cloth': None, 'band': None,
    'hair': 'hair', 'beard': None, 'height': 1.06, 'nod': 8, 'brow': 0.007, 'brows': (0.021, 0.058), 'kind': 0.009,
    'curls': ((0, -0.043, 0.068), (0.164, 0.151, 0.129), 32, 0.16, 9, 72, 44),  # it leaves his brows free
}
AURA_M = (0.98, 0.98, 1.34)  # half of how wide and how tall the light around him is
AT_WORK = both((0.28, 0.10, 0.44), (0.070, 0.33, 0.43), 78, -28)
TO_HEART = {**AT_WORK, 'east': ((0.28, 0.15, 0.46), (0.045, 0.215, 0.645), 22, -52), 'west': ON_KNEES['west']}
GIVEN = both((0.30, 0.12, 0.43), (0.175, 0.40, 0.445), 102, 180)  # both hands held out low, with the palms up
RISING = {**HANGING, 'east': ((0.34, 0.12, 0.94), (0.32, 0.43, 0.98), 98, 4, -30)}  # on the way up the hand goes round in front
SPEAKS = {**HANGING, 'east': ((0.34, 0.15, 1.00), (0.33, 0.33, 1.24), 14, 8)}  # one open hand, lifted beside him
story.POSES.update({
    'hearing': {**shapes(AT_WORK, TO_HEART, GIVEN), 'seated': True},
    'telling': shapes(HANGING, RISING, SPEAKS, *SWINGING),
})


class Hearing(InTheRing):
    """Mary. She pulls wool apart in her lap, looks up when he comes, puts a hand to her heart, and opens both hands when she says yes."""

    def __init__(self, kit, member, stage):
        super().__init__(kit, member, stage)
        self.wool = kit.mesh(member['id'] + '-wool', g.puff((0, 0, 0), (0.085, 0.070, 0.055), 20, 0.28, 3, 40, 26), 'white', self.body)

    def _lap(self, kit, name, look):
        """One wide skirt over both knees, which falls to her feet."""
        def skirt(points):
            """Rounded slabs: across, a skirt is twice as wide as it is thick."""
            verts, faces = g.tube([(0, y, z, r) for y, z, r in points], 32)
            return [(x * 2.0, y, z) for x, y, z in verts], faces
        kit.mesh(name + '-skirt', skirt([(0.0, 0.11, 0.125), (0.22, 0.115, 0.125), (0.335, 0.085, 0.118), (0.375, -0.01, 0.116), (0.385, -0.11, 0.122), (0.39, -0.205, 0.130)]), look['robe'], self.body)
        kit.mesh(name + '-hem', skirt([(0.39, -0.18, 0.124), (0.39, -0.236, 0.127)]), look['under'], self.body)
        for side in (-1, 1):
            kit.mesh(f'{name}-foot{side}', g.ellipsoid((side * 0.085, 0.475, 0.045 - SEAT_M), (0.056, 0.110, 0.042), 16, 10), 'skin', self.body)

    def towards(self, stage):
        return next(m['at'] for m in stage.figures() if m['pose'] == 'telling')

    def turned(self, m):
        return m.turning

    def reach(self, m):
        return m.amazed * (1 - m.answer), max(0.55 * m.asking, m.answer)

    def look_up(self, m):
        return 26 * m.turning - 13 * m.answer

    def update(self, m):
        super().update(m)
        works = 1 - m.turning
        beat = math.sin(2.4 * m.time)
        self.wool.location = (0.012 * beat * works, 0.315, lerp(0.285, 0.400, works))
        self.wool.scale = (1 + 0.16 * works * (0.5 + 0.5 * beat), 1, 1)
        for (hand, *_), side in zip(self.hands, (1, -1), strict=True):
            hand.location[0] += side * 0.014 * works * (0.5 + 0.5 * beat)


class Telling(Person):
    """Gabriel. He walks in through the gate, stops before her, and lifts one open hand when he speaks."""

    def __init__(self, kit, member, stage):
        super().__init__(kit, member, stage)
        kit.mesh(member['id'] + '-locks', g.puff((0, -0.050, -0.012), (0.160, 0.138, 0.152), 30, 0.10, 4, 64, 40), 'hair', self.neck)  # down to his collar
        hull = g.ellipsoid((0, 0, 0), AURA_M, 64, 40)
        ways = [[c / r ** 2 for c, r in zip(corner, AURA_M, strict=True)] for corner in hull[0]]  # the shader finds his middle from these
        aura = kit.mesh(member['id'] + '-aura', hull, 'aura', self.body, normals=[[c / math.hypot(*way) for c in way] for way in ways])
        aura.location = (0, 0, 0.96)

    def reach(self, m):
        up = 2 * m.telling * (0.90 + 0.10 * math.sin(1.9 * m.time))
        return 1 - abs(1 - up), max(0.0, up - 1), *self.swing(m)

    def look_up(self, m):
        return -6 * smoothstep(m.arrival)  # down to her, who sits


POSES = {'hearing': Hearing, 'telling': Telling}
