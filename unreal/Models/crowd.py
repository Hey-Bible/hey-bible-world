"""Says who is in the courts of the temple, where they stand, and which way they walk.

    <Blender's own python3> unreal/Models/crowd.py

Needs numpy only. Run temple.py and `bun run unreal:scene` for nativity/presentation and childhood/teachers first: this reads temple.json and
temple.floor from unreal/Content/Explore, and from the scenes who speaks when. It writes crowd_temple.json next to them, which
HbwCrowd.cpp reads, crowd_presentation.json for the scene with Simeon and Anna, and crowd_teachers.json for Jesus at twelve: the
same people, but others where the scene plays. villagers.py does the same for Bethlehem. Where everybody is, is ours. What is known: people went round on the right
(Mishnah, Middot 2.2) and without shoes, staff or purse (Berakhot 9.5), and only Israel passed the stone barrier.

Metres from the middle of the platform, x east and y north, as in temple.py.
"""
import json
import math
import os
import struct
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import moments  # noqa: E402
import temple  # noqa: E402
from cast.crowd import CLIPS, NOTICES, STRIDE_M, STRIKES, WALKS as WALKING, WIDE, recordings  # noqa: E402
from cast.stage import Stage  # noqa: E402
from cast.timeline import FPS, moment, starts  # noqa: E402

GAP_M = 1.0  # between two points of a path
BODY_M = 0.35  # half as wide as somebody in wide clothes
WOMEN = 'women'  # behind the barrier, where only Israel goes. Its paving lies SKIN higher than its floor

