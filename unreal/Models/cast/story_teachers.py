"""The storybook people around Jesus at twelve in the temple: the boy, the teachers in the ring, and his parents who find him."""
import math

from . import geometry as g
from . import story
from .story_temple import HANGING, SWINGING, Person, both, shapes
from .timeline import bearing, lerp, turn

story.LOOKS.update({
    'boy': {
        'robe': 'cream', 'fold': 'wheat-deep', 'under': 'white', 'sash': 'blue-pale', 'cloth': None, 'band': None,
        'hair': 'hair', 'beard': None, 'height': 0.82, 'nod': 0, 'brow': 0.007,
        'curls': ((0, -0.036, 0.074), (0.160, 0.150, 0.120), 34, 0.12, 5, 72, 44),  # short hair, and brows that it leaves free: half hidden they look angry
        'brows': (0.022, 0.052),
    },
    'teacher-old': {
        'robe': 'paper-shade', 'fold': 'stone', 'under': 'white', 'sash': 'blue-deep', 'cloth': 'white', 'band': 'blue-deep',
        'hair': 'grey-hair', 'beard': 1.75, 'height': 1.0, 'nod': 6,
    },
    'teacher-grey': {
        'robe': 'sage', 'fold': 'sage-deep', 'under': 'cream', 'sash': 'cream-deep', 'cloth': 'cream', 'band': 'terracotta',
        'hair': 'stone', 'beard': 1.45, 'height': 1.03, 'nod': 6,
    },
    'teacher-young': {
        'robe': 'wheat', 'fold': 'wheat-deep', 'under': 'cream', 'sash': 'terracotta', 'cloth': 'paper-shade', 'band': 'sage-deep',
        'hair': 'hair', 'beard': 1.2, 'height': 1.02, 'nod': 6,
    },
})
ON_KNEES = both((0.29, 0.11, 0.42), (0.15, 0.35, 0.275), 86)
ONE_HAND = {**ON_KNEES, 'east': ((0.33, 0.17, 0.52), (0.25, 0.43, 0.70), 42)}  # what somebody does with a hand who explains something
OPEN = both((0.34, 0.15, 0.52), (0.30, 0.40, 0.68), 52, 12)
HELD_OUT = both((0.31, 0.15, 0.93), (0.21, 0.45, 1.00), 66, 6)
story.POSES.update({
    'asking': {**shapes(ON_KNEES, ONE_HAND, OPEN), 'seated': True},
    'teaching': {**shapes(ON_KNEES, ONE_HAND, OPEN), 'seated': True},
    'marvelling': {**shapes(ON_KNEES, OPEN), 'seated': True},
    'finding': shapes(HANGING, HELD_OUT, *SWINGING),
    'following': shapes(HANGING, *SWINGING),
})
SEAT_M = 0.28  # how high the bench is for somebody of full height
BENCH = (0.84, 0.54)  # wide and deep


