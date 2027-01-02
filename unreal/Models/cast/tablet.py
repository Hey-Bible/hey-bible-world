"""The tablet on which Zechariah writes "His name is John" (Luke 1:63): its way from one person to the other, and its words. No bpy.

Both casts read this, so that hands, board, stick and letters stay together. A place of the board is five numbers: right, ahead and up
on the stage in metres, how far its top is lifted in degrees (0 lies flat, 90 stands upright before the reader), and the direction in which
its reader looks.

The words are Hebrew, from right to left: yohanan shemo, "John is his name". The letters are plain square ones of our own.
"""
import math

import numpy as np

from .timeline import Walk, lerp, part, smoothstep, turn

# The strokes of each letter, across and up, where 1 is the height of a letter. Written one after the other.
YOD = 0.30, [[(0.03, 1.0), (0.26, 1.0), (0.22, 0.62)]]
VAV = 0.30, [[(0.03, 1.0), (0.26, 1.0), (0.25, 0.0)]]
HET = 0.72, [[(0.0, 1.0), (0.66, 1.0), (0.66, 0.0)], [(0.07, 1.0), (0.07, 0.0)]]
NUN = 0.46, [[(0.14, 1.0), (0.42, 1.0), (0.42, 0.0), (0.0, 0.0)]]
LAST_NUN = 0.30, [[(0.03, 1.0), (0.26, 1.0), (0.22, -0.42)]]
SHIN = 0.86, [[(0.82, 1.0), (0.72, 0.04), (0.10, 0.04), (0.02, 1.0)], [(0.44, 1.0), (0.36, 0.06)]]
MEM = 0.74, [[(0.08, 1.0), (0.24, 0.84), (0.0, 0.0)], [(0.24, 0.84), (0.44, 1.0), (0.68, 0.84), (0.68, 0.0), (0.36, 0.0)]]
WORDS = (YOD, VAV, HET, NUN, LAST_NUN), (SHIN, MEM, VAV)
GAP = 0.17  # between two letters
PICKS_UP, LAYS_DOWN = 0.07, 0.95  # he takes the stick at the start, and lays it back at the end
ASIDE = -0.5  # how far he turns to her who brings the tablet
LIFTED_M = 0.018  # how high its point is between two strokes


def letters(wide, high):
    """Every stroke as points on the board, right and up from its middle, in the order in which they are written."""
    size = 0.25 * high
    out = []
    for word, base in zip(WORDS, (0.08 * high, -0.33 * high)):
        long = sum(w for w, _ in word) + GAP * (len(word) - 1)
        at = long / 2
        for w, strokes in word:
            at -= w
            out += [np.array([((at + x) * size, base + y * size) for x, y in stroke]) for stroke in strokes]
            at -= GAP
    return out


