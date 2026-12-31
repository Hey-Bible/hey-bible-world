"""Who is in a crowd, and what they do. No bpy.

Everybody faces -y and does one thing over and over. In the clothes, `robe` and `wrap` have no colour of their own: every
copy of a person gets one in unreal/Models/crowd.py.
"""
import math
from dataclasses import dataclass

from .timeline import FPS, lerp, smoothstep

PACE_MPS = 1.0  # at which a walk is recorded. Whoever walks faster or slower takes the same steps in less or more time


@dataclass(frozen=True)
class Clip:
    """One thing that people do: how long a round of it is, and how it is recorded."""

    frames: int  # of one round
    blend: int  # frames over which the end fades into the start
    lead: int  # frames before the round, in which the clothes find their swing
    every: int  # one in so many frames is kept: the material fills in the rest


def stride_frames(stride_m):
    return round(stride_m / PACE_MPS * FPS)


STRIDE_M = 0.9  # two steps
WALK = Clip(stride_frames(STRIDE_M), stride_frames(STRIDE_M), 2 * stride_frames(STRIDE_M), 1)
STILL = Clip(8 * FPS, FPS, FPS // 2, 3)
THING = Clip(3, 0, 0, 3)  # a thing that never moves: one frame
CLIPS = {'walk': WALK, 'carry': WALK, 'listen': STILL, 'talk': STILL, 'pray': STILL, 'sit': STILL,
         'graze': STILL, 'stand': STILL, 'lie': STILL, 'still': THING}
STRIKES = (0.0, 0.5)  # where in the loop of a walk the left foot and the right one come down. The app plays a step then
NOTICES = ('walk', 'listen', 'talk', 'sit')  # who does this can turn their head. Whoever prays does not look up, and a jar on a shoulder is in the way
WALKS = ('walk', 'carry')  # to carry is to walk with a water jar

# Who can be seen doing what. `real` and `story` name their looks in real_crowd.py and story_crowd.py.
PEOPLE = {
    'elder': ('walk', 'listen', 'talk', 'pray', 'sit'),
    'man': ('walk', 'listen', 'talk', 'pray', 'sit'),
    'merchant': ('walk', 'listen', 'talk'),
    'woman': ('walk', 'listen', 'talk', 'pray', 'carry'),
    'matron': ('walk', 'listen', 'talk', 'carry', 'sit'),
    'youth': ('walk', 'listen'),
}
# What else is in a village: animals, and what people carry and gather around. A model and what it does, as for people.
BEASTS = {'sheep': ('graze', 'stand', 'lie'), 'donkey': ('stand',)}
THINGS = {'jar': ('still',), 'well': ('still',)}
# How far around each of them nobody else can be, in metres.
WIDE = {**dict.fromkeys(PEOPLE, 0.3), 'sheep': 0.4, 'donkey': 0.6, 'jar': 0.15, 'well': 1.2}


def recordings():
    return [f'{who}_{clip}' for who, clips in (PEOPLE | BEASTS | THINGS).items() for clip in clips]


class OnTheSpot:
    """Stands in for timeline.Walk: somebody who stands, or walks without getting anywhere."""

    def __init__(self, stride_m, walks):
        self.stride, self.long = stride_m, 1.0 if walks else 0.0

    def come(self, m):
        return 0.0

    def seen(self, m):
        return True

    def at(self, m):
        return 0.0, 0.0

    def turned(self, m):
        return 180.0

    def step(self, m):
        return (m.time * PACE_MPS / self.stride, 1.0) if self.long else (0.0, 0.0)


def plan(clip):
    """A scene in which nothing happens for as long as the recording of a clip takes, as timeline.moment reads it."""
    frames = clip.lead + clip.frames + clip.blend
    return {'shots': [{'id': 'crowd', 'seconds': frames / FPS, 'cues': {'glory': (0, 0), 'host': (0, 0), 'awe': (0, 0)}}]}, frames


def step_of(phase, stance, travel_m):
    """Where a foot is in a stride that starts as it comes down: how far ahead in metres, and how much of its lift. It stands for `stance`
    of the stride and goes back `travel_m`, as fast as the ground, and then swings forward."""
    if phase < stance:
        return lerp(0.5, -0.5, phase / stance) * travel_m, 0.0
    swing = (phase - stance) / (1 - stance)
    return lerp(-0.5, 0.5, smoothstep(swing)) * travel_m, math.sin(math.pi * swing)
