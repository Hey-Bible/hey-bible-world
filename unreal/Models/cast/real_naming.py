"""The realistic people at the naming of John: his parents, the child, a kinsman who makes signs, and the woman with the tablet."""
import math

import numpy as np
from mathutils import Euler, Vector

from . import geometry as g
from . import real_cloth as cloth
from . import real_teachers
from . import real_textures as paint
from .handover import lying
from .real_bake import Take
from .real_people import LOOKS as FAMILY
from .real_temple import Carried, Holder, Person, between
from .real_visitation import LOOKS as VISIT
from .tablet import Tablet, attention, behind, frame_of, shakes
from .timeline import lerp, smoothstep

GROWN_UP_WOMAN = 'middleage_caucasian_female/middleage_lightskinned_female_diffuse.png'
LOOKS = {
    'zechariah': {
        **real_teachers.LOOKS['teacher-old'], 'macro': {'age': 0.86, 'muscle': 0.44, 'weight': 0.48, 'height': 0.52},
        'skin': (real_teachers.OLD, (0.76, 0.67, 0.58)),  # paler than the old teacher, like the face of his own
        'tunic': (0.66, 0.60, 0.49), 'veil': (0.78, 0.75, 0.68), 'veil_stripe': None, 'cord': (0.27, 0.30, 0.22), 'long': 0.56, 'stoop': 8, 'nod': 5, 'throat': 0.022,
    },
    'elizabeth': {key: value for key, value in VISIT['elizabeth'].items() if key not in ('shape', 'belt_up', 'light_hands')},
    'kinsman': {
        **real_teachers.LOOKS['teacher-young'], 'macro': {'age': 0.56, 'muscle': 0.58, 'weight': 0.50, 'height': 0.58},
        'tunic': (0.21, 0.27, 0.35), 'veil': (0.66, 0.58, 0.44), 'veil_stripe': ((0.36, 0.24, 0.16), [(0.16, 0.19), (0.80, 0.83)]), 'cord': (0.16, 0.10, 0.07), 'long': 0.50,
    },
    'kinswoman': {
        **FAMILY['mary'], 'macro': {'gender': 0.0, 'age': 0.44, 'muscle': 0.44, 'weight': 0.50, 'height': 0.48, 'cupsize': 0.45}, 'hem': 0.08, 'flare': 0.36,
        'skin': (GROWN_UP_WOMAN, (0.70, 0.55, 0.44)), 'tunic': (0.56, 0.45, 0.28), 'veil': (0.70, 0.65, 0.55), 'nod': 8, 'stoop': 5,
    },
    'neighbor': {
        **FAMILY['mary'], 'macro': {'gender': 0.0, 'age': 0.58, 'muscle': 0.42, 'weight': 0.58, 'height': 0.45, 'cupsize': 0.52}, 'hem': 0.07, 'flare': 0.36,
        'skin': (GROWN_UP_WOMAN, (0.68, 0.53, 0.42)), 'tunic': (0.29, 0.33, 0.25), 'veil': (0.50, 0.29, 0.20), 'nod': 8, 'stoop': 5,
    },
}
CARRIED = (0.0, 0.37, 0.98, 16.0)
LAP = (0.0, 0.37, 0.655, 24.0)
SHOWN = (0.0, 0.42, 0.86, 76.0)
MET_UP_M = 0.90
AHEAD = Vector((0, -1, 0))


def own_side(side):
    """+1 for somebody's right hand: figures face -y here, so their left is +x."""
    return -side


class WithTablet(Person):
    """One of the two who hold the board."""

    LOOKS = LOOKS
    ASIDE_M = 0.13

    def __init__(self, member, stage, floor, folder):
        self.board = Tablet(stage.figures(), CARRIED, LAP, SHOWN, MET_UP_M)
        super().__init__(member, stage, floor, folder)

    def near(self, m):
        """Finds points of the board, and its directions, as this person has them before the body."""
        place = self.board.at(m)
        at, spun = place[:3], frame_of(place)
        spin, shift = self.mark(m)
        x, y = self.walk.at(m)
        home = np.array((*at[:2], at[2] + self.floor(x, y)))
        return lambda right, up, out=0.0: Vector(spin.T @ (home + spun @ np.array((right, up, out)) - shift)), [Vector(spin.T @ spun[:, k]) for k in range(3)]

    def holding(self, m, side, edge, lies=0.0, upright=0.0):
        """A hand under the edge of the board. When the board lies on his knees, the hand lies on its frame, and when it stands upright, at its side."""
        on, (_, _, out) = self.near(m)
        at, middle = on(*edge), on(0, edge[1])
        inward = (middle - at).normalized() if (middle - at).length > 0.03 else Vector((-side, 0, 0))
        under = at + inward * 0.010 - AHEAD * 0.100 - out * 0.066, Vector((side * 0.8, 0.4, -0.5)), inward * 0.35 + AHEAD - out * 0.17, out + AHEAD * 0.17, 4
        rests = at - inward * 0.030 - AHEAD * 0.085 + out * 0.044, Vector((side * 0.85, 0.4, -0.3)), inward * 0.30 + AHEAD - out * 0.22, inward * 0.25 - out, 12
        wrist, *others = between(under, rests, lies)
        flat = wrist - inward * 0.070 * math.sin(math.pi * lies), *others  # round the edge, not through the board
        stands = at + Vector((side * 0.034, 0.058, -0.085)), Vector((side * 0.9, 0.3, -0.5)), Vector((-side * 0.10, -0.55, 0.85)), Vector((-side, -0.25, 0.1)), 30
        wrist, *others = between(flat, stands, upright)
        return wrist - inward * 0.075 * math.sin(math.pi * upright), *others


