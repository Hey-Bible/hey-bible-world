"""Which moment of a scene shows what: shots, camera moves and cues as a function of time. No bpy.

The shots of a scene follow each other on one clock, so the cast is animated once, from frame 0 to
the end, and every camera films its own part of it.
"""
import math
from dataclasses import dataclass

FPS = 30


def smoothstep(t):
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)


def lerp(a, b, t):
    if isinstance(a, (list, tuple)):
        return tuple(lerp(p, q, t) for p, q in zip(a, b))
    return a + (b - a) * t


@dataclass(frozen=True)
class Moment:
    """Everything that changes from one frame to the next. The cues run from 0 to 1."""

    shot: str
    time: float  # seconds into the scene
    glory: float  # how brightly the glory of the Lord shines
    host: float  # how much of the heavenly host has appeared
    awe: float  # how far the people and animals have turned to the light
    arrival: float = 0.0  # how far those who walk in have come
    arrived: bool = False  # whether they are in the picture at all
    worship: float = 0.0  # how far those who bring gifts have knelt down
    giving: float = 0.0  # how far the child has passed from one pair of arms to the other
    praise: float = 0.0  # how far the one who took him has lifted his face
    joining: float = 0.0  # how far those who come up later have come
    thanks: float = 0.0  # how far somebody has lifted their hands
    asking: float = 0.0  # how far the boy has lifted his hand to speak
    amazed: float = 0.0  # how far those who hear him marvel
    turning: float = 0.0  # how far he has turned to the one who finds him, or she to the one who comes
    pleading: float = 0.0  # how far she holds out her hands to him
    answer: float = 0.0  # how far he has opened his hands to answer her, or Mary hers to answer the angel
    telling: float = 0.0  # how far the angel has lifted his hand to speak, or Elizabeth has begun to
    signing: float = 0.0  # how far somebody talks with his hands
    writing: float = 0.0  # how much of the words on the tablet is written
    silenced: float = 0.0  # how far the one who cannot speak has lifted a hand to his mouth


def frames_of(shot):
    return max(1, round(shot['seconds'] * FPS))


def starts(scene):
    """The first frame of every shot on the scene's clock, and the frame after the last one."""
    out, at = {}, 0
    for shot in scene['shots']:
        out[shot['id']] = at
        at += frames_of(shot)
    return out, at


def moment(scene, frame):
    """The state of the scene at a frame of its clock. Before the start and after the end, it holds."""
    first, total = starts(scene)
    frame = min(max(frame, 0), total - 1)
    shot = [s for s in scene['shots'] if first[s['id']] <= frame][-1]
    t = (frame - first[shot['id']]) / frames_of(shot)

    # The light arrives early in its shot, so that people have time to react to it.
    def cue(name, begin, end):
        return lerp(*shot['cues'][name], smoothstep((t - begin) / (end - begin)))

    def later(name, course):
        """A cue that a shot may leave out."""
        return lerp(*shot['cues'].get(name, (0, 0)), course)

    def lifted(name, begin, end):
        """The same for somebody who lifts their hands in the middle of a shot, but lets them sink as soon as the next one starts."""
        first, last = shot['cues'].get(name, (0, 0))
        return lerp(first, last, smoothstep(part(t, 0.0, 0.16) if last < first else part(t, begin, end)))

    walk = shot['cues'].get('arrival', (0, 0))
    steps = stroll(t / 0.86) if walk[1] == 1 else t  # who is still under way when the shot ends does not slow down
    return Moment(shot['id'], frame / FPS, cue('glory', 0.12, 0.5), cue('host', 0.05, 0.85), cue('awe', 0.22, 0.6),
                  lerp(*walk, steps), walk[1] > 0, later('worship', part(t, 0.05, 0.80)), later('giving', part(t, 0.02, 0.95)),
                  later('praise', smoothstep(part(t, 0.05, 0.55))), later('joining', amble(part(t, 0.03, 0.66))), later('thanks', smoothstep(part(t, 0.65, 0.89))),
                  lifted('asking', 0.06, 0.24), lifted('amazed', 0.50, 0.75), later('turning', smoothstep(part(t, 0.42, 0.62))),
                  lifted('pleading', 0.62, 0.78), later('answer', smoothstep(part(t, 0.12, 0.30))),
                  lifted('telling', 0.04, 0.18), lifted('signing', 0.05, 0.20), later('writing', part(t, 0.04, 0.94)), lifted('silenced', 0.28, 0.46))


