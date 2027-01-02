"""The realistic Zechariah as a priest who burns incense in the temple, and cannot speak when Gabriel has left him no doubt."""
import math

import bpy
import numpy as np
from mathutils import Vector

from . import geometry as g
from . import real_cloth as cloth
from . import real_textures as paint
from .real_bake import Take
from .real_naming import LOOKS as NAMING
from .real_temple import Person, between
from .real_temple import LOOKS as TEMPLE
from .story_incense import Turning, angel, lifted
from .timeline import span, strewing

SOLE_M = 0.014  # bare feet stand so much lower than feet in sandals
PRIEST = {key: value for key, value in NAMING['zechariah'].items() if not key.startswith(('veil', 'mantle')) and key not in ('cord', 'long')}
LOOKS = {**TEMPLE, 'priest': {**PRIEST, 'tunic': (0.90, 0.88, 0.83), 'belt': (0.42, 0.15, 0.13), 'hem': 0.07, 'flare': 0.32, 'slender': True, 'weave': {'threads': 150, 'even': 0.8}, 'turban': (0.90, 0.88, 0.83)}}
BOWL_R = 0.072
NEARER_M = 0.16  # he stands so much closer to the altar than the storybook Zechariah, whose head and hands are larger


class Burning(Person):
    """Zechariah. He brings the incense, puts it on the coals, turns to the light and is afraid, asks, and then no word comes out."""

    LOOKS, BOW, NOD, ASIDE_M = LOOKS, 7, 13, 0.13

    def __init__(self, member, stage, floor, folder):
        self.where = []
        member = {**member, 'at': [member['at'][0], member['at'][1] + NEARER_M]}
        super().__init__(member, stage, floor, folder)
        self.walk = Turning(member, angel(stage))
        self.walk.stride = self.STRIDE_M
        gold = self.material('bowl_gold', {'colour': [0.86, 0.62, 0.24], 'rough': 0.3, 'kind': 'metal'})
        grains = self.material('incense', paint.grain(self.folder, 'incense', (0.72, 0.60, 0.40), 77, 0.85, 'cloth', 40, 40, 3.0))
        r = BOWL_R
        shell = g.lathe([(0.026, -0.030), (0.030, -0.026), (0.018, -0.019), (0.5 * r, -0.008), (0.86 * r, 0.012), (r, 0.036), (r + 0.003, 0.038), (r - 0.003, 0.038), (0.80 * r, 0.014), (0.45 * r, -0.004), (0.002, -0.006)], 56)
        rng = np.random.default_rng(5)
        heap = []
        for _ in range(240):
            q, a, size = math.sqrt(rng.random()), rng.uniform(0, math.tau), rng.uniform(0.0035, 0.0075)
            heap.append(g.ellipsoid((0.74 * r * q * math.cos(a), 0.74 * r * q * math.sin(a), 0.018 + 0.012 * (1 - q * q) + rng.uniform(0, 0.003)), (size, size * rng.uniform(0.6, 1), size * rng.uniform(0.6, 1)), 6, 4))
        self.things = [cloth.mesh_object(f'{self.name}-bowl', shell, gold), cloth.mesh_object(f'{self.name}-incense', g.merge(g.ellipsoid((0, 0, 0.014), (0.72 * r, 0.72 * r, 0.010), 24, 8), *heap), grains)]
        for thing in self.things:
            cloth.flat_uv(thing, 0.1)

    # -- what he wears -----------------------------------------------------------------------

    def _sandals(self, leather):
        """Priests served barefoot."""

    def _clothes(self):
        super()._clothes()
        self._turban()

    def _turban(self):
        """A cap of wound linen (Exodus 39:28): bands that cross over each other around his head, over a soft crown."""
        name = self.name
        linen = self.material(f'turban_{name}', paint.weave(self.folder, f'turban_{name}', self.look['turban'], threads=150, seed=41, even=0.8))
        *_, (a, mid, deep, brow) = cloth.head_cloth(f'{name}-measure', self, linen, long=0.1)
        for left in [o for o in bpy.data.objects if o.name.startswith(f'{name}-measure')]:
            bpy.data.objects.remove(left)
        columns, rows = 96, ((-0.014, 1.02), (0.010, 1.10), (0.040, 1.12), (0.068, 1.02), (0.090, 0.80), (0.104, 0.48), (0.110, 0.10))
        fine = [tuple(np.interp(t, range(len(rows)), [r[k] for r in rows]) for k in range(2)) for t in np.linspace(0, len(rows) - 1, 40)]
        verts = [(a * wide * math.cos(t), mid + deep * wide * math.sin(t) + 0.10 * up, brow + up) for up, wide in fine for t in (math.tau * i / columns for i in range(columns))]
        faces = [(j * columns + i, j * columns + (i + 1) % columns, (j + 1) * columns + (i + 1) % columns, (j + 1) * columns + i) for j in range(len(fine) - 1) for i in range(columns)]
        faces.append(tuple(range((len(fine) - 1) * columns, len(fine) * columns)))
        parts = [(verts, faces)]
        rng = np.random.default_rng(6)
        for k in range(9):  # flat bands, each a little aslant, higher and narrower than the one before
            t = k / 8
            up, wide = -0.006 + 0.088 * t, 1.11 + 0.085 * math.sin(math.pi * min(1, 1.25 * t)) - 0.42 * max(0.0, t - 0.45) ** 1.4
            lean, turned, half, thick = rng.uniform(6, 13) * (1 if k % 2 else -1), rng.uniform(-0.5, 0.5), 0.018, 0.0085
            ring, around = [], 12
            for i in range(columns):
                u = math.tau * i / columns
                x, y = a * wide * math.cos(u), deep * wide * math.sin(u)
                z = up + math.radians(lean) * (x * math.cos(turned) + y * math.sin(turned)) * 0.9
                wave = 1 + 0.10 * math.sin(5 * u + 2.1 * k)
                lie = math.atan2(0.5 * max(0.0, t - 0.2), 1)  # it follows the crown inwards
                for s in (math.tau * n / around for n in range(around)):
                    out, high = thick * wave * math.cos(s), half * wave * math.sin(s)
                    flat = out * math.cos(lie) - high * math.sin(lie)
                    ring.append((x + flat * math.cos(u), mid + y + flat * math.sin(u) + 0.10 * up, brow + z + high * math.cos(lie) + out * math.sin(lie)))
            parts.append((ring, [(i * around + n, ((i + 1) % columns) * around + n, ((i + 1) % columns) * around + (n + 1) % around, i * around + (n + 1) % around) for i in range(columns) for n in range(around)]))
        parts.append(self._under_cap(mid, brow))
        turban = cloth.mesh_object(f'{name}-turban', g.merge(*parts), linen)
        cloth.flat_uv(turban, 0.2)
        self._on_head(turban)
        self.worn.append(turban)

    def _under_cap(self, mid, brow):
        """A close cap under the turban, down to his nape: the head itself has short brown hair there, and he is gray."""
        columns, rows, lies = 96, 14, 0.016  # the head that he wears in Unreal is a little wider than this one
        skull = self.points - (0, mid, brow)  # with his neck
        skull = skull[(np.hypot(skull[:, 0], skull[:, 1]) < 0.15) & (np.abs(skull[:, 2] + 0.05) < 0.14)]
        around, far = np.arctan2(skull[:, 1], skull[:, 0]), np.hypot(skull[:, 0], skull[:, 1])
        out = np.zeros((rows, columns))
        u = math.tau * np.arange(columns) / columns
        temples, behind = (np.clip((np.sin(u) - low) / 0.24, 0, 1) for low in (-0.72, 0.20))
        down = 0.004 + 0.036 * temples ** 2 * (3 - 2 * temples) + 0.070 * behind ** 2 * (3 - 2 * behind)  # to above his ears, and low behind them
        up = np.array([0.03 - (0.03 + down) * j / (rows - 1) for j in range(rows)])
        for j in range(rows):
            for i in range(columns):
                aside = np.abs((around - u[i] + math.pi) % math.tau - math.pi)
                near = np.exp(-(aside / 0.13) ** 2 - ((skull[:, 2] - up[j, i]) / 0.012) ** 2 + far / 0.008)  # the outermost count, and not his ears from inside
                out[j, i] = (near * far).sum() / near.sum()
        for _ in range(3):
            out = (np.roll(out, 1, 1) + 2 * out + np.roll(out, -1, 1)) / 4
            out[1:-1] = (out[:-2] + 2 * out[1:-1] + out[2:]) / 4
        out += lies
        verts = [(out[j, i] * math.cos(u[i]), mid + out[j, i] * math.sin(u[i]), brow + up[j, i]) for j in range(rows) for i in range(columns)]
        return verts, [(j * columns + i, (j + 1) * columns + i, (j + 1) * columns + (i + 1) % columns, j * columns + (i + 1) % columns) for j in range(rows - 1) for i in range(columns)]

    # -- what he does ------------------------------------------------------------------------

    def tilts(self, m):
        takes, strews, *_ = strewing(m)
        afraid, asks, silent = lifted(m)
        prays = span(m.giving, 0.8, 1.0) * (1 - m.turning)
        return {'spine_01': 10 * strews - 4 * afraid, 'spine_02': 10 * strews - 4 * afraid, 'neck_01': 4 * prays - 2 * strews - 7 * m.turning + 2 * silent, 'head': 5 * prays + 4 * (takes + strews) - 9 * m.turning - 2 * asks}

    def twists(self, m):
        return {'neck_01': -4 * m.turning, 'head': -5 * m.turning}  # the last of the way to the angel

    def bowl(self, chest, breath):
        return Vector((0.055, chest.y - 0.315, chest.z - 0.245 + 0.004 * breath))

    def grip(self, m, s, side, chest, breath, swing):
        at = self.bowl(chest, breath)
        if s == 'l':  # the bowl stands on his open hand
            return at + Vector((0.055, 0.082, -0.056)), Vector((0.8, 0.4, -0.5)), Vector((-0.55, -0.82, 0.03)), Vector((0.02, 0.06, 1)), 12
        takes, strews, back, done = strewing(m)
        carries = at + Vector((-0.118, 0.070, -0.022)), Vector((-0.8, 0.4, -0.5)), Vector((0.42, -0.85, 0.10)), Vector((0.75, 0.25, 0.62)), 22
        into = at + Vector((-0.030, 0.072, 0.135)), Vector((-0.85, 0.3, -0.3)), Vector((0.20, -0.62, -0.78)), Vector((0.25, 0.62, -0.72)), 38
        over = chest + Vector((-0.045, -0.540, -0.110)), Vector((-0.8, 0.2, -0.5)), Vector((0.10, -0.80, -0.58)), Vector((0.10, 0.50, -0.85)), 30
        loose = self.hanging(s, side, breath, swing)
        before = chest + Vector((-0.045, -0.175, -0.110 + 0.004 * breath)), Vector((-0.8, 0.1, -0.75)), Vector((0.90, -0.10, 0.46)), Vector((0.15, 1, 0.0)), 12
        hand = between(between(between(carries, into, takes), over, strews), before, back / (1 - done) if done < 1 else 1)
        hand = between(hand, loose, done)
        wrist, *others = hand
        hand = wrist + Vector((-0.07, -0.05, 0.02)) * math.sin(math.pi * done) * (done < 1), *others  # round the bowl and not through it
        ends = (
            (chest + Vector((-0.225, -0.315, 0.045 + 0.005 * breath)), Vector((-0.8, 0.2, -0.75)), Vector((-0.10, -0.25, 1)), Vector((0.20, -0.95, -0.10)), 10),
            before,
            (self.mouth() + Vector((-0.075, -0.055, -0.105)), Vector((-0.75, 0.0, -0.9)), Vector((0.50, 0.10, 0.86)), Vector((0.45, 0.85, 0.05)), 14),
        )
        for share, end in zip(lifted(m), ends, strict=True):
            wrist, *others = between(hand, end, share)
            hand = wrist + Vector((-0.02, -0.12, 0)) * math.sin(math.pi * share), *others
        return hand

    def mouth(self):
        """A point just before his lips, which goes with his head."""
        moved = self.bones.solve('head') @ self.bones.rest['head'].inverted()
        front = float(self.points[self.skull][:, 1].min())
        return moved @ Vector((0, front - 0.005, self.eyes - 0.070))

    # -- the bowl goes with him into one file ------------------------------------------------

    def _note(self, m):
        chest = (self.bones.head('upperarm_l') + self.bones.head('upperarm_r')) / 2
        self.where.append(np.array(self.bowl(chest, math.sin(1.7 * m.time + self.phase))))

    def _carried(self):
        takes = []
        for thing in self.things:
            take, at = Take(thing), cloth.points(thing)
            take.shape = take._shape(thing.data)
            take.frames = [(at + spot).astype(np.float32) for spot in self.where]
            takes.append(take)
        return takes

    def mark(self, m):
        spin, shift = super().mark(m)
        return spin, shift - np.array((0, 0, SOLE_M), np.float32)


POSES = {'burning-incense': Burning}
