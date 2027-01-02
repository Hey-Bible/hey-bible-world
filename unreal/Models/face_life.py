"""What the lifelike faces do in a scene: they blink, look at something, smile, marvel and speak.

    <Blender's own python3> unreal/Models/face_life.py [shepherds birth magi presentation teachers annunciation visitation naming incense]

Needs numpy. Run it after cast_real.py. Reads <name>.head.json, where each head is, and the cues of the scene. Writes <name>.face.json
and <name>.face.bin beside it: how far each bone of the face moves in each frame. heads.py puts that on the heads in Unreal.
The heads may stop before the scene does (cast_real.py --frames), if all of them stop at the same frame.

The drawn faces of the storybook look follow it too: see cast/story_face.py.

Nobody knows what their faces looked like, so all of this is staging. Only those speak here whom the text lets speak: Simeon,
Anna, in the ring of the teachers the boy Jesus, a teacher and Mary, in Nazareth Gabriel and Mary, and in the
hill country Mary and Elizabeth, and at the naming of John a kinsman, Elizabeth, Zechariah and at last a neighbor.
In the temple Gabriel and Zechariah speak, until Zechariah cannot.
"""
import json
import os
import sys
import zlib

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), 'Scripts')]
import face_rig  # noqa: E402
import facefile  # noqa: E402
from cast.timeline import FPS, moment, starts  # noqa: E402

BUILD = os.path.join(os.path.dirname(os.path.dirname(HERE)), 'build', 'unreal')
SCENES = ('shepherds', 'birth', 'magi', 'presentation', 'teachers', 'annunciation', 'visitation', 'naming', 'incense')
FULL = {'Left': 42.0, 'Right': 42.0, 'Up': 30.0, 'Down': 40.0}  # degrees that an eye turns when its control is at 1
WIDEST = {'side': 24.0, 'up': 16.0, 'down': 26.0}  # nobody turns the eyes further than this: the head would follow
STAY_S = (1.1, 3.4)  # how long somebody looks at one thing
DART_S = 0.07  # how long the eyes need from one thing to the next
BLINK_S, CLOSED = (2.4, 6.0), (0.35, 0.8, 1.0, 1.0, 0.75, 0.45, 0.2, 0.06)  # from one blink to the next, and how far the lids are closed in its frames
SYLLABLES = (3.6, 5.2)  # a second
SKY_UP, REST_UP = 13.0, -3.0  # degrees: who looks to the sky has lifted the head already, and who looks at nothing looks down a little
GREETED_S, CONSENTED_S = 14.0, 43.0  # when the angel has greeted Mary, and when she has said all to him
CALLS_S, SUNG_S = (7.0, 9.6), 36.0  # when Mary calls her greeting to Elizabeth, and when her song is over
WONDERS_S = 54.5, 56.5  # when a neighbor asks what this child will be
ANSWERED_S = 31.0  # when the boy Jesus has said all to his mother: the scene ends with a smile, and not in the middle of a word
SEEN = 45.0  # further round than this, somebody would have to turn the head
ASIDE = {'gold': 80.0}  # but the child looks out of the corner of his eyes at the chest, which is held out close beside him


# ---- Where everybody looks ----

def turned(q, points):
    """Points turned by quaternions (w first), one for each frame."""
    w, axis = q[:, :1], q[:, 1:]
    across = 2 * np.cross(axis, points)
    return points + w * across + np.cross(axis, across)


class Head:
    """Where one head is in every frame, on the stage: right, ahead and up, in metres."""

    def __init__(self, about):
        moves = np.array([frame['head'] for frame in about['frames']])
        self.turn = moves[:, :4]
        rest = np.tile([0.0, about['front'] + 0.03, about['eyes']], (len(moves), 1))
        self.eyes = turned(self.turn, rest) + moves[:, 4:]

    def ahead(self, metres, down):
        """A point in front of the chest, where arms hold something."""
        way = turned(self.turn, np.tile([0.0, -1.0, 0.0], (len(self.turn), 1)))
        way[:, 2] = 0
        way /= np.linalg.norm(way, axis=1, keepdims=True)
        return self.eyes + way * metres - [0, 0, down]

    def angles(self, point):
        """How far to its own left and up a head has to look to see a point, in degrees."""
        away = point - self.eyes
        x, y, z = turned(self.turn * [1, -1, -1, -1], away).T
        return np.degrees(np.arctan2(x, -y)), np.degrees(np.arctan2(z, np.hypot(x, y)))