class Writing:
    """When each bit of a stroke is written, and where the point of the stick is."""

    def __init__(self, wide, high, bit=0.011):
        self.home = np.array((0.0, high * 0.43))  # the stick lies in the frame, along its upper edge
        self.bits, legs, here, clock = [], [], self.home, 0.0
        for stroke in letters(wide, high):
            hop = float(np.linalg.norm(stroke[0] - here)) * 0.55 + 0.012
            legs.append((clock, clock + hop, here, stroke[0], LIFTED_M))
            clock += hop
            for a, b in zip(stroke, stroke[1:]):
                count = max(1, round(float(np.linalg.norm(b - a)) / bit))
                for k in range(count):
                    p, q = a + (b - a) * k / count, a + (b - a) * (k + 1) / count
                    long = float(np.linalg.norm(q - p))
                    self.bits.append((p, q, clock, clock + long))
                    legs.append((clock, clock + long, p, q, 0.0))
                    clock += long
            here = stroke[-1]
        legs.append((clock, clock + 0.02, here, here, 0.0))
        whole = clock + 0.02
        self.bits = [(p, q, a / whole, b / whole) for p, q, a, b in self.bits]
        self.legs = [(a / whole, b / whole, p, q, up) for a, b, p, q, up in legs]

    @staticmethod
    def course(m):
        """How much of the strokes is done, from 0 to 1."""
        return part(m.writing, PICKS_UP, LAYS_DOWN)

    @staticmethod
    def in_hand(m):
        """How far the stick is in his hand."""
        return smoothstep(m.writing / PICKS_UP) * (1 - smoothstep((m.writing - LAYS_DOWN) / (1 - LAYS_DOWN)))

    def ribbon(self, k, half, up):
        """Bit `k` as a flat strip on the wax, `up` above it. The strips lie at one height and go a little into each other, so no joint shows."""
        p, q, *_ = self.bits[k]
        way = (q - p) / np.linalg.norm(q - p)
        side, p, q = np.array((-way[1], way[0])) * half, p - way * half, q + way * half
        ring = [p - side, q - side, q + side, p + side]
        points = [(float(x), float(y), z) for z in (up - 0.003, up) for x, y in ring]
        return points, [(3, 2, 1, 0), (4, 5, 6, 7), *((a, (a + 1) % 4, 4 + (a + 1) % 4, 4 + a) for a in range(4))]

    def written(self, m):
        """For each bit whether it is there."""
        t = self.course(m)
        return [t > 0 and t >= end - 1e-9 for *_, end in self.bits]

    def point(self, m):
        """Where the point of the stick is: right, up and above the board."""
        t = self.course(m)
        a, b, p, q, up = next((leg for leg in self.legs if t <= leg[1]), self.legs[-1])
        share = (t - a) / (b - a)
        x, y = p + (q - p) * (smoothstep(share) if up else share)
        return float(x), float(y), up * math.sin(math.pi * min(1.0, share))


def frame_of(place):
    """The board's own directions on the stage: right, up and out of the wax. One column each."""
    *_, pitch, looks = place
    p, a = math.radians(pitch), math.radians(looks)
    ahead, right = np.array((math.sin(a), math.cos(a), 0.0)), np.array((math.cos(a), -math.sin(a), 0.0))
    up = np.array((0.0, 0.0, 1.0))
    return np.stack([right, math.cos(p) * ahead + math.sin(p) * up, math.cos(p) * up - math.sin(p) * ahead], 1)


def between(a, b, t):
    return (*lerp(a[:4], b[:4], t), turn(a[4], b[4], t))


def behind(at, board):
    """Points in the board's own directions. What comes through it from behind, away from its edges, stays at its back."""
    wide, high, thick = board
    through = (np.abs(at[:, 0]) < wide / 2 - 0.004) & (np.abs(at[:, 1]) < high / 2 - 0.004) & (at[:, 2] > -thick - 0.002) & (at[:, 2] < 0.03)
    out = at.copy()
    out[through, 2] = -thick - 0.002
    return out


def attention(m):
    """How far Zechariah has turned to the child, from -1 to 1: to it and the kinsman beside it, to the woman who brings the tablet on
    his other side, down to his knees, and at the end to the child again."""
    way = lerp(0.50, ASIDE, smoothstep((m.joining - 0.1) / 0.6))
    way = lerp(way, 0.0, smoothstep(part(m.giving, 0.6, 1.0)))
    return lerp(lerp(lerp(way, 0.20, m.answer), 0.0, m.praise), 0.55, m.turning)


def shakes(m):
    """How far Elizabeth turns her head to the left as she says no, in degrees."""
    return 12 * m.telling * math.sin(4.6 * m.time)