# Rounds that people walk, against the clock from above, so that they keep to the right: west, south, east, north, how
# round the corners are, and metres a second. Everybody on one round is as fast as the others, so nobody runs into anybody.
ROUNDS = {
    'inner': ((-112.5, -7.5, 66.0, 87.0), 9, 1.05),
    'outer': ((-121.0, -24.0, 80.0, 104.0), 14, 0.95),
    'south': ((-126.0, -180.5, 125.0, -36.0), 20, 1.10),
    'east': ((56.0, -150.0, 116.0, -58.0), 16, 0.90),
    'west': ((-104.0, -160.0, 6.0, -62.0), 18, 1.00),
    'royal': ((-128.0, -212.8, 128.0, -206.2), 3, 0.90),
    'aisle': ((-124.0, -199.2, 124.0, -195.6), 1.7, 1.00),
    WOMEN: ((13.0, 30.5, 43.0, 49.5), 5, 0.80),
}
# Who walks together: the round, how far along it they are (0 to 1), and each one with metres to the left and behind.
PAIR, ROW = ((-0.45, 0.0), (0.45, 0.15)), ((-0.9, 0.1), (0.0, 0.0), (0.9, 0.2))
WALKS = [
    ('inner', 0.03, PAIR, ('elder', 'youth')), ('inner', 0.21, PAIR, ('man', 'woman')), ('inner', 0.44, ((0, 0),), ('merchant',)), ('inner', 0.70, PAIR, ('woman', 'matron')),
    ('outer', 0.10, ROW, ('man', 'elder', 'merchant')), ('outer', 0.32, PAIR, ('woman', 'youth')), ('outer', 0.62, ((0, 0),), ('elder',)), ('outer', 0.86, PAIR, ('man', 'merchant')),
    ('south', 0.04, PAIR, ('man', 'youth')), ('south', 0.17, ROW, ('woman', 'matron', 'woman')), ('south', 0.29, ((0, 0),), ('man',)), ('south', 0.40, PAIR, ('elder', 'man')),
    ('south', 0.52, PAIR, ('merchant', 'matron')), ('south', 0.71, ((0, 0),), ('woman',)), ('south', 0.88, PAIR, ('man', 'man')),
    ('east', 0.06, PAIR, ('woman', 'man')), ('east', 0.36, ((0, 0),), ('youth',)), ('east', 0.55, PAIR, ('merchant', 'elder')), ('east', 0.80, ((0, 0),), ('matron',)),
    ('east', 0.18, ROW, ('man', 'youth', 'merchant')), ('east', 0.46, PAIR, ('elder', 'woman')), ('east', 0.68, PAIR, ('woman', 'matron')), ('east', 0.92, PAIR, ('man', 'elder')),
    ('east', 0.01, ((0, 0),), ('merchant',)), ('east', 0.12, PAIR, ('matron', 'youth')), ('east', 0.27, PAIR, ('man', 'man')), ('east', 0.41, ((0, 0),), ('woman',)), ('east', 0.61, ROW, ('elder', 'man', 'youth')), ('east', 0.74, ((0, 0),), ('man',)), ('east', 0.86, ((0, 0),), ('woman',)),
    ('south', 0.35, PAIR, ('woman', 'man')), ('south', 0.46, ((0, 0),), ('elder',)), ('south', 0.60, ROW, ('man', 'merchant', 'youth')), ('south', 0.80, PAIR, ('elder', 'youth')),
    ('west', 0.12, PAIR, ('elder', 'elder')), ('west', 0.40, ROW, ('youth', 'man', 'woman')), ('west', 0.73, PAIR, ('man', 'woman')),
    ('royal', 0.08, PAIR, ('merchant', 'man')), ('royal', 0.22, ((0, 0),), ('elder',)), ('royal', 0.41, PAIR, ('merchant', 'merchant')), ('royal', 0.66, PAIR, ('man', 'youth')), ('royal', 0.87, ((0, 0),), ('man',)),
    ('aisle', 0.15, ((0, 0),), ('elder',)), ('aisle', 0.55, ((0, 0),), ('woman',)), ('aisle', 0.83, ((0, 0),), ('merchant',)),
    (WOMEN, 0.05, PAIR, ('man', 'woman')), (WOMEN, 0.42, ((0, 0),), ('matron',)), (WOMEN, 0.72, PAIR, ('elder', 'youth')),
]
# People who stand and talk: where, how far each is from the middle, and who. The first one speaks, the others listen.
CIRCLES = [
    (70.0, -52.0, 0.80, ('man', 'merchant')), (100.0, -66.0, 0.80, ('woman', 'youth')), (76.0, -98.0, 0.95, ('elder', 'man', 'woman', 'merchant')), (92.0, -45.0, 0.85, ('matron', 'woman', 'man')),
    (62.0, -78.0, 0.80, ('man', 'elder')), (46.0, -76.0, 0.85, ('merchant', 'youth', 'man')), (106.0, -76.0, 0.80, ('elder', 'merchant')), (18.0, -52.0, 0.85, ('woman', 'man', 'matron')),
    (92.0, -78.0, 0.85, ('elder', 'man', 'merchant')), (84.0, -120.0, 0.80, ('woman', 'matron')), (101.0, -112.0, 0.95, ('man', 'elder', 'man', 'youth')),
    (36.0, -52.0, 0.80, ('merchant', 'man')), (28.0, -104.0, 0.95, ('elder', 'youth', 'man', 'merchant')), (-28.0, -90.0, 0.85, ('woman', 'woman', 'matron')),
    (-62.0, -128.0, 0.85, ('man', 'man', 'elder')), (-76.0, -84.0, 0.80, ('merchant', 'elder')), (-30.0, -48.0, 0.80, ('matron', 'man')), (120.0, -30.0, 0.85, ('man', 'woman', 'youth')),
    (104.0, 20.0, 0.85, ('elder', 'merchant', 'man')), (96.0, 62.0, 0.80, ('woman', 'man')), (-40.0, 140.0, 0.85, ('man', 'merchant', 'elder')), (60.0, 128.0, 0.80, ('matron', 'woman')),
    (-70.0, -209.5, 0.80, ('merchant', 'man')), (22.0, -209.5, 0.85, ('merchant', 'elder', 'man')), (92.0, -209.5, 0.80, ('elder', 'man')),
    (98.0, -88.0, 0.85, ('woman', 'matron', 'youth')), (80.0, -76.0, 0.80, ('merchant', 'man')), (72.0, -112.0, 0.85, ('man', 'elder', 'woman')), (70.0, -88.0, 0.80, ('man', 'youth')),
    (30.0, 40.0, 0.80, ('woman', 'matron')), (22.0, 57.0, 0.80, ('elder', 'man')),
]
# A teacher, and those who stand around him in half a ring: where he is, which way he looks, and who listens.
TEACHERS = [
    (62.0, -170.0, 60.0, ('man', 'youth', 'merchant', 'man', 'elder', 'youth')), (-46.0, -170.0, 60.0, ('youth', 'man', 'elder', 'man', 'merchant')),
    (87.0, -90.0, 100.0, ('woman', 'man', 'youth', 'man', 'matron', 'elder')),
]
# People at prayer, turned to the house of God: where, and who.
PRAYERS = [
    (52.0, -20.0, 'man'), (70.5, 39.0, 'woman'), (87.0, 45.0, 'elder'), (110.0, -48.0, 'man'), (20.0, 36.5, 'elder'), (6.5, 33.5, 'man'), (6.8, 46.0, 'woman'), (24.0, 44.5, 'woman'), (18.0, 27.0, 'man'),
]