class DrawnHead(Head):
    """The same for a drawn head, from its turns and its eyes. It looks along +y at rest, so it has half a turn more."""

    def __init__(self, turns, eyes):
        w, x, y, z = np.asarray(turns, float).T
        self.turn, self.eyes = np.stack([-z, y, -x, w], -1), np.asarray(eyes, float)


def places(scene, name, heads, now):
    """The things that can be looked at, by name: a point for every frame. `now` has a Moment for each."""
    count = len(now)

    def fixed(*at):
        return np.tile(np.array(at, float), (count, 1))
    out = {who: head.eyes for who, head in heads.items()}
    if name == 'shepherds':
        at = {member.get('id'): member['at'] for group in scene['cast'] for member in [group, *group.get('members', [])] if 'at' in member}
        fire = next(prop for prop in scene['props'] if prop['kind'] == 'campfire')
        out |= {'angel': fixed(*at['angel'], 1.7), 'fire': fixed(*fire['placements'][0]['at'], 0.25)}
    if name == 'birth':
        out['child'] = fixed(0.0, 0.35, 0.6)
    if name == 'magi':
        out['child'] = heads['mary'].ahead(0.30, 0.30)
        for member in [member for group in scene['cast'] for member in group.get('members', [])]:
            if member.get('gift') == 'gold' and member['id'] in heads:
                out['gold'] = heads[member['id']].ahead(0.23, 0.37)  # where he holds it out when he kneels
    if name == 'annunciation':
        out['wool'] = heads['mary'].ahead(0.24, 0.50)
    if name == 'visitation':
        out['belly'] = heads['elizabeth'].ahead(0.26, 0.50)
    if name == 'naming':
        out |= {'child': heads['elizabeth'].ahead(0.28, 0.42), 'tablet': heads['zechariah'].ahead(0.40, 0.58)}
    if name == 'incense':
        out['altar'] = fixed(0.0, 5.0, 0.95)
    if name == 'presentation':
        gone = np.array([m.giving for m in now])[:, None]
        out['child'] = heads['mary'].ahead(0.27, 0.42) * (1 - gone) + heads['simeon'].ahead(0.27, 0.42) * gone
    return out


def interest(name, who, m):
    """What somebody looks at in this moment, and how much each thing draws them."""
    if name == 'shepherds':
        if m.host > 0.2:
            return {'sky': 3, 'angel': 1}
        if m.awe > 0.15 or m.glory > 0.3:
            return {'angel': 1}
        return {'fire': 3, **{other: 1 for other in ('elder', 'younger', 'youth') if other != who}}
    if name == 'birth':
        if who in ('mary', 'joseph'):
            other = 'joseph' if who == 'mary' else 'mary'
            return {'child': 2, 'elder': 2, 'younger': 1, 'youth': 1} if 0.55 < m.arrival and m.time < 18 else {'child': 4, other: 1}
        return {'child': 5, 'mary': 1, 'joseph': 1}
    if name == 'magi':
        if who == 'jesus':
            if m.worship > 0.7:
                return {'gold': 1}  # the other gifts are further off and higher than his eyes, and his head bows
            return {'magus1': 2, 'magus2': 2, 'magus3': 2, 'mary': 1}
        return {'child': 3, 'magus1': 1, 'magus2': 1, 'magus3': 1} if who == 'mary' else {'child': 5, 'mary': 1}
    if name == 'teachers':
        return in_the_ring(who, m)
    if name == 'annunciation':
        if who == 'gabriel':
            return {'mary': 1}
        return {'gabriel': 1} if m.turning > 0.3 else {'wool': 1}
    if name == 'visitation':
        if who == 'mary':
            return {'sky': 1} if m.praise > 0.45 else {'elizabeth': 1}
        return {'belly': 1} if m.turning < 0.3 or 0.4 < m.amazed and m.joining < 0.02 else {'mary': 1}
    if name == 'naming':
        return at_the_naming(who, m)
    if name == 'incense':
        if who == 'gabriel':
            return {'zechariah': 1}
        return {'gabriel': 1} if m.turning > 0.3 else {'altar': 1}
    if who == 'simeon':
        return {'sky': 1} if m.praise > 0.45 else {'child': 4, 'mary': 1 if m.giving < 0.9 else 0}
    if who == 'anna':
        return {'sky': 1} if m.thanks > 0.5 else {'child': 3, 'simeon': 1}
    if m.giving > 0.8:
        return {'child': 3, 'simeon': 3, 'anna': 2 if m.joining > 0.3 else 0}
    return {'child': 3, 'simeon': 2}


