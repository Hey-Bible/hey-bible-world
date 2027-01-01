"""The storybook people of the presentation in the temple: who carries the child, who takes him, the birds, and Anna."""
import math

from . import geometry as g
from . import story
from .handover import Meeting, lying
from .timeline import Moment, lerp, turn

story.LOOKS.update({
    'simeon': {
        'robe': 'cream-deep', 'fold': 'wheat-deep', 'under': 'cream', 'sash': 'terracotta', 'cloth': 'white', 'band': 'blue',
        'hair': 'grey-hair', 'beard': 1.7, 'height': 0.99, 'nod': 14,
    },
    'anna': {
        'robe': 'sage-deep', 'fold': 'ink', 'under': 'cream', 'sash': 'stone', 'cloth': 'paper-shade', 'band': None,
        'hair': 'grey-hair', 'beard': None, 'height': 0.89, 'nod': 14, 'brow': 0.006,
    },
})
AHEAD_M, UP_M = 0.29, 0.955  # where the child lies before the body


def both(elbow, hand, angle, tip=0, turned=0):
    """The same for both arms, given for the right one."""
    return {side: ((s * elbow[0], *elbow[1:]), (s * hand[0], *hand[1:]), angle, s * tip, s * turned) for side, s in (('east', 1), ('west', -1))}


HANGING = both((0.29, 0.03, 0.92), (0.27, 0.14, 0.74), 190, turned=-65)  # palms to the body
FOLDED = both((0.28, 0.10, 0.92), (0.07, 0.27, 0.96), 70, -35)
HOLDING = both((0.29, 0.12, 0.90), (0.165, 0.36, 0.90), 70)
RISING = both((0.33, 0.16, 0.90), (0.27, 0.50, 0.98), 95)  # on the way up the hands go round in front
LIFTED = both((0.35, 0.12, 1.02), (0.31, 0.27, 1.33), 12, 14)


def swung(ahead):
    """Hanging arms in the middle of a step: one hand ahead and the other behind, `ahead` is 1 when it is the right one."""
    out = {}
    for name, s in (('east', ahead), ('west', -ahead)):
        elbow, hand, angle, *turned = HANGING[name]
        out[name] = (elbow[0], elbow[1] + 0.045 * s, elbow[2]), (hand[0], hand[1] + 0.125 * s, hand[2] + 0.02), angle - 22 * s, *turned
    return out


SWINGING = swung(1), swung(-1)


def shapes(*arms):
    return {side: [a[side] for a in arms] for side in ('east', 'west')}


story.POSES.update({
    'carrying-birds': shapes(HOLDING, HOLDING),
    'giving-thanks': shapes(HANGING, RISING, LIFTED, *SWINGING),
})


class Person(story.Figure):
    def __init__(self, kit, member, stage):
        super().__init__(kit, member, stage.focus())

    def swing(self, m):
        """How far each of the two shapes in SWINGING is reached, in time with the steps."""
        stride, pace = self.walk.step(m)
        s = pace * math.sin(math.tau * stride + self.phase)
        return max(0.0, s), max(0.0, -s)