# The court of the scene with Simeon and Anna. The five of the story stand around (14, 39.5) and come in along y = 38, and the visitor
# starts at (18.3, 41.8). Everybody else keeps back, so that the story stays easy to see.
STORY = (14.0, 39.5)
SCENE_ROUNDS = {
    'behind': ((2.4, 30.4, 7.4, 42.2), 2.3, 0.75),  # between them and the round steps
    'south': ((12.0, 30.4, 42.0, 33.6), 1.5, 0.85),
    'gate': ((28.0, 38.9, 52.0, 41.1), 1.0, 0.85),  # in and out through the east gate
}
SCENE_WALKS = [
    ('behind', 0.06, PAIR, ('man', 'woman')), ('behind', 0.40, ((0, 0),), ('elder',)), ('behind', 0.68, PAIR, ('matron', 'youth')),
    ('south', 0.10, PAIR, ('merchant', 'man')), ('south', 0.45, ((0, 0),), ('woman',)), ('south', 0.75, PAIR, ('elder', 'man')),
    ('gate', 0.12, ((0, 0),), ('man',)), ('gate', 0.38, ((0, 0),), ('matron',)), ('gate', 0.62, ((0, 0),), ('youth',)), ('gate', 0.86, ((0, 0),), ('merchant',)),
]
SCENE_CIRCLES = [
    (4.9, 34.6, 0.80, ('man', 'elder')), (18.0, 49.0, 0.85, ('woman', 'matron', 'youth')), (27.0, 46.5, 0.80, ('merchant', 'man')),
    (37.0, 47.5, 0.85, ('elder', 'man', 'youth')), (27.0, 36.0, 0.80, ('woman', 'man')), (38.0, 36.2, 0.80, ('matron', 'woman')),
]
SCENE_PRAYERS = [(5.0, 38.6, 'man'), (4.9, 45.6, 'woman'), (9.0, 34.2, 'elder'), (22.5, 45.6, 'woman'), (33.0, 43.6, 'man')]
# Anna spoke of the child to all who were waiting for the rescue of Jerusalem (Luke 2:38). A few of them stand here, turned to one
# another and only half to her, so that their heads turn when she speaks: where, who, and how many degrees each stands turned away from her.
WAITING = [(8.8, 44.1, 'elder', 42), (7.6, 43.8, 'woman', -40), (6.8, 44.8, 'man', -42), (8.0, 45.3, 'matron', 42)]  # in the sun: the shadow of the east gate ends just behind them

# Anna stands here as she speaks, and whoever is within so many metres turns to her as soon as her hands go up.
ANNA, CALL_M, SPEAKS_AT = (13.5, 41.1), 14.0, 0.02

# The scene with Jesus at twelve takes the place of the teacher here. Around the ring stand those who hear him (Luke 2:47): who, and where on
# the stage, metres right of and forward from its viewpoint, and the dyes of robe and wrap: nobody wears blue, or a visitor takes them for Mary. The way of his parents, from the right, stays free, and so does the visitor's.
RING = (87.0, -90.0)
HEARERS = [
    ('man', -3.3, 4.0, 'rust', 'cream'), ('youth', -3.6, 5.3, 'sand', 'cream'), ('matron', -2.9, 6.5, 'grey', 'cream'), ('elder', -2.1, 7.3, 'cream', 'olive'), ('merchant', 0.3, 8.4, 'wheat', 'sand'),
    ('youth', 3.3, 3.9, 'olive', 'cream'), ('man', 3.5, 5.0, 'brown', 'sand'), ('woman', 4.3, 4.2, 'rose', 'cream'), ('woman', 4.0, 2.8, 'olive', 'wheat'), ('elder', -3.9, 2.8, 'grey', 'brown'),
]
HEARS_M, HE_SPEAKS_AT, SHE_SPEAKS_AT = 6.0, 0.3, 0.4