def in_the_ring(who, m):
    """The same for Jesus at twelve: he looks at those he talks with, and they look at him, and at his mother when she speaks."""
    if who == 'jesus':
        if m.turning > 0.3:
            return {'mary': 5, 'joseph': 1}
        return {'teacher-old': 3, 'teacher-young': 1} if m.asking > 0.3 else {'teacher-old': 5}
    if who in ('mary', 'joseph'):
        return {'jesus': 1}
    if m.pleading > 0.3:
        return {'mary': 2, 'jesus': 2}
    if m.asking > 0.3 or m.answer > 0.3:
        return {'jesus': 1}
    return {'jesus': 3, **{other: 2 for other in ('teacher-old', 'teacher-grey', 'teacher-young') if other != who}}


def at_the_naming(who, m):
    """The same for the day on which John gets his name: they look at who speaks or makes signs, at the tablet, and at the child."""
    if m.turning > 0.3:
        return {'child': 1}
    if who == 'zechariah':
        if m.praise > 0.4:
            return {'sky': 1}
        if m.answer > 0.4:
            return {'kinsman': 2, 'elizabeth': 2, 'neighbor': 1}
        if m.giving > 0.6:
            return {'tablet': 1}
        if m.joining > 0.15:
            return {'kinswoman': 1}
        return {'kinsman': 1} if m.signing > 0.2 else {'child': 3, 'elizabeth': 1}
    if m.praise > 0.02:
        return {'zechariah': 1}
    if m.answer > 0.2:
        return {'tablet': 4, 'zechariah': 1}
    if m.signing > 0.2 or m.joining > 0.02:
        return {'zechariah': 1}
    if who == 'elizabeth':
        return {'kinsman': 1} if m.telling > 0.2 else {'child': 3, 'kinsman': 1 if m.arrival > 0.8 else 0}
    return {'elizabeth': 1} if m.telling > 0.2 or m.asking > 0.2 else {'child': 3, 'elizabeth': 1}


def chosen(head, seen, draws, at, rng):
    """One of the things that draw somebody and that they can see from here, and the angles to it."""
    ways = {thing: head.angles(seen[thing]) for thing, weight in draws.items() if weight and thing in seen}
    ways = {thing: way for thing, way in ways.items() if abs(way[0][at]) < ASIDE.get(thing, SEEN)}
    ahead = np.zeros(len(head.eyes))
    if draws.get('sky'):
        ways['sky'] = ahead, ahead + SKY_UP
    if not ways:
        return None, (ahead, ahead + REST_UP)
    weights = np.array([draws[thing] for thing in ways], float)
    thing = list(ways)[rng.choice(len(ways), p=weights / weights.sum())]
    return thing, ways[thing]


def gaze(name, who, head, seen, now, rng):
    """How far the eyes turn to the left and up in every frame, and the frames in which they jump far."""
    side, up, jumps = np.zeros(len(now)), np.zeros(len(now)), []
    at = 0
    while at < len(now):
        until = min(len(now), at + int(rng.uniform(*STAY_S) * FPS))
        draws = interest(name, who, now[at])
        # Something new that draws everybody cuts a look short.
        until = next((k for k in range(at + 1, until) if set(interest(name, who, now[k])) != set(draws)), until)
        _, (left, above) = chosen(head, seen, draws, at, rng)
        side[at:until] = np.clip(left[at:until], -WIDEST['side'], WIDEST['side']) + rng.normal(0, 0.8)
        up[at:until] = np.clip(above[at:until], -WIDEST['down'], WIDEST['up']) + rng.normal(0, 0.6)
        if at and np.hypot(side[at] - side[at - 1], up[at] - up[at - 1]) > 9:
            jumps.append(at)
        at = until
    return soft(side, DART_S), soft(up, DART_S), jumps


