"""The storybook people of the visit of the wise men: the three with their gifts, and the child on Mary's lap."""
import math
import random

from . import geometry as g
from .story import HIDDEN, Figure
from .timeline import Walk, kneeling, lerp

LOOKS = {
    'magus-old': {
        'robe': 'blue-deep', 'fold': 'ink', 'trousers': 'terracotta', 'trim': 'light-edge', 'cape': 'terracotta-deep', 'cap': 'terracotta-deep',
        'cloth': None, 'hair': 'grey-hair', 'beard': 1.6, 'height': 1.0, 'late': 0.0,
    },
    'magus-middle': {
        'robe': 'sage', 'fold': 'sage-deep', 'trousers': 'brown', 'trim': 'light-edge', 'cape': 'blue', 'cap': 'blue',
        'cloth': None, 'hair': 'hair', 'beard': 1.25, 'height': 1.05, 'late': 0.18,
    },
    'magus-young': {
        'robe': 'wheat', 'fold': 'wheat-deep', 'trousers': 'blue-deep', 'trim': 'terracotta', 'cape': 'meadow-deep', 'cap': 'meadow-deep',
        'cloth': None, 'hair': 'hair', 'beard': 1.0, 'height': 1.02, 'late': 0.30,
    },
}
KNEEL_M = 0.41  # how far they go down. Their legs sink into the floor, and a shape for the lower legs comes up behind
CALM = ((0.29, 0.08, 0.95), (0.115, 0.33, 1.02))  # elbow and hand of the right side, standing and holding out the gift
OFFER = ((0.27, 0.20, 0.98), (0.115, 0.46, 1.06))


def gifts(kit, kind, parent):
    """What a wise man brings, standing on z = 0."""
    if kind == 'gold':
        kit.mesh('gold-chest', g.box((0.20, 0.14, 0.10)), 'brown', parent)
        kit.mesh('gold-band', g.box((0.208, 0.03, 0.104), (0, 0, 0.001)), 'light-edge', parent)
        rng = random.Random(3)
        coins = [g.moved(g.lathe([(0.021, 0), (0.021, 0.007)], 14), (rng.uniform(-0.07, 0.07), rng.uniform(-0.045, 0.045), 0.097 + 0.006 * (k % 4))) for k in range(26)]
        kit.mesh('gold-coins', g.merge(*coins), 'light-edge', parent, smooth=False)
        return
    if kind == 'frankincense':
        kit.mesh('incense-bowl', g.lathe([(0.045, 0.0), (0.03, 0.02), (0.085, 0.07), (0.092, 0.095), (0.082, 0.092)], 30), 'wheat-deep', parent)
        kit.mesh('incense', g.puff((0, 0, 0.088), (0.078, 0.078, 0.04), 16, 0.3, 4, 40, 24), 'cream', parent)
        return
    kit.mesh('myrrh-jar', g.lathe([(0.04, 0.0), (0.072, 0.035), (0.078, 0.08), (0.05, 0.13), (0.032, 0.15), (0.04, 0.165)], 30), 'paper-shade', parent)
    kit.mesh('myrrh-lid', g.ellipsoid((0, 0, 0.172), (0.036, 0.036, 0.02), 18, 10), 'terracotta', parent)