# Wool as sheep give it, and what madder, weld, walnut and woad make of it. For each: the realistic look, and the storybook one.
DYES = {
    'cream': ('#D9CCB4', '#ECE3D3'), 'sand': ('#B79E7A', '#E0CBA6'), 'brown': ('#6E523B', '#8A5540'), 'dark': ('#463A33', '#574133'), 'grey': ('#8B857C', '#A79C8C'),
    'rust': ('#8C5F4C', '#AC6F52'), 'wheat': ('#AB9466', '#D1B161'), 'olive': ('#6E6A48', '#7A7B5D'), 'blue': ('#4A5C78', '#4E6F9C'), 'pale': ('#93A3AE', '#A3C4DC'), 'rose': ('#9C6A5C', '#C4795F'),
}
ROBES = {'elder': ('cream', 'grey', 'sand', 'pale'), 'man': ('sand', 'brown', 'rust', 'olive', 'grey'), 'merchant': ('rust', 'blue', 'wheat', 'brown'),
         'woman': ('rose', 'pale', 'olive', 'rust', 'blue'), 'matron': ('grey', 'brown', 'blue', 'dark'), 'youth': ('sand', 'cream', 'wheat', 'olive')}
WRAPS = {'elder': ('brown', 'cream', 'olive'), 'man': ('cream', 'sand', 'wheat', 'grey'), 'merchant': ('sand', 'olive', 'cream'), 'woman': ('cream', 'sand', 'pale', 'wheat'),
         'matron': ('cream', 'grey', 'sand'), 'youth': ('cream',)}


def linear(code):
    channels = [int(code[k:k + 2], 16) / 255 for k in (1, 3, 5)]
    return [round(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4, 4) for c in channels]


class Floor:
    """What people stand on, and how far it is to the next thing in the way: temple.floor, as HbwGround.cpp reads it."""

    def __init__(self, path):
        with open(path, 'rb') as f:
            raw = f.read()
        if raw[:8] != moments.MAGIC:
            raise SystemExit(f'{path} is not a floor. Run unreal/Models/temple.py again.')
        count, self.gap, rooms, self.cell = struct.unpack_from('<idid', raw, 8)
        first = 8 + struct.calcsize('<idid')
        self.h = np.frombuffer(raw, '<f4', count * count, first).reshape(count, count)
        self.room = np.frombuffer(raw, '<f4', rooms * rooms, first + 4 * count * count).reshape(rooms, rooms)

    def at(self, grid, gap, x, y):
        half = (len(grid) - 1) * gap / 2
        return grid[np.rint((np.asarray(y) + half) / gap).astype(int), np.rint((np.asarray(x) + half) / gap).astype(int)]

    def height(self, x, y):
        return self.at(self.h, self.gap, x, y)

    def free(self, x, y):
        return self.at(self.room, self.cell, x, y)


def round_path(area, corner):
    """A closed line against the clock around a rectangle with round corners, a point about every GAP_M."""
    x0, y0, x1, y1 = area
    line = []
    for cx, cy, start in ((x1 - corner, y0 + corner, -90), (x1 - corner, y1 - corner, 0), (x0 + corner, y1 - corner, 90), (x0 + corner, y0 + corner, 180)):
        for k in range(25):
            a = math.radians(start + 90 * k / 24)
            line.append((cx + corner * math.cos(a), cy + corner * math.sin(a)))
    p = np.array([*line, line[0]])
    gone = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
    want = np.linspace(0, gone[-1], round(gone[-1] / GAP_M), endpoint=False)
    return np.stack([np.interp(want, gone, p[:, k]) for k in (0, 1)], -1), gone[-1]


def beside(path, aside):
    """The same line, some metres to its left."""
    along = np.roll(path, -1, 0) - np.roll(path, 1, 0)
    along /= np.linalg.norm(along, axis=1, keepdims=True)
    return path + aside * np.stack([-along[:, 1], along[:, 0]], -1)