def soft(line, seconds):
    """A line without sudden steps."""
    reach = max(1, round(seconds * FPS))
    kernel = np.hanning(2 * reach + 1 + 2)[1:-1]
    padded = np.pad(np.asarray(line, float), reach, mode='edge')
    return np.convolve(padded, kernel / kernel.sum(), 'valid')


# ---- What the face does ----

def blinks(count, jumps, rng):
    """How far the lids are closed in every frame. People often blink as they look somewhere else."""
    lids = np.zeros(count)
    at = rng.uniform(0.4, 2.5) * FPS
    starts_at = [int(j) for j in jumps if rng.random() < 0.6]
    while at < count:
        starts_at.append(int(at))
        at += rng.uniform(*BLINK_S) * FPS
    last = -FPS
    for start in sorted(starts_at):
        if start - last < 0.8 * FPS:
            continue
        for k, closed in enumerate(CLOSED[:count - start]):
            lids[start + k] = closed
        last = start
    return lids


def drift(count, rng, seconds=1.6):
    """Slow small changes between -1 and 1: no face is ever quite still."""
    knots = rng.uniform(-1, 1, int(count / FPS / seconds) + 3)
    return soft(np.interp(np.arange(count) / FPS / seconds, np.arange(len(knots)), knots), 0.4)


def speech(loud, rng):
    """How far the jaw is open, the lips are round and the lips are wide while somebody speaks: `loud` from 0 to 1 says when."""
    count = len(loud)
    jaw, round_, wide = (np.zeros(count) for _ in range(3))
    t, end, phrase = 0.0, count / FPS, rng.uniform(1.4, 2.6)
    while t < end:
        long = 1 / rng.uniform(*SYLLABLES)
        a, b = int(t * FPS), min(count, int((t + long) * FPS) + 1)
        shape = np.sin(np.linspace(0, np.pi, max(2, b - a)))[:b - a]
        jaw[a:b] = np.maximum(jaw[a:b], shape * rng.uniform(0.10, 0.30))
        lips = round_ if rng.random() < 0.4 else wide
        lips[a:b] = np.maximum(lips[a:b], shape * rng.uniform(0.1, 0.4))
        t, phrase = t + long, phrase - long
        if phrase < 0:  # a breath
            t, phrase = t + rng.uniform(0.35, 0.7), rng.uniform(1.4, 2.6)
    return [soft(line, 0.05) * loud for line in (jaw, round_, wide)]


def feelings(name, who, now):
    """How much somebody marvels, smiles and speaks in every frame, from 0 to 1."""
    marvel, smile, speak = (np.zeros(len(now)) for _ in range(3))
    for k, m in enumerate(now):
        if name == 'shepherds':
            fright = m.awe * (1 - 0.5 * min(1.0, max(0.0, (m.time - 11) / 3)))  # "do not be afraid", from the third shot on
            marvel[k], smile[k] = fright, 0.45 * m.host + (0.2 * m.awe if m.time > 13 else 0)
        elif name == 'birth':
            smile[k] = {'mary': 0.45, 'joseph': 0.3}.get(who, 0.5 * max(0.0, m.arrival - 0.7) / 0.3)
            marvel[k] = 0 if who in ('mary', 'joseph') else 0.35 * max(0.0, m.arrival - 0.6) / 0.4
        elif name == 'magi':
            smile[k] = 0.35 if who == 'mary' else 0.25 * m.arrival + 0.2 * m.worship
            marvel[k] = 0.25 * m.arrival * (1 - m.worship) if who != 'mary' else 0.1
        elif name == 'teachers':
            smile[k], marvel[k], speak[k] = ring_feelings(who, m)
        elif name == 'annunciation':
            smile[k], marvel[k], speak[k] = message_feelings(who, m)
        elif name == 'visitation':
            smile[k], marvel[k], speak[k] = visit_feelings(who, m)
        elif name == 'naming':
            smile[k], marvel[k], speak[k] = naming_feelings(who, m)
        elif name == 'incense':
            smile[k], marvel[k], speak[k] = altar_feelings(who, m)
        elif who == 'simeon':
            smile[k], marvel[k], speak[k] = 0.3 + 0.4 * m.giving, 0.25 * m.praise, m.praise > 0.5
        elif who == 'anna':
            smile[k], marvel[k], speak[k] = 0.25 + 0.45 * m.joining, 0.12 * m.thanks, m.thanks > 0.4
        else:
            smile[k], marvel[k] = 0.25 + 0.1 * m.giving, 0.3 * m.praise
    return soft(marvel, 0.4), soft(smile, 0.5), soft(speak, 0.15)