def part(t, begin, end):
    """How much of the time from `begin` to `end` has gone."""
    return min(max((t - begin) / (end - begin), 0.0), 1.0)


def amble(t):
    """Walks at an even pace, but starts and stops softly."""
    soft = 0.2
    pace = 1 / (1 - soft)
    if t < soft:
        return pace * t * t / (2 * soft)
    return pace * (t - soft / 2) if t < 1 - soft else 1 - pace * (1 - t) ** 2 / (2 * soft)


def kneeling(m, late):
    """How far somebody has knelt down who starts a little later than the first: 0 to 1."""
    return smoothstep((m.worship - late) / 0.7)


def stroll(t):
    """Walks at an even pace and slows down only for the last steps."""
    t, slow = min(max(t, 0.0), 1.0), 0.25
    pace = 1 / (1 - slow / 2)
    return pace * t if t < 1 - slow else 1 - pace * (1 - t) ** 2 / (2 * slow)


STRIDE_M = 1.15  # two steps
TURN_M = 0.9  # how much way it takes to go round a corner


class Walk:
    """How somebody walks in from member['from'] to member['at'], and past member['via'] if there is one. Without a
    `from` they are there all the time. Who `joins` stands at `from` until the joining cue runs."""

    def __init__(self, member):
        self.end, self.facing, self.stride = member['at'], member['facing_deg'], STRIDE_M
        self.start, self.joins = member.get('from', self.end), member.get('joins', False)
        corner = member.get('via', self.end)
        self.corner, self.first = corner, math.dist(self.start, corner)
        self.long = self.first + math.dist(corner, self.end)
        self.way = bearing(self.start, corner) if self.long else self.facing
        self.then = bearing(corner, self.end) if corner != self.end else self.way
        self.waits = member.get('waits_deg', self.way)

    def come(self, m):
        """How much of the way lies behind them, 0 to 1."""
        return m.joining if self.joins else m.arrival

    def seen(self, m):
        return not self.long or self.joins or m.arrived

    def at(self, m):
        if not self.long:
            return tuple(self.end)
        gone = self.come(m) * self.long
        if gone < self.first:
            return lerp(tuple(self.start), tuple(self.corner), gone / self.first)
        return lerp(tuple(self.corner), tuple(self.end), (gone - self.first) / (self.long - self.first or 1))

    def turned(self, m):
        """Which way they face: along the way, and at the end to what they came for."""
        if not self.long:
            return self.facing
        way = turn(turn(self.waits, self.way, m.turning), self.then, smoothstep((self.come(m) * self.long - self.first) / TURN_M + 0.5))
        return turn(way, self.facing, smoothstep((self.come(m) - 0.82) / 0.18))

    def step(self, m):
        """Where in the stride they are, 0 to 1 and on, and how long their steps are: 0 when they stand."""
        gone = self.come(m) * self.long
        left = min(gone, self.long - gone) if self.joins else self.long - gone  # who joins starts from standing still
        return gone / self.stride, smoothstep(left / 0.7) if self.long else 0.0


def flicker(t):
    """Firelight, from about 0.8 to 1.2, the same every run."""
    return 1 + 0.1 * math.sin(t * 11.3) + 0.06 * math.sin(t * 23.7 + 1) + 0.04 * math.sin(t * 5.1 + 2)


def bearing(a, b):
    """Degrees clockwise from forward (+y), from point a to point b."""
    return math.degrees(math.atan2(b[0] - a[0], b[1] - a[1]))


def turn(start_deg, end_deg, t):
    """Turns the short way round."""
    return start_deg + ((end_deg - start_deg + 180) % 360 - 180) * t


def span(t, begin, end):
    return smoothstep((t - begin) / (end - begin))


def strewing(m):
    """What the right hand of Zechariah does with the incense: how far it is in the bowl, over the coals, back before
    his chest, so that it does not go down through the altar, and done."""
    t = m.giving
    takes = span(t, 0.03, 0.20) * (1 - span(t, 0.28, 0.48))
    strews = span(t, 0.28, 0.48) * (1 - span(t, 0.72, 0.85))
    done = span(t, 0.85, 0.99)
    return takes, strews, span(t, 0.72, 0.85) * (1 - done), done