class Magus(Figure):
    """A wise man in a belted tunic, trousers and a soft cap. He walks in with his gift, and kneels down."""

    def __init__(self, kit, member):
        look, name = LOOKS[member['look']], member['id']
        x, y = member['at']
        self.look, self.walk, self.ground, self.height = look, Walk(member), kit.ground, look['height']
        self.phase, self.blends = random.Random(name).uniform(0, 6), []
        self.root = kit.empty(name, (x, y, kit.ground(x, y)))
        self.body = kit.empty(name + '-body', parent=self.root)
        self._legs(kit, name)
        self._tunic(kit, name)
        self._arms(kit, name)
        self.gift = kit.empty(name + '-gift', parent=self.body)
        gifts(kit, member['gift'], self.gift)
        self.neck = kit.empty(name + '-neck', (0, 0.015, 1.4), self.body)
        self._head(kit, name, look)
        for obj in self.awed:
            obj.scale = (HIDDEN,) * 3

    def _legs(self, kit, name):
        look, self.legs = self.look, []
        for side in (-1, 1):
            leg = kit.empty(f'{name}-leg{side}', (side * 0.095, 0.0, 0.62), self.body)
            kit.mesh(f'{name}-trouser{side}', g.tube([(0, 0, 0.02, 0.095), (0, 0.01, -0.25, 0.092), (0, 0.0, -0.44, 0.088), (0, 0, -0.52, 0.066)], 20), look['trousers'], leg)
            kit.mesh(f'{name}-boot{side}', g.merge(g.ellipsoid((0, 0.06, -0.575), (0.066, 0.135, 0.05), 18, 10), g.tube([(0, 0, -0.46, 0.058), (0, 0.0, -0.58, 0.06)], 16)), 'brown', leg)
            self.legs.append((side, leg))
        self.shins = kit.mesh(name + '-shins', g.merge(*(g.tube([(s * 0.10, 0.02, 0.07, 0.08), (s * 0.10, -0.24, 0.065, 0.074), (s * 0.10, -0.40, 0.055, 0.055)], 16) for s in (-1, 1))), look['trousers'], self.root)

    def _tunic(self, kit, name):
        look = self.look
        robe = [(0.292, 0.40), (0.297, 0.42), (0.255, 0.62), (0.205, 0.86), (0.215, 0.98), (0.21, 1.1), (0.17, 1.2), (0.075, 1.265)]
        kit.mesh(name + '-robe', g.lathe(robe, 72, 0.82, 9, 0.085), look['robe'], self.body)
        hem = [(*g.lathe_point(robe, math.tau * k / 72, 0.435, 0.82, 9, 0.085, 0.001), 0.017) for k in range(73)]
        kit.mesh(name + '-hem', g.tube(hem, 8, 1), look['trim'], self.body)
        for k, (deg, top, foot) in enumerate(((52, 0.74, 0.48), (72, 0.8, 0.56), (99, 0.72, 0.47), (124, 0.79, 0.53))):
            path = [(*g.lathe_point(robe, math.radians(deg + 0.6 * i), top + (foot - top) * i / 5, 0.82, 9, 0.085, 0.001), 0.0065 * math.sin(math.pi * (0.12 + 0.16 * i))) for i in range(6)]
            kit.mesh(f'{name}-fold{k}', g.tube(path, 6, 4), look['fold'], self.body)
        kit.mesh(name + '-sash', g.lathe([(0.214, 0.825), (0.226, 0.86), (0.214, 0.895)], 48, 0.85), look['trim'], self.body)
        collar = [(-0.062, 0.128, 1.23, 0.013), (-0.03, 0.158, 1.155, 0.013), (0.0, 0.17, 1.11, 0.012), (0.03, 0.158, 1.155, 0.013), (0.062, 0.128, 1.23, 0.013)]
        kit.mesh(name + '-collar', g.tube(collar, 8), look['trim'], self.body)
        rows = [(0.105, 0.095, 0.0, 1.268, 74), (0.215, 0.175, -0.005, 1.20, 64), (0.262, 0.215, -0.02, 1.02, 68), (0.29, 0.25, -0.03, 0.72, 72), (0.325, 0.29, -0.045, 0.30, 74)]
        cape = kit.mesh(name + '-cape', g.arc_sheet(rows, 40), look['cape'], self.body)
        thick = cape.modifiers.new('cloth', 'SOLIDIFY')
        thick.thickness, thick.offset = 0.014, 1

    def _arms(self, kit, name):
        self.hands = []
        for side in (1, -1):
            flip = lambda p: (p[0] * side, p[1], p[2])  # noqa: E731
            shoulder, sleeves, arms = (side * 0.135, 0.0, 1.135), [], []
            for elbow, hand in (CALM, OFFER):
                elbow, hand = flip(elbow), flip(hand)
                sleeves.append(g.tube([(*shoulder, 0.090), (*lerp(shoulder, elbow, 0.55), 0.080), (*elbow, 0.068), (*lerp(elbow, hand, 0.72), 0.062)], 20))
                arms.append(g.tube([(*lerp(elbow, hand, 0.4), 0.038), (*lerp(elbow, hand, 0.7), 0.035), (*lerp(elbow, hand, 0.98), 0.031)], 14))
            for part, shapes, role in (('sleeve', sleeves, self.look['robe']), ('arm', arms, 'skin')):
                obj = kit.mesh(f'{name}-{part}{side}', shapes[0], role, self.body)
                self.blends.append(kit.blend(obj, shapes[1]))
            hand = kit.mesh(f'{name}-hand{side}', g.fist(), 'skin', self.body)
            self.hands.append((hand, flip(CALM[1]), flip(OFFER[1])))

    def update(self, m):
        x, y = self.walk.at(m)
        stride, pace = self.walk.step(m)
        beat, down = math.tau * stride + self.phase, kneeling(m, self.look['late'])
        breath = math.sin(m.time * 1.7 + self.phase)
        self.root.location = (x, y, self.ground(x, y) + 0.02 * pace * abs(math.sin(beat)))
        self.root.scale = (self.height if self.walk.seen(m) else HIDDEN,) * 3
        self.root.rotation_euler = (0, 0, -math.radians(self.walk.turned(m) + 3 * pace * math.sin(beat)))
        self.body.location = (0, 0, -KNEEL_M * down)
        bow = 9 * down + 4 * m.arrival * (1 - pace)
        self.body.rotation_euler = (-math.radians(bow), math.radians(2.5 * pace * math.sin(beat)), 0)
        self.body.scale = (1, 1, 1 + 0.004 * breath)
        for side, leg in self.legs:
            leg.rotation_euler = (math.radians(20 * pace * side * math.sin(beat)), 0, 0)
        self.shins.scale = (1, 1, 1) if down > 0.3 else (HIDDEN,) * 3
        self.shins.location = (0, 0, -0.16 * (1 - down))
        self.neck.rotation_euler = (math.radians(-5 - 4 * down + 1.2 * breath), 0, math.radians(3 * math.sin(m.time * 0.6 + self.phase)))
        for blend in self.blends:
            blend(down)
        for hand, calm, offer in self.hands:
            hand.location = lerp(calm, offer, down)
        self.gift.location = lerp((0, CALM[1][1], CALM[1][2] - 0.045), (0, OFFER[1][1], OFFER[1][2] - 0.045), down)