def ring_feelings(who, m):
    """How much somebody around the boy Jesus smiles, marvels and speaks (Luke 2:46-49)."""
    if who == 'jesus':
        return 0.30 + 0.10 * m.answer + (0.15 if m.time > ANSWERED_S else 0), 0.05, m.asking > 0.5 or 0.4 < m.answer and m.time < ANSWERED_S
    if who == 'mary':  # "in great distress"
        return 0.05, 0.45 * m.joining, m.pleading > 0.4 and m.answer < 0.05
    if who == 'joseph':
        return 0.10, 0.35 * m.joining, False
    return 0.20 + 0.15 * m.amazed, 0.55 * m.amazed, who == 'teacher-old' and m.time > 0.5 and m.asking + m.amazed < 0.1


def message_feelings(who, m):
    """The same for Gabriel and Mary (Luke 1:28-38). He greets her and brings his message, she asks him, he answers, and she says yes."""
    if who == 'gabriel':
        greets = m.arrival > 0.97 and m.time < GREETED_S
        return 0.22 + 0.15 * m.answer, 0.0, (greets or m.telling > 0.6) and m.answer < 0.05 and m.asking < 0.9
    asks, consents = m.asking > 0.5 and m.telling < 0.3, 0.4 < m.answer and m.time < CONSENTED_S
    return 0.12 + 0.10 * (1 - m.turning) + (0.30 if m.time > CONSENTED_S else 0), 0.75 * m.amazed + 0.15 * m.asking, asks or consents


def visit_feelings(who, m):
    """The same for Mary and Elizabeth (Luke 1:40-55). Mary calls a greeting, Elizabeth blesses her, and Mary sings."""
    if who == 'mary':
        sings = m.praise > 0.35 and m.telling < 0.3 and m.time < SUNG_S
        return 0.35 + (0.25 if m.time > SUNG_S else 0), 0.10 * m.praise, CALLS_S[0] < m.time < CALLS_S[1] or sings
    return 0.15 + 0.30 * m.giving + (0.15 if m.time > SUNG_S else 0), 0.75 * m.amazed, m.telling > 0.6 and m.praise < 0.02


def naming_feelings(who, m):
    """The same for those who are there when John gets his name (Luke 1:57-66). His father says nothing until he has written it."""
    marvel, glad = 0.8 * m.amazed * (1 - m.turning), 0.15 * m.turning
    if who == 'zechariah':
        return 0.20 + 0.25 * m.praise + glad, 0.25 * m.signing, m.praise > 0.5 and m.amazed > 0.99
    if who == 'elizabeth':
        return 0.32 + glad, 0.5 * marvel, m.telling > 0.6
    if who == 'kinsman':
        return 0.25 + glad, marvel, m.asking > 0.5
    return 0.30 + glad, marvel, who == 'neighbor' and WONDERS_S[0] < m.time < WONDERS_S[1]


def altar_feelings(who, m):
    """The same for Gabriel and Zechariah (Luke 1:12-20). He is afraid, he asks, and then he opens his mouth and no word comes."""
    if who == 'gabriel':
        return 0.16, 0.0, m.telling > 0.6 and m.asking < 0.9
    return 0.0, 0.9 * m.amazed + 0.2 * m.asking + 0.75 * m.silenced, m.asking > 0.5 and m.telling < 0.3


def both(name, line):
    return {name + 'L': line, name + 'R': line}