class Bringing(WithTablet):
    """She waits near the door, brings the tablet, and holds it out to him with both hands."""

    BOW, NOD = 6, 16

    def tilts(self, m):
        out = self.board.comes(m) * (1 - self.board.leaves(m))
        return {'spine_01': 5 * out, 'spine_02': 5 * out, 'neck_01': -5 * m.amazed, 'head': -6 * m.amazed}

    def grip(self, m, s, side, chest, breath, swing):
        free = self.board.leaves(m)
        edge = own_side(side) * -(self.board.wide / 2), 0.28 * self.board.high  # his right is her left
        held = self.holding(m, side, edge) if free < 1 else None
        loose = between(self.folded(side, chest, breath), wondering(side, chest, breath), m.amazed * (1 if s == 'r' else 0.5))
        return loose if held is None else between(held, loose, free)


def hard(mesh):
    """The same faces, each with points of its own: Unreal rounds the light over every edge whose points are shared."""
    points, faces = [], []
    for face in mesh[1]:
        faces.append(tuple(range(len(points), len(points) + len(face))))
        points += [mesh[0][k] for k in face]
    return points, faces


def wondering(side, chest, breath):
    """An open hand lifted before the chest."""
    return chest + Vector((side * 0.17, -0.30, -0.06 + 0.005 * breath)), Vector((side * 0.8, 0.2, -0.8)), Vector((side * 0.10, -0.35, 1)), Vector((-side * 0.45, -0.9, 0.2)), 12