def bearing(x, y, to):
    return math.degrees(math.atan2(to[0] - x, to[1] - y)) % 360


def in_court(x, y):
    """Whether this is in the Court of the Women."""
    return temple.WOMEN < x < temple.EAST and abs(y - temple.AXIS) < temple.SIDE


def who_is_there(scene):
    """The rounds, walks, circles and prayers of the whole temple, or with the Court of the Women as it is in the scene with Simeon and Anna."""
    if scene != 'presentation':
        return ROUNDS, WALKS, CIRCLES, PRAYERS
    rounds = {name: way for name, way in ROUNDS.items() if name != WOMEN} | {f'{WOMEN}-{name}': way for name, way in SCENE_ROUNDS.items()}
    walks = [walk for walk in WALKS if walk[0] != WOMEN] + [(f'{WOMEN}-{name}', *rest) for name, *rest in SCENE_WALKS]
    return rounds, walks, [c for c in CIRCLES if not in_court(*c[:2])] + SCENE_CIRCLES, [p for p in PRAYERS if not in_court(*p[:2])] + SCENE_PRAYERS


def standing(chance, circles, prayers, teachers=TEACHERS):
    """Everybody who stays where they are: who does what, x, y and the compass direction they look in. `chance` is as in people()."""
    out = []
    for x, y, reach, people in circles:
        rng = chance[in_court(x, y)]
        start = rng.uniform(0, math.tau)
        for k, who in enumerate(people):
            a = start + math.tau * k / len(people) + rng.uniform(-0.12, 0.12)
            at = x + reach * math.cos(a), y + reach * math.sin(a)
            out.append((f'{who}_{"listen" if k else "talk"}', *at, bearing(*at, (x, y))))
    for x, y, looks, people in teachers:
        out.append(('elder_talk', x, y, looks))
        for k, who in enumerate(people):
            a = math.radians(looks + 130 * (k / (len(people) - 1) - 0.5))
            reach = 2.3 + 0.35 * (k % 2)
            at = x + reach * math.sin(a), y + reach * math.cos(a)
            out.append((f'{who}_listen', *at, bearing(*at, (x, y))))
    house = temple.HOUSE_FRONT, temple.AXIS
    return out + [(f'{who}_pray', x, y, bearing(x, y, house)) for x, y, who in prayers]