class InTheRing(story.Figure):
    """Somebody who sits on a low bench, with both feet on the ground, and looks at whoever `towards` gives, with the body a little and with the head for the rest."""

    BODY = 0.25  # the share of the way that the body turns

    def __init__(self, kit, member, stage):
        super().__init__(kit, member, stage.focus())
        x, y = member['at']
        bench = kit.empty(member['id'] + '-seat', (x, y, kit.ground(x, y)))
        bench.rotation_euler = (0, 0, -math.radians(member['facing_deg']))
        kit.mesh(member['id'] + '-bench', g.box((*BENCH, SEAT_M * self.height - 0.01), (0, -0.09, 0)), 'stone', bench, smooth=False)
        self.body.location = (0, 0, SEAT_M)
        self.aside = turn(0, bearing(member['at'], self.towards(stage)) - member['facing_deg'], 1)

    def _lap(self, kit, name, look):
        """Legs that hang over the front of the bench, seen from its top, and the robe between them."""
        drape = [(0, 0.02, 0.115, 0.125), (0, 0.24, 0.12, 0.116), (0, 0.338, 0.085, 0.108), (0, 0.375, 0.0, 0.104), (0, 0.385, -0.10, 0.110), (0, 0.39, -0.20, 0.118)]
        kit.mesh(name + '-drape', g.tube(drape, 20), look['robe'], self.body)
        kit.mesh(name + '-hem', g.tube([(0, 0.39, -0.17, 0.110), (0, 0.39, -0.232, 0.114)], 20), look['under'], self.body)
        for side in (-1, 1):
            leg = [(side * 0.12, 0.02, 0.125, 0.125), (side * 0.125, 0.24, 0.125, 0.12), (side * 0.125, 0.335, 0.095, 0.112), (side * 0.125, 0.37, 0.0, 0.106), (side * 0.125, 0.38, -0.10, 0.112), (side * 0.125, 0.385, -0.20, 0.12)]
            kit.mesh(f'{name}-leg{side}', g.tube(leg, 20), look['robe'], self.body)
            hem = [(side * 0.125, 0.385, -0.17, 0.112), (side * 0.125, 0.385, -0.232, 0.116)]
            kit.mesh(f'{name}-hem{side}', g.tube(hem, 20), look['under'], self.body)
            kit.mesh(f'{name}-foot{side}', g.ellipsoid((side * 0.125, 0.46, 0.045 - SEAT_M), (0.056, 0.115, 0.042), 16, 10), 'skin', self.body)

    def towards(self, stage):
        return stage.focus()

    def turned(self, m):
        """How far they have turned that way, 0 to 1."""
        return 1.0

    def update(self, m):
        super().update(m)
        way = math.radians(self.aside * self.turned(m))
        self.root.rotation_euler[2] -= way * self.BODY
        self.neck.rotation_euler[2] -= way * (1 - self.BODY)


class Asking(InTheRing):
    """Jesus at twelve. He listens, asks with one hand lifted, and turns to his mother when she has found him."""

    BODY = 0.45

    def __init__(self, kit, member, stage):
        super().__init__(kit, member, stage)
        old = next(m['at'] for m in stage.figures() if m['pose'] == 'teaching')
        self.listens = turn(0, bearing(member['at'], old) - member['facing_deg'], 1) / self.aside

    def towards(self, stage):
        return next(m['at'] for m in stage.figures() if m['pose'] == 'finding')

    def turned(self, m):
        """First to the old teacher, and then to his mother. His eyes go the rest of the way."""
        return lerp(0.55 * self.listens, 0.8, m.turning)

    def reach(self, m):
        return m.asking * (0.86 + 0.14 * math.sin(2.6 * m.time)), m.answer

    def look_up(self, m):
        return 4 * m.asking + 15 * m.turning


class Marvelling(InTheRing):
    LATE = {'teacher-grey': 0.0, 'teacher-young': 0.3}

    def reach(self, m):
        late = self.LATE.get(self.member['id'], 0.0)
        return (min(1.0, max(0.0, (m.amazed - late) / (1 - late))) * (1 - 0.8 * m.pleading) * (1 - m.answer),)

    def look_up(self, m):
        return 5 * m.amazed


class Teaching(InTheRing):
    """The old teacher. He speaks first, and then he marvels too."""

    def reach(self, m):
        speaks = (1 - m.asking) * (1 - m.amazed) * min(1.0, m.time / 0.8)
        return speaks * (0.75 + 0.25 * math.sin(2.2 * m.time)), 0.8 * m.amazed * (1 - m.pleading) * (1 - m.answer)

    def look_up(self, m):
        return 5 * m.amazed


class Finding(Person):
    """Mary, who comes up to him and holds out her hands."""

    def reach(self, m):
        return m.pleading, *self.swing(m)


class Following(Person):
    def reach(self, m):
        return self.swing(m)


POSES = {'asking': Asking, 'teaching': Teaching, 'marvelling': Marvelling, 'finding': Finding, 'following': Following}