class Writing(WithTablet, real_teachers.InTheRing):
    """Zechariah. He asks for a tablet with his hands, writes, shows what he has written, and then his mouth is opened."""

    LOOKS = LOOKS

    def turned(self, m):
        return attention(m)

    def tilts(self, m):
        down = self.board.goes(m) * (1 - m.answer) * (1 - m.praise)
        up = m.praise * (1 - 0.85 * m.turning)
        takes = self.board.takes(m) * (1 - self.board.goes(m))
        return {'spine_01': 6 * takes, 'spine_02': 1.5 * down + 4 * takes, 'spine_03': 1.5 * down - 4 * up, 'neck_01': 6 * down - 11 * up, 'head': 9 * down - 15 * up}

    def signing(self, m, s, side, chest, breath):
        """His left hand is the tablet, and his right one writes on it."""
        if s == 'l':
            return chest + Vector((0.115, -0.26, -0.255)), Vector((0.8, 0.4, -0.6)), Vector((-0.75, -0.75, 0.16)), Vector((-0.1, 0.12, 1)), 8
        beat = math.sin(7.5 * m.time)
        return chest + Vector((-0.115 + 0.028 * beat, -0.235, -0.125 + 0.010 * abs(beat))), Vector((-0.8, 0.4, -0.5)), Vector((0.62, -0.60, -0.52)), Vector((0.45, 0.25, -0.85)), 34

    def writing(self, m):
        """His right hand holds the stick as one holds a pen."""
        on, _ = self.near(m)
        at = on(*self.board.grip(m))
        fingers, palm = Vector((0.62, -0.62, -0.42)).normalized(), Vector((0.62, 0.30, -0.72)).normalized()
        return at - fingers * 0.112 - palm * 0.034 + Vector((0, 0.004, 0.012)), Vector((-0.85, 0.45, -0.35)), fingers, palm, 42

    def grip(self, m, s, side, chest, breath, swing):
        board, right = self.board, own_side(side)
        takes, praises = board.takes(m), board.lies(m)
        free = between(self.on_knee(s, side, breath), self.signing(m, s, side, chest, breath), m.pleading * (1 - takes))
        if takes == 0:
            return free
        across, up = board.edge(m, right)
        held = self.holding(m, side, (across, up - 0.20 * board.high * (1 - board.goes(m))), smoothstep((board.goes(m) - 0.55) / 0.45), m.answer)
        if s == 'r':
            held = between(held, self.writing(m), board.words.in_hand(m))
        wrist, *others = between(free, held, takes)
        if praises == 0:
            return wrist, *others
        lifted = (chest + Vector((side * 0.30, -0.25, 0.10 + 0.006 * breath)), Vector((side * 0.8, 0.2, -0.8)), Vector((side * 0.20, -0.25, 1)), Vector((-side * 0.25, -0.8, 0.35)), 12)
        wrist, *others = between((wrist, *others), lifted, praises)
        return wrist + Vector((side * 0.03, -0.06, 0)) * math.sin(math.pi * praises), *others

    # -- the board goes with him into one file ------------------------------------------------

    def _note(self, m):
        self.when = [*getattr(self, 'when', []), m]

    def _clear(self, takes):
        """While he turns the board, his thumbs are behind it. Without this their tips come out of the wax."""
        limbs = next(obj for obj in self.worn if obj.data.materials[0] == self.skin.data.materials[0])
        groups, board = {g.index for g in limbs.vertex_groups if g.name.startswith('thumb_')}, (self.board.wide, self.board.high, self.board.thick)
        thumbs = np.array([v.index for v in limbs.data.vertices if sum(e.weight for e in v.groups if e.group in groups) > 0.5])
        frames = takes[limbs.name].frames
        for k, m in enumerate(self.when):
            share = smoothstep((m.answer - 0.25) / 0.35)
            if share == 0:
                continue
            on, ways = self.near(m)
            origin, turned, now = np.array(on(0, 0)), np.array(ways), frames[k][thumbs]
            kept = behind((now - origin) @ turned.T, board) @ turned + origin
            frames[k][thumbs] = now + share * (kept - now)

    def _carried(self):
        b = self.board
        w, h, t, rim = b.wide, b.high, b.thick, 0.013
        bars = [g.box((w, rim, t), (0, s * (h - rim) / 2, -t)) for s in (-1, 1)] + [g.box((rim, h - 2 * rim, t), (s * (w - rim) / 2, 0, -t)) for s in (-1, 1)]
        wood = paint.grain(self.folder, 'tablet_wood', (0.44, 0.31, 0.19), 91, 0.7, 'wood', 30, 3, 2.0)
        wax = paint.grain(self.folder, 'tablet_wax', (0.085, 0.065, 0.05), 92, 0.42, 'cloth', 9, 9, 0.5)
        cut = {'colour': [0.80, 0.72, 0.56], 'rough': 0.7, 'kind': 'cloth'}  # where the wax is gone, the pale wood shows
        up = -0.4 * t + 0.0008
        strips = [b.words.ribbon(k, 0.0021, up) for k in range(len(b.words.bits))]
        long = 0.56 * w
        rod = g.tube([(0, 0, 0, 0.0006), (0, 0, 0.012, 0.0026), (0, 0, 0.55 * long, 0.0036), (0, 0, long - 0.006, 0.0040), (0, 0, long, 0.0030)], 12, 2)
        parts = {
            'wood': ('tablet_wood', wood, g.merge(*bars, g.box((w - 0.002, h - 0.002, 0.3 * t), (0, 0, -t - 0.0005)))),
            'wax': ('tablet_wax', wax, g.box((w - 2 * rim + 0.001, h - 2 * rim + 0.001, 0.4 * t), (0, 0, -0.8 * t))),
            'words': ('tablet_words', cut, g.merge(*strips)),
            'stick': ('tablet_wood', wood, rod),
        }
        takes = []
        for name, (kind, spec, mesh) in parts.items():
            obj = cloth.mesh_object(f'tablet-{name}', mesh if name == 'stick' else hard(mesh), self.material(kind, spec))
            obj.data.polygons.foreach_set('use_smooth', [name == 'stick'] * len(obj.data.polygons))
            cloth.flat_uv(obj, 0.25)
            take, at = Take(obj), cloth.points(obj)
            take.shape = take._shape(obj.data)
            for m in self.when:
                on, _ = self.near(m)
                origin = np.array(on(0, 0))
                frame = np.stack([np.array(on(*axis)) - origin for axis in ((1, 0, 0), (0, 1, 0), (0, 0, 1))], 1)
                take.frames.append((self._now(name, at, m) @ frame.T + origin).astype(np.float32))
            takes.append(take)
        return takes

    def _now(self, name, at, m):
        """The points of a part in the board's own directions. What is not yet written lies inside the wood."""
        if name == 'words':
            there = np.repeat(self.board.words.written(m), 24)
            return np.where(there[:, None], at, (0, 0, -0.9 * self.board.thick))
        if name != 'stick':
            return at
        tip, end = self.board.stick(m)
        way = (end - tip) / np.linalg.norm(end - tip)
        aside = np.cross(way, (0.3, 0.9, 0.1))
        aside /= np.linalg.norm(aside)
        return tip + at @ np.stack([aside, np.cross(way, aside), way])


