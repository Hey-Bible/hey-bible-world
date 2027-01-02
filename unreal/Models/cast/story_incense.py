"""Zechariah in the storybook look, as a priest who burns incense in the temple, and cannot speak when Gabriel has left him no doubt."""
import math

from . import geometry as g
from . import story
from .story_temple import HANGING, Person, shapes
from .timeline import Walk, bearing, smoothstep, turn

story.LOOKS['priest'] = {
    'robe': 'white', 'fold': 'paper-shade', 'under': 'cream', 'sash': 'terracotta', 'cloth': None, 'band': None, 'cap': 'white', 'trim': 'paper-shade',
    'hair': 'grey-hair', 'beard': 1.9, 'height': 1.0, 'nod': 8, 'barefoot': True,
}
LEFT = ((-0.29, 0.12, 0.90), (-0.105, 0.345, 0.905), 105, -180, -30)  # his left hand lies under the bowl all the time
BOWL_M = (-0.050, 0.395, 0.948)
CARRIES = ((0.29, 0.12, 0.90), (0.055, 0.365, 0.905), 105, 180, 30)
TAKES = ((0.33, 0.14, 1.07), (0.030, 0.345, 1.105), 146, -14, 30)  # the fingers in the bowl
STREWS = ((0.27, 0.32, 1.13), (0.055, 0.645, 1.255), 118, -6, 4)  # and over the coals
AFRAID = ((0.34, 0.13, 1.07), (0.255, 0.335, 1.325), 6, 6)
OLD = ((0.31, 0.15, 0.96), (0.065, 0.225, 1.125), 22, -52)  # "I am an old man"
TO_MOUTH = ((0.31, 0.19, 1.02), (0.040, 0.222, 1.262), 4, -34)  # his fingers on his lips
RISING = ((0.34, 0.15, 0.96), (0.300, 0.400, 1.02), 90, 4, -20)  # on the way up the hand goes round in front of him
RIGHT = (CARRIES, TAKES, STREWS, HANGING['east'], RISING, AFRAID, OLD, TO_MOUTH)
story.POSES['burning-incense'] = {'east': list(RIGHT), 'west': [LEFT] * len(RIGHT)}
FULL_TURN = 0.86  # how much of the way to the angel his body turns: his head does the rest


def span(t, begin, end):
    return smoothstep((t - begin) / (end - begin))


def strewing(m):
    """What his right hand does with the incense: how far it is in the bowl, over the coals, back before
    his chest, so that it does not go down through the altar, and done."""
    t = m.giving
    takes = span(t, 0.03, 0.20) * (1 - span(t, 0.28, 0.48))
    strews = span(t, 0.28, 0.48) * (1 - span(t, 0.72, 0.85))
    done = span(t, 0.85, 0.99)
    return takes, strews, span(t, 0.72, 0.85) * (1 - done), done


def lifted(m):
    """How far his right hand is at each thing that it does after that: afraid, asking, and silenced."""
    return m.amazed, m.asking, m.silenced


class Turning(Walk):
    """He comes to the altar, and there he turns to somebody who was not there before."""

    def __init__(self, member, other):
        super().__init__(member)
        self.other = bearing(member['at'], other)

    def turned(self, m):
        return turn(super().turned(m), self.other, FULL_TURN * m.turning)


def angel(stage):
    return next(m['at'] for m in stage.figures() if m['pose'] == 'telling')


class Burning(Person):
    """Zechariah. He brings the incense, puts it on the coals, turns to the light and is afraid, asks, and then no word comes out."""

    def __init__(self, kit, member, stage):
        super().__init__(kit, member, stage)
        self.walk = Turning(member, angel(stage))
        name, gold = member['id'], 'wheat-deep'
        bowl = self.bowl = kit.empty(name + '-bowl', BOWL_M, self.body)
        kit.mesh(name + '-gold', g.lathe([(0.030, -0.030), (0.034, -0.024), (0.022, -0.016), (0.062, 0.006), (0.082, 0.040), (0.076, 0.041), (0.055, 0.012), (0.004, 0.004)], 36), gold, bowl)
        kit.mesh(name + '-incense', g.puff((0, 0, 0.022), (0.056, 0.056, 0.018), 16, 0.25, 2, 32, 18), 'cream-deep', bowl)

    def _cap(self, kit, name, look):
        """A cap of wound linen, as Exodus 39:28 gives it to priests. His gray hair shows under it, and his ears."""
        deep = story.HEAD_R[1] / story.HEAD_R[0]
        kit.mesh(name + '-hair', g.puff((0, -0.036, -0.004), (0.157, 0.134, 0.122), 26, 0.16, 5, 56, 36), look['hair'], self.neck)
        for side in (-1, 1):
            kit.mesh(f'{name}-ear{side}', g.ellipsoid((side * 0.154, 0.016, -0.012), (0.022, 0.030, 0.038), 12, 8), 'skin', self.neck)
        cap = kit.empty(name + '-headwear', (0, -0.006, 0.006), self.neck)
        cap.rotation_euler = (math.radians(7), 0, 0)  # higher over his brow
        kit.mesh(name + '-cap', g.lathe([(0.140, 0.070), (0.160, 0.082), (0.168, 0.130), (0.150, 0.178), (0.100, 0.214), (0.040, 0.228), (0.003, 0.230)], 48, deep), look['cap'], cap)
        for k, (wide, up, lean, aside) in enumerate(((0.160, 0.094, 5, 4), (0.166, 0.120, -7, -5), (0.158, 0.149, 8, 3), (0.136, 0.178, -8, 6), (0.104, 0.203, 6, -8))):
            ring = [(wide * math.cos(a), wide * deep * math.sin(a), up + wide * (math.sin(math.radians(lean)) * math.cos(a) + math.sin(math.radians(aside)) * math.sin(a)), 0.0205) for a in (math.tau * i / 40 for i in range(41))]
            kit.mesh(f'{name}-wound{k}', g.tube(ring, 12, 1), look['cap'] if k % 2 else look['trim'], cap)

    def reach(self, m):
        takes, strews, back, done = strewing(m)
        afraid, asks, silent = lifted(m)
        ups = [done * up for up in (afraid, asks, silent)]
        total = min(1.0, sum(ups))
        rising = 4 * total * (1 - total) * 0.55  # halfway up it is out in front
        rest = [up * (1 - rising) for up in ups]
        rest[1] += back
        return takes, strews, done * (1 - total) * (1 - rising), done * rising, *rest

    def look_up(self, m):
        prays = span(m.giving, 0.8, 1.0) * (1 - m.turning)
        return -9 * prays - 6 * strewing(m)[1] + 13 * m.turning - 3 * m.silenced

    def update(self, m):
        super().update(m)
        self.body.rotation_euler[0] += math.radians(7 * m.amazed - 3 * strewing(m)[1])  # he draws back from the light


POSES = {'burning-incense': Burning}