class Wardrobe:
    """Gives everybody clothes."""

    def __init__(self, rng):
        self.rng, self.last = rng, {}

    def dressed(self, name):
        """Dyes that differ from those of the last person of the same kind. Animals and things have none, but the app asks for them."""
        who, rng = name.split('_')[0], self.rng
        k = self.last[who] = self.last.get(who, int(rng.integers(12))) + 1
        robes, wraps = ROBES.get(who, ('cream',)), WRAPS.get(who, ('cream',))
        return {'model': name, 'robe': robes[k % len(robes)], 'wrap': wraps[(k // 2 + k) % len(wraps)], 'phase': round(float(rng.uniform()), 3),
                'size': round(float(rng.uniform(0.95, 1.04)), 3)}


def people(floor, scene='', hearers=()):
    """The rounds, and everybody, for the app. `hearers` are those around the ring of the teachers: who, x, y, where they look and their dyes."""
    chance = {False: np.random.default_rng(7), True: np.random.default_rng(8)}  # the court has its own, so who is there changes nobody outside it
    wardrobes = {court: Wardrobe(rng) for court, rng in chance.items()}
    ways, walks, circles, prayers = who_is_there(scene)
    rounds, out, lengths = [], [], {}
    names = list(ways)
    for name, (area, corner, speed) in ways.items():
        path, lengths[name] = round_path(area, corner)
        rounds.append({'name': name, 'long': lengths[name], 'speed': speed, 'up': float(floor.height(*path[0])) + (temple.SKIN if name.startswith(WOMEN) else 0), 'points': np.round(path, 3).tolist()})
    for name, along, places, who in walks:
        for (aside, behind), one in zip(places, who, strict=True):
            out.append(wardrobes[name.startswith(WOMEN)].dressed(f'{one}_walk') | {'round': names.index(name), 'along': round(along * lengths[name] - behind, 2), 'aside': aside})
    stand = standing(chance, circles, prayers, [t for t in TEACHERS if scene != 'teachers' or t[:2] != RING])
    if scene == 'presentation':
        stand += [(f'{who}_listen', x, y, (bearing(x, y, ANNA) + aside) % 360) for x, y, who, aside in WAITING]
    for name, x, y, looks in stand:
        court = in_court(x, y)
        up = float(floor.height(x, y)) + (temple.SKIN if court else 0)
        out.append(wardrobes[court].dressed(name) | {'at': [round(x, 3), round(y, 3), round(up, 3)], 'looks': round(looks, 1)})
    for who, x, y, looks, robe, wrap in hearers:
        out.append(wardrobes[False].dressed(f'{who}_listen') | {'robe': robe, 'wrap': wrap, 'at': [round(x, 3), round(y, 3), round(float(floor.height(x, y)), 3)], 'looks': round(looks, 1)})
    return rounds, out


def around(stage, middle):
    """Those who stand around the ring of the teachers, turned to the boy: who, x, y, where they look and their dyes. `middle` is that of the platform."""
    def at(right, ahead):
        x, y = stage.to_map(right, ahead)
        return x - middle[0], y - middle[1]
    boy = at(*stage.focus())
    return [(who, *at(right, ahead), bearing(*at(right, ahead), boy), *dyes) for who, right, ahead, *dyes in HEARERS]


def spoken(stage, middle):
    """When the boy speaks and when his mother does, and from where: those around them turn to them."""
    now, out = [moment(stage.scene, k) for k in range(starts(stage.scene)[1])], []
    spots = {m['pose']: m['at'] for m in stage.figures()}
    for pose, speaks in (('asking', [m.asking > HE_SPEAKS_AT for m in now]), ('finding', [m.pleading > SHE_SPEAKS_AT for m in now]), ('asking', [m.answer > HE_SPEAKS_AT for m in now])):
        x, y = stage.to_map(*spots[pose])
        frames = [k for k, loud in enumerate(speaks) if loud]
        out.append({'at': [round(x - middle[0], 2), round(y - middle[1], 2)], 'from': round(frames[0] / FPS, 2), 'to': round(frames[-1] / FPS, 2), 'within': HEARS_M})
    return out


def calls(scene):
    """When somebody in the scene speaks to all who are there, and from where: Anna, from when her hands go up (Luke 2:38)."""
    _, count = starts(scene)
    speaks = [k / FPS for k in range(count) if moment(scene, k).thanks > SPEAKS_AT]
    return [{'at': list(ANNA), 'from': round(speaks[0], 2), 'to': round(speaks[-1], 2), 'within': CALL_M}]


def save(place, at, on_land, rounds, everybody, called=()):
    """Writes what HbwCrowd.cpp reads. `at` is the middle, and `on_land` says that their heights are above the land."""
    used = {p['model'] for p in everybody}
    models = {}
    for name in recordings():
        who, clip = name.split('_')
        if name in used:
            models[name] = {'stride': STRIDE_M if clip in WALKING else 0, 'seconds': CLIPS[clip].frames / FPS, 'wide': WIDE[who], 'notices': clip in NOTICES}
    with open(os.path.join(moments.OUT, f'crowd_{place}.json'), 'w') as f:
        json.dump({'at': at, 'on_land': on_land, 'dyes': {name: {'real': linear(real), 'story': linear(story)} for name, (real, story) in DYES.items()},
                   'models': models, 'strikes': STRIKES, 'rounds': rounds, 'people': everybody, 'calls': list(called)}, f)
    walkers = sum('round' in p for p in everybody)
    print(f'{place}: {len(everybody)} of them, and {walkers} walk')


def main():
    called, ring = calls(Stage('presentation').scene), Stage('teachers')  # stops here if a scene is not built, before anything is written
    floor = Floor(os.path.join(moments.OUT, 'temple.floor'))
    with open(os.path.join(moments.OUT, 'temple.json')) as f:
        at = json.load(f)['at']
    save('temple', at, False, *people(floor))
    save('presentation', at, False, *people(floor, 'presentation'), called)
    save('teachers', at, False, *people(floor, 'teachers', around(ring, at)), spoken(ring, at))


if __name__ == '__main__':
    main()