class Cradling(Holder):
    """Elizabeth with her son in her arms. She shakes her head: no, he shall be called John."""

    LOOKS = LOOKS

    def tilts(self, m):
        up = max(m.telling, 0.8 * m.amazed, 0.7 * m.praise) * (1 - m.turning)
        return {'neck_01': 7 - 7 * up, 'head': 11 - 12 * up}

    def twists(self, m):
        return {'neck_01': 0.4 * shakes(m), 'head': 0.6 * shakes(m)}

    def grip(self, m, s, side, chest, breath, swing):
        return self.around_child(m, side)


class Cradled(Carried):
    """John, eight days old, asleep in his swaddling cloths. He lies turned to the others, so that they can see his face."""

    SIZE = 1.0

    def place(self, m):
        child = self.hold.child(m)
        spin = np.array(Euler((0, 0, lying(child.crown_deg))).to_matrix())
        lie = np.array(Euler((math.radians(-44), math.radians(18), 0)).to_matrix())
        middle = np.array((child.x, child.y, self.floor(child.x, child.y) + child.up))
        return spin @ lie * self.SIZE, middle - spin @ lie @ np.array((0.05, 0, 0)) * self.SIZE


class Signing(Person):
    """A kinsman. He comes in at the gate, asks, and then makes signs: this child, what shall he be called?"""

    LOOKS = LOOKS
    BOW, NOD, ASIDE_M = 4, 6, 0.14

    def twists(self, m):
        aside = lerp(18, 0, max(m.signing, m.answer, m.joining)) * m.arrival  # from the child to his father
        return {'spine_03': -0.25 * aside, 'neck_01': -0.35 * aside, 'head': -0.4 * aside}

    def grip(self, m, s, side, chest, breath, swing):
        loose = self.hanging(s, side, breath, swing)
        open_hand = (chest + Vector((side * 0.21, -0.35, -0.20 + 0.006 * breath)), Vector((side * 0.8, 0.35, -0.6)), Vector((side * 0.10, -1, 0.20)), Vector((-side * 0.25, 0.15, 1)), 13)
        points = m.signing * (0.5 - 0.5 * math.cos(2.0 * m.time))
        t = m.signing if s == 'l' else max(m.asking, m.signing)
        hand = open_hand
        if s == 'r':
            to_child = (chest + Vector((-0.30, -0.37, -0.10)), Vector((-0.8, 0.3, -0.6)), Vector((-0.35, -1, 0.02)), Vector((0.35, 0.0, -1)), 16)
            hand = between(open_hand, to_child, points)
        wrist, *others = between(loose, hand, t)
        hand = wrist + Vector((side * 0.03, -0.10, 0)) * math.sin(math.pi * t), *others  # round in front, not along his side
        a = m.amazed * (1 - t)
        wrist, *others = between(hand, wondering(side, chest, breath), a)
        return wrist + Vector((side * 0.03, -0.12, 0)) * math.sin(math.pi * a), *others


class Rejoicing(Person):
    """A neighbor, who is glad with Elizabeth."""

    LOOKS = LOOKS

    def tilts(self, m):
        return {'neck_01': -3 * m.amazed, 'head': -4 * m.amazed}

    def grip(self, m, s, side, chest, breath, swing):
        glad = smoothstep(m.arrival / 0.25) * (1 - smoothstep((m.arrival - 0.85) / 0.15))
        rest = self.folded(side, chest, breath)
        joy = (chest + Vector((side * 0.050, -0.235 - 0.010 * side, -0.115 + 0.005 * breath)), Vector((side * 0.75, 0.3, -0.7)), Vector((-side * 0.35, -0.30, 1)), Vector((-side, 0.1, 0.1)), 12)
        hand = between(rest, joy, glad)
        if s == 'l':
            return hand
        heart = (chest + Vector((-0.135, -0.205, -0.085 + 0.005 * breath)), Vector((-0.8, 0.3, -0.7)), Vector((0.85, -0.20, 0.42)), Vector((0.1, 1, 0.1)), 12)
        return between(hand, heart, m.amazed * (1 - glad))


POSES = {'writing': Writing, 'bringing-tablet': Bringing, 'cradling': Cradling, 'cradled': Cradled, 'signing': Signing, 'rejoicing': Rejoicing}