class Handing(Person):
    """One of the two who hold the child. Their arms have a shape for every step of the way, so that the hands stay with him."""

    STEPS = 36
    BOW_DEG = 7  # how far a figure who has arrived leans ahead
    GIVES = True

    def __init__(self, kit, member, stage):
        self.hold = Meeting(stage.figures(), AHEAD_M, UP_M)
        super().__init__(kit, member, stage)

    def free(self, m):
        """0 while the hands are with the child, 1 while they are not."""
        raise NotImplementedError

    def arms(self, member):
        size, bow = story.LOOKS[member['look']]['height'], math.radians(self.BOW_DEG)
        out = {'east': [], 'west': []}
        for k in range(self.STEPS + 1):
            m = Moment('', 0.0, 0.0, 0.0, 0.0, arrival=1.0, arrived=True, giving=k / self.STEPS)
            free = self.free(m)
            for (side, name), (at, fingers) in zip(((1, 'east'), (-1, 'west')), self.hold.hands(m, self.GIVES).values()):
                x, y, z = (v / size for v in at)
                hand = (x, y * math.cos(bow) - z * math.sin(bow), y * math.sin(bow) + z * math.cos(bow))
                shoulder = (side * 0.135, 0.0, 1.135)
                elbow = lerp(shoulder, hand, 0.5)
                elbow = (elbow[0] + side * 0.13, elbow[1] - 0.03, min(elbow[2] - 0.09, hand[2] + 0.02))
                yaw = math.degrees(math.atan2(-fingers[0], fingers[1]))
                if out[name]:  # the short way round from the shape before
                    yaw = turn(self.last[name], yaw, 1)
                held, (elbow_free, hand_free, *tips) = (elbow, hand, 105, side * 180, yaw), self.FREE[name]
                self.last = {**getattr(self, 'last', {}), name: yaw}
                tips = (*tips, 0, 0)[:3]
                out[name].append((lerp(elbow, elbow_free, free), lerp(hand, hand_free, free), *lerp(held[2:], tips, free)))
        return out

    def reach(self, m):
        at = m.giving * self.STEPS
        return tuple(max(0.0, 1 - abs(at - k)) for k in range(1, self.STEPS + 1))


class Giver(Handing):
    FREE = FOLDED

    def free(self, m):
        return self.hold.gives(m)

    def look_up(self, m):
        return 12 * self.hold.gives(m)  # from the child in her arms to the man who holds him


class Taker(Handing):
    FREE, GIVES = HANGING, False

    def free(self, m):
        return 1 - self.hold.takes(m)

    def arms(self, member):
        out = super().arms(member)
        return {side: out[side] + [arms[side] for arms in SWINGING] for side in out}

    def reach(self, m):
        return *super().reach(m), *self.swing(m)

    def look_up(self, m):
        return lerp(-8 * self.hold.takes(m), 36, m.praise)


class Thankful(Person):
    """Anna. White hair shows under her veil, and lines on her face tell her age."""

    def __init__(self, kit, member, stage):
        super().__init__(kit, member, stage)

        def line(points, radius):
            return g.tube([(*g.on_ellipsoid(story.HEAD, story.HEAD_R, x, z, 0.0015), radius) for x, z in points], 8, 4)

        name = member['id']
        for s in (-1, 1):  # parted in the middle
            locks = [line([(s * (0.004 + 0.012 * k), 0.150 - 0.004 * k), (s * (0.050 + 0.014 * k), 0.126 - 0.006 * k), (s * (0.094 + 0.010 * k), 0.076 - 0.008 * k), (s * (0.118 + 0.004 * k), 0.020)], 0.011) for k in range(3)]
            kit.mesh(f'{name}-locks{s}', g.merge(*locks), 'white', self.neck)
            wrinkles = [[(s * 0.100, 0.026), (s * 0.114, 0.034)], [(s * 0.101, 0.014), (s * 0.117, 0.014)], [(s * 0.040, -0.036), (s * 0.052, -0.058), (s * 0.050, -0.078)], [(s * 0.034, -0.010), (s * 0.058, -0.017), (s * 0.080, -0.010)]]
            kit.mesh(f'{name}-lines{s}', g.merge(*(line(w, 0.0024) for w in wrinkles)), 'skin-deep', self.neck)
        kit.mesh(name + '-forehead', g.merge(*(line([(-0.032, z), (0, z + 0.004), (0.032, z)], 0.0022) for z in (0.088, 0.101))), 'skin-deep', self.neck)

    def reach(self, m):
        t = m.thanks
        return 2 * t * (1 - t), t * t, *self.swing(m)

    def look_up(self, m):
        return 28 * m.thanks


