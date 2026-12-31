"""The storybook people of a crowd."""
import math

import bpy
import numpy as np
from mathutils import Euler, Vector

from . import story, things
from .crowd import BEASTS, CLIPS, STRIDE_M, STRIKES, THINGS, WALKS, OnTheSpot, plan, step_of
from .face_rows import SHUT, SUNK_M
from .real_bake import Take
from .story_temple import FOLDED, HANGING, LIFTED, SWINGING, shapes
from .timeline import moment

ROBE = {'robe': 'robe', 'fold': 'robe-fold', 'under': 'cream', 'nod': 6}
LOOKS = {
    'elder': {**ROBE, 'sash': 'brown', 'cloth': 'cream', 'band': 'blue', 'hair': 'grey-hair', 'beard': 1.6, 'height': 0.99},
    'man': {**ROBE, 'sash': 'wheat', 'cloth': 'wrap', 'band': 'brown', 'hair': 'hair', 'beard': 1.15, 'height': 1.03},
    'merchant': {**ROBE, 'sash': 'cream-deep', 'cloth': 'wrap', 'band': 'terracotta', 'hair': 'brown', 'beard': 1.3, 'height': 1.05},
    'woman': {**ROBE, 'sash': 'cream-deep', 'cloth': 'wrap', 'band': None, 'hair': 'hair', 'beard': None, 'height': 0.95, 'brow': 0.0055},
    'matron': {**ROBE, 'sash': 'stone', 'cloth': 'wrap', 'band': None, 'hair': 'grey-hair', 'beard': None, 'height': 0.91, 'brow': 0.006},
    'youth': {**ROBE, 'sash': 'brown', 'cloth': None, 'band': None, 'hair': 'hair', 'beard': None, 'height': 0.9},
}
story.LOOKS.update({f'crowd-{who}': look for who, look in LOOKS.items()})


def telling(up, out):
    """The left hand rests before the body, and the right one tells the story."""
    return {'west': FOLDED['west'], 'east': ((0.31, 0.12, 0.96), (0.25 + out, 0.36, 1.04 + up), 45 - 120 * up, 30, 0)}


def bearing_jar():
    """The right arm goes up to the jar on her shoulder, and the left one swings."""
    held = (0.36, 0.09, 1.10), (0.345, 0.14, 1.30), 12, 0, 0
    return [{**arms, 'east': held} for arms in (HANGING, *SWINGING)]


KNEES = {'east': ((0.28, 0.14, 0.95), (0.15, 0.40, 0.95), 80), 'west': ((-0.28, 0.14, 0.95), (-0.15, 0.40, 0.95), 80)}
SAT_M = 0.49  # how much lower the arms of somebody are who sits


def sitting():
    return {'seated': True} | shapes(*[{side: ((*elbow[:2], elbow[2] - SAT_M), (*hand[:2], hand[2] - SAT_M), *rest) for side, (elbow, hand, *rest) in KNEES.items()}] * 2)


ARMS = {'carry': shapes(*bearing_jar()), 'sit': sitting(), 'walk': shapes(HANGING, *SWINGING), 'listen': shapes(FOLDED, FOLDED), 'talk': shapes(telling(0, 0), telling(0.10, 0.03), telling(-0.05, 0.05)), 'pray': shapes(LIFTED, LIFTED)}

STANCE, LIFT_M, UNDER_M, TOES_UP = 0.5, 0.028, 0.06, 8  # of the stride a foot stands; how high it goes; where its middle is under them; degrees


def tuck(band):
    """Draws the back of a headband in, away from the head cloth over it. With few faces the two would cross."""
    for v in band.vertices:
        behind = min(1.0, max(0.0, (0.03 - v.co.y) / 0.08))
        v.co.x *= 1 - 0.07 * behind
        v.co.y *= 1 - 0.07 * behind


def shut(mouth):
    """Makes an open mouth small and sinks it into the face. The material brings it out when they speak: see face_rows.py."""
    at = np.array([v.co for v in mouth.data.vertices])
    middle = at.mean(0)
    for v, p in zip(mouth.data.vertices, (at - middle) * (1.5, 0.7, SHUT) + middle - (0, SUNK_M, 0.005)):
        v.co = p


