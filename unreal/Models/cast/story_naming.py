"""The storybook people at the naming of John: his parents, the child, a kinsman who makes signs, and the woman with the tablet."""
import math

from mathutils import Euler, Matrix, Vector

from . import geometry as g
from . import story
from .story_teachers import ON_KNEES, SEAT_M, InTheRing
from .story_temple import FOLDED, HANGING, SWINGING, Carried, Handing, Person, Thankful, both, shapes
from .tablet import Tablet, between, frame_of
from .timeline import Moment, lerp, part, smoothstep

story.LOOKS.update({
    'zechariah': {
        'robe': 'cream-deep', 'fold': 'wheat-deep', 'under': 'white', 'sash': 'sage', 'cloth': 'white', 'band': 'sage-deep',
        'hair': 'grey-hair', 'beard': 1.9, 'height': 1.0, 'nod': 8,
    },
    'kinsman': {
        'robe': 'blue-deep', 'fold': 'ink', 'under': 'cream', 'sash': 'wheat', 'cloth': 'wheat', 'band': 'brown',
        'hair': 'hair', 'beard': 1.25, 'height': 1.04, 'nod': 8,
    },
    'kinswoman': {
        'robe': 'wheat', 'fold': 'wheat-deep', 'under': 'cream', 'sash': 'terracotta', 'cloth': 'cream', 'band': None,
        'hair': 'hair', 'beard': None, 'height': 0.95, 'nod': 10, 'brow': 0.0055,
    },
    'neighbor': {
        'robe': 'sage-deep', 'fold': 'ink', 'under': 'cream', 'sash': 'cream-deep', 'cloth': 'terracotta', 'band': None,
        'hair': 'hair', 'beard': None, 'height': 0.94, 'nod': 10, 'brow': 0.006,
    },
})
WONDER = both((0.33, 0.12, 0.95), (0.25, 0.34, 1.12), 22, 10)  # open hands lifted in front of the chest
JOY = both((0.31, 0.14, 0.98), (0.060, 0.30, 1.14), 12, -14)  # both hands laid together under her chin
ASKS = {**HANGING, 'east': ((0.33, 0.16, 0.95), (0.25, 0.46, 1.02), 52, 12)}
POINTS = {'east': ((0.34, 0.20, 1.00), (0.36, 0.52, 1.10), 84), 'west': ((-0.31, 0.12, 0.92), (-0.22, 0.38, 0.92), 74, -178)}
OFFERS = both((0.35, 0.14, 0.94), (0.33, 0.42, 1.00), 66, 168)  # both palms up: what do you want?
TO_MOUTH = {'east': ((0.31, 0.20, 1.02), (0.085, 0.235, 1.265), 8, -26), 'west': FOLDED['west']}
PALM = ((-0.30, 0.17, 0.44), (-0.055, 0.37, 0.50), 80, -178)  # his left hand lies open like a tablet, and his right one writes on it
SIGNS = [{'east': ((0.31, 0.19, 0.50), (x, 0.40, 0.575), 128, 20), 'west': PALM} for x in (0.06, -0.06)]
PRAISE = both((0.35, 0.12, 0.60), (0.33, 0.28, 0.92), 12, 14)
story.POSES.update({
    'signing': shapes(HANGING, ASKS, POINTS, OFFERS, WONDER, *SWINGING),
    'rejoicing': shapes(FOLDED, JOY, TO_MOUTH),
})
CARRIED = (0.0, 0.345, 0.93, 16.0)
LAP = (0.0, 0.415, SEAT_M + 0.325, 27.0)
SHOWN = (0.0, 0.43, SEAT_M + 0.56, 74.0)
ASIDE = -0.5  # how far he turns to her who brings the tablet, against the way to the child
TURNS = 5  # shapes between the board on his knees and the board held up
SIZE = 1.22  # the board is drawn larger than life, as the hands are