class WithBirds(Person):
    """Joseph, with a basket and two doves in it."""

    def __init__(self, kit, member, stage):
        super().__init__(kit, member, stage)
        name = member['id']
        basket = kit.empty(name + '-basket', (0, 0.36, 0.84), self.body)
        kit.mesh(name + '-wicker', g.lathe([(0.115, 0.0), (0.150, 0.05), (0.160, 0.10), (0.150, 0.105), (0.02, 0.06)], 36, 0.85), 'wheat-deep', basket)
        for k, up in enumerate((0.035, 0.070)):
            r = 0.143 + 0.012 * k
            kit.mesh(f'{name}-weave{k}', g.tube([(r * math.cos(a), 0.85 * r * math.sin(a), up, 0.007) for a in (math.tau * i / 24 for i in range(25))], 8, 2), 'brown', basket)
        handle = [(0.155 * math.cos(a), 0, 0.09 + 0.17 * math.sin(a), 0.009) for a in (math.pi * i / 10 for i in range(11))]
        kit.mesh(name + '-handle', g.tube(handle, 8, 2), 'brown', basket)
        self.doves = [self._dove(kit, f'{name}-dove{k}', side, basket) for k, side in enumerate((-1, 1))]

    @staticmethod
    def _dove(kit, name, side, basket):
        body = kit.empty(name, (side * 0.068, 0.0, 0.125), basket)
        body.rotation_euler = (0, 0, math.radians(-side * 16))
        kit.mesh(name + '-body', g.ellipsoid((0, 0, 0), (0.052, 0.082, 0.050), 22, 14), 'paper-shade', body)
        kit.mesh(name + '-tail', g.tube([(0, -0.06, 0.005, 0.030), (0, -0.13, 0.022, 0.026), (0, -0.155, 0.026, 0.010)], 12), 'stone', body)
        for s in (-1, 1):
            kit.mesh(f'{name}-wing{s}', g.ellipsoid((s * 0.040, -0.022, 0.012), (0.020, 0.072, 0.036), 18, 12), 'stone', body)
        neck = kit.empty(name + '-neck', (0, 0.058, 0.030), body)
        kit.mesh(name + '-throat', g.tube([(0, -0.012, -0.020, 0.034), (0, 0.010, 0.028, 0.024)], 14), 'paper-shade', neck)
        kit.mesh(name + '-head', g.ellipsoid((0, 0.018, 0.050), (0.028, 0.032, 0.028), 18, 12), 'paper-shade', neck)
        kit.mesh(name + '-beak', g.tube([(0, 0.044, 0.048, 0.007), (0, 0.066, 0.042, 0.002)], 10), 'terracotta-deep', neck)
        for s in (-1, 1):
            kit.mesh(f'{name}-eye{s}', g.ellipsoid((s * 0.025, 0.028, 0.056), (0.004, 0.006, 0.006), 10, 8), 'ink', neck)
        return neck, side

    def reach(self, m):
        return (0.0,)

    def update(self, m):
        super().update(m)
        for neck, side in self.doves:
            glance = math.sin(m.time * 1.3 + 2 * side) + 0.6 * math.sin(m.time * 2.9 + side)
            neck.rotation_euler = (math.radians(4 * math.sin(m.time * 2.1 + side)), 0, math.radians(24 * glance))


class Carried(story.Newborn):
    """Jesus at forty days, still in swaddling cloths, in somebody's arms."""

    SIZE = 0.92  # the newborn of the manger was drawn large, to be seen from afar

    def __init__(self, kit, member, stage):
        super().__init__(kit, member, 0.0)
        self.hold, self.ground = Meeting(stage.figures(), AHEAD_M, UP_M), kit.ground
        self.root.scale = (self.SIZE,) * 3
        self.lie.location = (-0.05, 0, 0)

    def update(self, m):
        super().update(m)
        child = self.hold.child(m)
        self.root.location = (child.x, child.y, self.ground(child.x, child.y) + child.up)
        self.root.rotation_euler = (0, 0, lying(child.crown_deg))
        self.lie.rotation_euler = (math.radians(lerp(-14, 14, child.over)), math.radians(14), 0)


POSES = {'carrying-child': Giver, 'taking-child': Taker, 'giving-thanks': Thankful, 'carrying-birds': WithBirds, 'in-arms': Carried}