class Passer(story.Figure):
    def __init__(self, kit, who, clip):
        self.clip = clip
        super().__init__(kit, {'id': who, 'look': f'crowd-{who}', 'pose': 'seated' if clip == 'sit' else 'standing', 'at': (0.0, 0.0), 'facing_deg': 180.0}, (0.0, -5.0))
        self.walk = OnTheSpot(STRIDE_M, clip in WALKS)
        self.phase = 0.0
        self.feet = []
        if clip in WALKS:
            self.feet = [self.free_foot(who, side) for side in (-1, 1)]
        if clip == 'carry':
            things.in_storybook(kit, 'jar', self.body, (0.275, -0.02, 1.175))
        mouth = bpy.data.objects[f'{who}-gasp']
        self.awed.remove(mouth)
        shut(mouth)
        band = bpy.data.objects.get(f'{who}-band')
        if band:
            tuck(band.data)

    @staticmethod
    def free_foot(who, side):
        """Takes a foot off the body, which rocks, so that it can stand still on the ground."""
        foot = bpy.data.objects[f'{who}-foot{side}']
        foot.parent = None
        points = np.array([v.co for v in foot.data.vertices])
        return foot, Vector((points.min(0) + points.max(0)) / 2)

    def update(self, m):
        super().update(m)
        stride = self.walk.step(m)[0]
        for (foot, middle), strike in zip(self.feet, STRIKES):  # the left foot first
            ahead, lift = step_of((stride - strike) % 1, STANCE, STANCE * STRIDE_M)
            turn = Euler((math.radians(TOES_UP * lift), 0, math.pi))
            foot.rotation_euler, foot.scale = turn, (self.height,) * 3
            to = Vector((-middle.x * self.height, -(UNDER_M * self.height + ahead), middle.z * self.height + LIFT_M * lift))
            foot.location = to - turn.to_matrix() @ (middle * self.height)

    def arms(self, member):
        return ARMS[self.clip]

    def reach(self, m):
        if self.clip in WALKS:
            s = math.cos(math.tau * self.walk.step(m)[0])  # each arm goes with the foot of the other side
            return max(0.0, s), max(0.0, -s)
        if self.clip == 'talk':
            beat = 0.5 + 0.5 * math.sin(math.tau * m.time / 2)
            out = 0.5 + 0.5 * math.sin(math.tau * m.time / 8)
            return beat * 0.8, out * 0.2
        return (0.0,)

    def look_up(self, m):
        return {'pray': 26, 'talk': 4}.get(self.clip, 0)


class Still:
    """A thing that stands at the origin."""

    def __init__(self, kit, what):
        things.in_storybook(kit, what, kit.empty(what), (0, 0, 0))

    def update(self, m):
        pass


def actor_for(who, clip):
    kit = story.Kit(lambda x, y: 0.0)
    if who in THINGS:
        return Still(kit, who)
    if who not in BEASTS:
        return Passer(kit, who, clip)
    prop = {'id': who, 'kind': who, 'placements': [{'at': (0.0, 0.0), 'facing_deg': 180.0, 'pose': {'graze': 'grazing', 'lie': 'lying'}.get(clip, 'standing')}]}
    return story.Flock(kit, prop, (0.0, -5.0)) if who == 'sheep' else story.Beast(kit, prop)


def takes(who, clip):
    """The recording of one person, animal or thing doing one thing."""
    scene, total = plan(CLIPS[clip])
    actor = actor_for(who, clip)
    parts = [Take(o) for o in bpy.data.objects if o.type == 'MESH' and '-strap' not in o.name]  # nobody wears shoes here
    for frame in range(total):
        actor.update(moment(scene, frame))
        bpy.context.view_layer.update()
        graph = bpy.context.evaluated_depsgraph_get()
        for take in parts:
            take.grab(graph)
    return [take for take in parts if np.ptp(take.frames[0], axis=0).max() > 0.002]  # a part that is hidden is very small
