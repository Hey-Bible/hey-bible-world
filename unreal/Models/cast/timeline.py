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

    return Moment(shot['id'], frame / FPS, cue('glory', 0.12, 0.5), cue('host', 0.05, 0.85), cue('awe', 0.22, 0.6))


def flicker(t):
    """Firelight, from about 0.8 to 1.2, the same every run."""
    return 1 + 0.1 * math.sin(t * 11.3) + 0.06 * math.sin(t * 23.7 + 1) + 0.04 * math.sin(t * 5.1 + 2)


def bearing(a, b):
    """Degrees clockwise from forward (+y), from point a to point b."""
    return math.degrees(math.atan2(b[0] - a[0], b[1] - a[1]))


def turn(start_deg, end_deg, t):
    """Turns the short way round."""
    return start_deg + ((end_deg - start_deg + 180) % 360 - 180) * t