def matrix(height, x, y, up, facing, seat=0.0, body=(0.0, 0.0), breath=0.0):
    """Where the points of a figure's body are on the stage."""
    root = Matrix.LocRotScale(Vector((x, y, up)), Euler((0, 0, -math.radians(facing))), Vector((height,) * 3))
    return root @ Matrix.LocRotScale(Vector((0, 0, seat)), Euler((*body, 0)), Vector((1, 1, 1 + breath)))


def on_board(place, *at):
    """A point of the board, right, up and out from its middle, on the stage."""
    return Vector(place[:3]) + Matrix(frame_of(place).tolist()) @ Vector(at)


class WithTablet:
    """What the two have in common who hold the board: their hands have a shape for each step of its way."""

    def learn(self, kit, stage):
        self.board = Tablet(stage.figures(), CARRIED, LAP, SHOWN, 0.86, SIZE)
        self.level = kit.ground

    def holding(self, inside, place, u, v, side, palm_up=1.0):
        """The shape of one arm whose hand is under the edge of the board."""
        hand = inside.inverted() @ on_board(place, u, v, -0.030)
        seat = -0.49 if self.sits else 0.0
        shoulder = Vector((side * 0.135, 0.0, 1.135 + seat))
        elbow = shoulder.lerp(hand, 0.5) + Vector((side * 0.13, -0.03, -0.09))
        return tuple(elbow), tuple(hand), 82, side * 180 * palm_up, side * 16


class Bringing(WithTablet, Person):
    """She waits near the door, brings the tablet, and holds it out to him with both hands."""

    sits = False

    def __init__(self, kit, member, stage):
        self.learn(kit, stage)
        super().__init__(kit, member, stage)

    def arms(self, member):
        x, y = member['at']
        inside = matrix(story.LOOKS[member['look']]['height'], x, y, self.level(x, y) - 0.015, member['facing_deg'], body=(math.radians(-7), 0))
        ground, out = self.level(x, y), {'east': [], 'west': []}
        mine = self.board.before(CARRIED, 0, 0, 0, 180)
        at_rest = Matrix.Identity(4)
        met = (*self.board.met[:2], self.board.met[2] + ground, *self.board.met[3:])
        for name, side in (('east', 1), ('west', -1)):  # his right is her left
            edge = -side * (self.board.wide / 2 + 0.01), 0.01
            out[name] = [self.holding(at_rest, mine, *edge, side), self.holding(inside, met, *edge, side), FOLDED[name], WONDER[name]]
        return out

    def reach(self, m):
        out, free = self.board.comes(m), self.board.leaves(m)
        return out * (1 - free), free * (1 - m.amazed), free * m.amazed

    def look_up(self, m):
        return -5 * self.board.comes(m) * (1 - self.board.leaves(m)) + 4 * m.amazed