def controls(name, who, head, seen, now):
    """Every control of a face that moves, in every frame."""
    rng = np.random.default_rng(zlib.crc32(f'{name}/{who}'.encode()))
    count = len(now)
    side, up, jumps = gaze(name, who, head, seen, now, rng)
    marvel, smile, speak = feelings(name, who, now)
    jaw, round_, wide = speech(speak, rng)
    lids, idle = blinks(count, jumps, rng), [drift(count, rng) for _ in range(3)]
    brows = 0.42 * marvel + 0.05 + 0.05 * idle[0] + 0.18 * speak * (0.5 + 0.5 * idle[2])
    out = {**both('eyeBlink', lids),
           **both('eyeLookLeft', np.maximum(side, 0) / FULL['Left']), **both('eyeLookRight', np.maximum(-side, 0) / FULL['Right']),
           **both('eyeLookUp', np.maximum(up, 0) / FULL['Up']), **both('eyeLookDown', np.maximum(-up, 0) / FULL['Down']),
           **both('eyeWiden', 0.45 * marvel * (1 - lids)), **both('eyeSquintInner', 0.22 * smile), **both('eyeCheekRaise', 0.30 * smile),
           **both('browRaiseIn', brows), **both('browRaiseOuter', 0.8 * brows),
           **both('mouthCornerPull', 0.75 * smile + 0.03 * idle[1]), **both('mouthStretch', 0.35 * wide),
           'jawOpen': 0.13 * marvel + jaw + 0.012 * (1 + idle[1])}
    for lip in ('UL', 'UR', 'DL', 'DR'):
        out['mouthFunnel' + lip] = 0.6 * round_
    return {control: np.clip(line, 0, 1) for control, line in out.items()}


# ---- The files ----

def moments(scene, counts):
    """The moment of every frame that the heads have. `counts` says how many frames each head has."""
    total, lengths = starts(scene)[1], set(counts.values())
    if len(lengths) > 1 or max(lengths, default=0) > total:
        raise RuntimeError(f'The scene has {total} frames, but the heads have {counts}: run cast_real.py again for all of them, with the same --frames or without it')
    count = lengths.pop() if lengths else total
    if count < total:
        print(f'[face] the heads stop after {count} of the {total} frames. If you did not ask for that with --frames, run cast_real.py again')
    return [moment(scene, k) for k in range(count)]


def read(name):
    folder = os.path.join(BUILD, name, 'real')
    with open(os.path.join(BUILD, name, 'scene.json')) as f:
        scene = json.load(f)['scene']
    heads = {}
    for file in sorted(os.listdir(folder)):
        if file.endswith(('.head.json', '.look.json')):
            with open(os.path.join(folder, file)) as f:
                heads[file.split('.')[0]] = Head(json.load(f))
    return folder, scene, heads, moments(scene, {who: len(head.eyes) for who, head in heads.items()})


def write(folder, who, rig, frames, stamps):
    bones, moves = rig.moves(frames)
    if np.abs(moves[..., 6:]).max() > 0.001:
        raise RuntimeError(f'Bones of {who} grow, and heads.py does not know how')
    face_rig.in_unreal(moves)[..., :7].astype('<f4').tofile(os.path.join(folder, f'{who}.face.bin'))
    with open(os.path.join(folder, f'{who}.face.json'), 'w') as f:
        json.dump({'bones': bones, 'frames': len(moves), 'heads': stamps}, f)
    return len(bones)


def main(names):
    rig = face_rig.Rig()
    for name in names or SCENES:
        folder, scene, heads, now = read(name)
        seen, stamps = places(scene, name, heads, now), facefile.stamps(folder)
        for who, head in heads.items():
            if not os.path.exists(os.path.join(folder, f'{who}.head.json')):
                continue  # he keeps his own head, and cast/real_face.py moves it
            frames = controls(name, who, head, seen, now)
            count = write(folder, who, rig, frames, stamps)
            print(f'[face] {name}/{who}: {len(now)} frames, {count} bones, {int((np.diff(frames["eyeBlinkL"]) > 0.3).sum())} blinks, '
                  f'jaw up to {frames["jawOpen"].max():.2f}, side {head.angles(seen["child"])[0].mean() if "child" in seen else 0:.0f}')


if __name__ == '__main__':
    main(sys.argv[1:])