class SmallChild(Figure):
    """Jesus at about a year old, sitting on his mother's lap in a small tunic."""

    LAP_M = 0.315

    def __init__(self, kit, member):
        name, (x, y) = member['id'], member['at']
        self.facing = member['facing_deg']
        self.root = kit.empty(name, (x, y, kit.ground(x, y) + self.LAP_M))
        self.root.rotation_euler = (0, 0, -math.radians(self.facing))
        self.body = kit.empty(name + '-body', parent=self.root)
        kit.mesh(name + '-robe', g.lathe([(0.115, 0.0), (0.122, 0.03), (0.108, 0.10), (0.086, 0.18), (0.070, 0.225), (0.035, 0.25)], 40, 0.9, 7, 0.04), 'cream', self.body)
        kit.mesh(name + '-sash', g.lathe([(0.100, 0.098), (0.108, 0.112), (0.099, 0.126)], 36, 0.9), 'blue-pale', self.body)
        self.arms = []
        for side in (-1, 1):
            leg = [(side * 0.045, 0.05, 0.040, 0.050), (side * 0.060, 0.14, 0.046, 0.046), (side * 0.062, 0.19, 0.040, 0.040)]
            kit.mesh(f'{name}-knee{side}', g.tube(leg, 16), 'cream', self.body)
            kit.mesh(f'{name}-foot{side}', g.ellipsoid((side * 0.063, 0.225, 0.045), (0.024, 0.032, 0.036), 14, 10), 'skin', self.body)
            arm = kit.empty(f'{name}-arm{side}', (side * 0.070, 0.01, 0.195), self.body)
            kit.mesh(f'{name}-sleeve{side}', g.tube([(0, 0, 0, 0.036), (side * 0.02, 0.05, -0.03, 0.034), (side * 0.012, 0.09, -0.035, 0.036)], 14), 'cream', arm)
            kit.mesh(f'{name}-hand{side}', g.ellipsoid((side * 0.008, 0.125, -0.034), (0.020, 0.026, 0.018), 14, 10), 'skin', arm)
            self.arms.append((side, arm))
        self.neck = kit.empty(name + '-neck', (0, 0.012, 0.335), self.body)
        self.neck.scale = (0.72,) * 3
        self._head(kit, name, {'hair': 'hair', 'beard': None, 'cloth': None, 'brow': 0.005})
        gasp = self.awed.pop()
        for obj in (gasp, *self.calm[:-1]):  # his eyes are open, and he smiles
            obj.scale = (HIDDEN,) * 3

    def update(self, m):
        breath = math.sin(m.time * 2.3)
        self.body.rotation_euler = (math.radians(-3 - 4 * m.worship), 0, math.radians(2 * math.sin(m.time * 0.9)))
        self.body.scale = (1, 1, 1 + 0.008 * breath)
        self.neck.rotation_euler = (math.radians(-4 - 8 * m.worship + 2 * math.sin(m.time * 1.1)), 0, math.radians(9 * math.sin(m.time * 0.7)))
        for side, arm in self.arms:
            arm.rotation_euler = (math.radians((22 if side > 0 else 6) * m.worship + 5 * math.sin(m.time * 1.6 + side)), 0, 0)


POSES = {'bringing-gift': Magus, 'on-lap': SmallChild}