class Written(WithTablet, InTheRing):
    """Zechariah. He asks for a tablet with his hands, writes, shows what he has written, and then his mouth is opened."""

    sits, BODY = True, 0.25

    def __init__(self, kit, member, stage):
        self.learn(kit, stage)
        self.child = self.towards(stage)
        super().__init__(kit, member, stage)

    def turned(self, m):
        """To the child and the kinsman beside it, to the woman who brings the tablet, down to his knees, and at the end to the child."""
        way = lerp(0.72, ASIDE, smoothstep((m.joining - 0.1) / 0.6))
        way = lerp(way, 0.0, smoothstep(part(m.giving, 0.6, 1.0)))
        return lerp(lerp(lerp(way, 0.20, m.answer), 0.0, m.praise), 0.80, m.turning)

    def inside(self, turned):
        """His body on the stage while he has turned so far."""
        x, y = self.at
        return matrix(self.tall, x, y, self.level(x, y) - 0.015, self.faces + self.way * self.BODY * turned, SEAT_M)

    def arms(self, member):
        self.at, self.faces, self.tall = member['at'], member['facing_deg'], story.LOOKS[member['look']]['height']
        self.way = ((math.degrees(math.atan2(self.child[0] - self.at[0], self.child[1] - self.at[1])) - self.faces + 180) % 360) - 180
        ground, board = self.level(*self.at), self.board
        out = {'east': [ON_KNEES['east']], 'west': [ON_KNEES['west']]}
        w, h = board.wide, board.high
        met = (*board.met[:2], board.met[2] + ground, *board.met[3:])
        lap = (*(v := board.before(LAP, *self.at, self.faces, 0))[:2], v[2] + ground, *v[3:])
        for name, side in (('east', 1), ('west', -1)):
            out[name] += [sign[name] for sign in SIGNS]
            out[name].append(self.holding(self.inside(ASIDE), met, side * (w / 2 + 0.005), -0.3 * h, side))
            out[name].append(self.holding(self.inside(0), lap, side * (w / 2 + 0.005), -0.1 * h, side))
        for u, v in ((-1, -1), (1, -1), (-1, 1), (1, 1)):  # the corners between which his right hand writes
            hand = self.inside(0).inverted() @ on_board(lap, u * w / 2, v * h / 2, 0.0)
            hand += Vector((0.055, -0.045, 0.075))
            out['east'].append(((0.33, 0.13, 0.46), tuple(hand), 118, 24, 14))
            out['west'].append(out['west'][4])
        for k in range(1, TURNS + 1):
            s = k / TURNS
            m = self.moment(s)
            place = board.at(m)
            place = (*place[:2], place[2] + ground, *place[3:])
            for name, side in (('east', 1), ('west', -1)):
                out[name].append(self.holding(self.inside(0.20 * s), place, *board.edge(m, side), side, 1 - s * 0.5))
        for name in out:
            out[name].append(PRAISE[name])
        return {**out, 'seated': True}

    @staticmethod
    def moment(answer):
        return Moment('', 0.0, 0.0, 0.0, 0.0, giving=1.0, writing=1.0, answer=answer)

    def towards(self, stage):
        return stage.focus()

    def reach(self, m):
        board = self.board
        takes, goes, pen = board.takes(m), board.goes(m), board.words.in_hand(m)
        signs = m.pleading * (1 - takes)
        beat = 0.5 + 0.5 * math.sin(7.5 * m.time)
        praises = board.lies(m)
        held = takes * goes * (1 - praises)
        x, y, _ = board.words.point(m)
        u, v = x / board.wide + 0.5, y / board.high + 0.5
        corners = [pen * held * a * b for b in (1 - v, v) for a in (1 - u, u)]
        at = m.answer * TURNS
        turning = [max(0.0, 1 - abs(at - k)) for k in range(TURNS + 1)]
        rest = held * (1 - pen)
        return (signs * beat, signs * (1 - beat), takes * (1 - goes), rest * turning[0], *corners, *(rest * t for t in turning[1:]), praises)

    def look_up(self, m):
        down = self.board.goes(m) * (1 - m.answer)
        return -15 * down * (1 - m.praise) + 34 * m.praise * (1 - m.turning) - 4 * m.turning


class Cradling(Thankful, Handing):
    """Elizabeth with her son in her arms. She shakes her head: no, he shall be called John."""

    STEPS, FREE = 1, FOLDED

    def free(self, m):
        return 0.0

    def reach(self, m):
        return (0.0,)

    def look_up(self, m):
        return 13 * max(m.telling, 0.8 * m.amazed, 0.7 * m.praise) * (1 - m.turning)

    def update(self, m):
        super().update(m)
        self.neck.rotation_euler[2] += math.radians(shakes(m))


def shakes(m):
    """How far she turns her head to the left as she says no."""
    return 12 * m.telling * math.sin(4.6 * m.time)


class Cradled(Carried):
    """John, eight days old, asleep in his swaddling cloths. He lies turned to the others, so that they can see his face."""

    def update(self, m):
        super().update(m)
        self.lie.rotation_euler = (math.radians(-66), math.radians(20), 0)


class Signing(Person):
    """A kinsman. He comes in at the gate, asks, and then makes signs: this child, what shall he be called?"""

    def reach(self, m):
        points = m.signing * (0.5 - 0.5 * math.cos(2.0 * m.time))
        return m.asking, points, m.signing - points, m.amazed * (1 - m.asking), *self.swing(m)

    def look_up(self, m):
        return 3 * m.amazed

    def update(self, m):
        super().update(m)
        self.neck.rotation_euler[2] -= math.radians(lerp(18, 0, max(m.signing, m.answer)))  # from the child to his father