class Tablet:
    """`carried`, `lap` and `shown` say where the board is before somebody: to the right, ahead, up and the lift of its top."""

    WIDE_M, HIGH_M, THICK_M = 0.26, 0.19, 0.014

    def __init__(self, figures, carried, lap, shown, met_up, size=1.0):
        by_pose = {m['pose']: m for m in figures}
        self.brings, self.writes = Walk(by_pose['bringing-tablet']), Walk(by_pose['writing'])
        self.carried, self.lap, self.shown = carried, lap, shown
        self.wide, self.high, self.thick = (size * v for v in (self.WIDE_M, self.HIGH_M, self.THICK_M))
        (ax, ay), (bx, by) = by_pose['bringing-tablet']['at'], by_pose['writing']['at']
        self.met = lerp(ax, bx, 0.5), lerp(ay, by, 0.5), met_up, 14.0, by_pose['bringing-tablet']['facing_deg'] + 180  # half way between the two
        self.words = Writing(self.wide, self.high)

    @staticmethod
    def before(spot, x, y, facing, reader):
        right, ahead, up, pitch = spot
        a = math.radians(facing)
        return x + right * math.cos(a) + ahead * math.sin(a), y - right * math.sin(a) + ahead * math.cos(a), up, pitch, facing + reader

    def hers(self, m):
        """Before her, with its top to herself, so that he can read it at once."""
        return self.before(self.carried, *self.brings.at(m), self.brings.turned(m), 180)

    def his(self, m):
        return self.before(self.lap, *self.writes.end, self.writes.facing, 0)

    def held_up(self, m):
        return self.before(self.shown, *self.writes.end, self.writes.facing, 180)

    @staticmethod
    def turned(m):
        """How far he has turned it to the others."""
        return m.answer

    @staticmethod
    def comes(m):
        """How far she holds it out to him."""
        return smoothstep(part(m.giving, 0.06, 0.42))

    @staticmethod
    def goes(m):
        """How far he has laid it on his knees."""
        return smoothstep(part(m.giving, 0.56, 0.94))

    @staticmethod
    def takes(m):
        """How far his hands are with it."""
        return smoothstep(part(m.giving, 0.10, 0.44))

    @staticmethod
    def leaves(m):
        """How far her hands have left it."""
        return smoothstep(part(m.giving, 0.54, 0.78))

    @staticmethod
    def lies(m):
        """How far it lies on his knees without his hands, while they are lifted to praise God."""
        return smoothstep((m.praise - 0.30) / 0.70)

    def at(self, m, hers=None):
        """Where the board is, as five numbers. `hers` is its place before her, if her body moves it more than her walk does."""
        if m.giving <= 0.5:
            return between(hers or self.hers(m), self.met, self.comes(m))
        lap, s = between(self.met, self.his(m), self.goes(m)), self.turned(m)
        if s == 0:
            return lap
        out = between(lap, self.held_up(m), s)
        reader = lap[4] + s * 180  # always round by the same side
        return (*out[:2], out[2] + 0.05 * math.sin(math.pi * s), out[3] + 30 * math.sin(math.pi * s), reader)

    def edge(self, m, own_right):
        """Where a hand of the one who reads it holds the board, right and up from its middle. While he turns it round, his hands pass each
        other at its lower edge, so each of them is always on its own side."""
        a = math.pi * self.turned(m)
        return own_right * (self.wide / 2) * math.cos(a), -0.10 * self.high - 0.42 * self.high * math.sin(a)

    def stick(self, m):
        """The point of the stick and its other end, right, up and out from the middle of the board."""
        long, x, y = 0.56 * self.wide, *self.words.home
        rest = np.array((long / 2, y, 0.008)), np.array((-long / 2, y, 0.008))
        x, y, up = self.words.point(m)
        tip = np.array((x, y, up + 0.001))
        write = tip, tip + long * np.array((0.42, -0.42, 0.80))
        t = self.words.in_hand(m)
        return tuple(a + (b - a) * t + np.array((0, 0, 0.03 * math.sin(math.pi * t))) for a, b in zip(rest, write))

    def grip(self, m):
        """Where his fingers hold the stick, as right, up and out."""
        tip, end = self.stick(m)
        return tip + (end - tip) * 0.34
