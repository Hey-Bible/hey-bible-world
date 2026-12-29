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

    walk = shot['cues'].get('arrival', (0, 0))
    steps = stroll(t / 0.86) if walk[1] == 1 else t  # who is still under way when the shot ends does not slow down
    return Moment(shot['id'], frame / FPS, cue('glory', 0.12, 0.5), cue('host', 0.05, 0.85), cue('awe', 0.22, 0.6),
                  lerp(*walk, steps), walk[1] > 0, later('worship', min(max((t - 0.05) / 0.75, 0.0), 1.0)))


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
    `from` they are there all the time."""

    def __init__(self, member):
        self.end, self.facing = member['at'], member['facing_deg']
        self.start = member.get('from', self.end)
        corner = member.get('via', self.end)
        self.corner, self.first = corner, math.dist(self.start, corner)
        self.long = self.first + math.dist(corner, self.end)
        self.way = bearing(self.start, corner) if self.long else self.facing
        self.then = bearing(corner, self.end) if corner != self.end else self.way

    def seen(self, m):
        return not self.long or m.arrived

    def at(self, m):
        if not self.long:
            return tuple(self.end)
        gone = m.arrival * self.long
        if gone < self.first:
            return lerp(tuple(self.start), tuple(self.corner), gone / self.first)
        return lerp(tuple(self.corner), tuple(self.end), (gone - self.first) / (self.long - self.first or 1))

    def turned(self, m):
        """Which way they face: along the way, and at the end to what they came for."""
        if not self.long:
            return self.facing
        way = turn(self.way, self.then, smoothstep((m.arrival * self.long - self.first) / TURN_M + 0.5))
        return turn(way, self.facing, smoothstep((m.arrival - 0.82) / 0.18))

    def step(self, m):
        """Where in the stride they are, 0 to 1 and on, and how long their steps are: 0 when they stand."""
        left = self.long * (1 - m.arrival)
        return m.arrival * self.long / STRIDE_M, smoothstep(left / 0.7) if self.long else 0.0


def flicker(t):
    """Firelight, from about 0.8 to 1.2, the same every run."""
    return 1 + 0.1 * math.sin(t * 11.3) + 0.06 * math.sin(t * 23.7 + 1) + 0.04 * math.sin(t * 5.1 + 2)


def bearing(a, b):
    """Degrees clockwise from forward (+y), from point a to point b."""
    return math.degrees(math.atan2(b[0] - a[0], b[1] - a[1]))


def turn(start_deg, end_deg, t):
    """Turns the short way round."""
    return start_deg + ((end_deg - start_deg + 180) % 360 - 180) * t