class Rejoicing(Person):
    """A neighbor, who is glad with Elizabeth."""

    def reach(self, m):
        glad = smoothstep(m.arrival / 0.25) * (1 - smoothstep((m.arrival - 0.85) / 0.15))
        return glad, m.amazed * (1 - glad)

    def look_up(self, m):
        return 3 * m.amazed

    def update(self, m):
        super().update(m)
        self.neck.rotation_euler[2] += math.radians(-12 * m.answer)


class Board:
    """The tablet itself: a frame of light wood, dark wax, the letters in it, and the stick. It follows the hands."""

    def __init__(self, kit, brings, writes):
        self.brings, self.writes, self.kit = brings, writes, kit
        self.board = board = writes.board
        w, h, t = board.wide, board.high, board.thick
        self.root = kit.empty('tablet')
        self.root.rotation_mode = 'XYZ'
        rim = 0.018
        bars = [g.box((w, rim, t), (0, s * (h - rim) / 2, -t)) for s in (-1, 1)] + [g.box((rim, h - 2 * rim, t), (s * (w - rim) / 2, 0, -t)) for s in (-1, 1)]
        kit.mesh('tablet-frame', g.merge(*bars), 'wheat-deep', self.root, smooth=False)
        kit.mesh('tablet-wax', g.box((w - 2 * rim + 0.002, h - 2 * rim + 0.002, 0.6 * t), (0, 0, -t + 0.001)), 'ink', self.root, smooth=False)
        self.bits = []
        for k, (p, q, *_) in enumerate(board.words.bits):
            line = g.tube([(*p, -0.4 * t + 0.002, 0.0042), (*(p + (q - p) * 1.15), -0.4 * t + 0.002, 0.0042)], 6, 1)
            self.bits.append(kit.mesh(f'tablet-bit{k}', line, 'white', self.root))
        self.stick = kit.empty('stick')
        long = 0.56 * w
        kit.mesh('stick-wood', g.tube([(0, 0, 0, 0.0015), (0, 0, 0.018, 0.006), (0, 0, long, 0.0065)], 10, 1), 'brown', self.stick)

    def update(self, m):
        place = self._place(m)
        frame = Matrix(frame_of(place).tolist())
        self.root.location, self.root.rotation_euler = place[:3], frame.to_euler()
        for bit, there in zip(self.bits, self.board.words.written(m)):
            bit.scale = (1.0 if there else story.HIDDEN,) * 3
        tip, end = (on_board(place, *at) for at in self.board.stick(m))
        self.stick.location = tip
        self.stick.rotation_euler = (end - tip).to_track_quat('Z', 'Y').to_euler()

    def _place(self, m):
        """With her it goes along with every step she makes, and from then on it is where tablet.py says."""
        ground = self.kit.ground(*self.writes.at)
        x, y, up, pitch, looks = self.board.at(m)
        there = (x, y, up + ground, pitch, looks)
        if m.giving > 0.5:
            return there
        root, body = self.brings.root, self.brings.body
        whole = Matrix.LocRotScale(root.location, root.rotation_euler, root.scale) @ Matrix.LocRotScale(body.location, body.rotation_euler, body.scale)
        at = whole @ Vector(CARRIED[:3])
        bow, turned = math.degrees(body.rotation_euler[0]), -math.degrees(root.rotation_euler[2])
        t = self.board.comes(m)
        mine = (*at, CARRIED[3] - bow, turned + 180)
        return tuple(between(mine, there, t))


def holders(people):
    """Who brings the tablet, and who writes on it."""
    return tuple(next(who for who in people if isinstance(who, kind)) for kind in (Bringing, Written))


POSES = {'writing': Written, 'bringing-tablet': Bringing, 'cradling': Cradling, 'cradled': Cradled, 'signing': Signing, 'rejoicing': Rejoicing}
