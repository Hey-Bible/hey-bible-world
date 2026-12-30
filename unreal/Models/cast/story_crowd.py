"""The storybook people of a crowd."""
import math

import bpy
import numpy as np

from . import story
from .crowd import CLIPS, STRIDE_M, OnTheSpot, plan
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


ARMS = {'walk': shapes(HANGING, *SWINGING), 'listen': shapes(FOLDED, FOLDED), 'talk': shapes(telling(0, 0), telling(0.10, 0.03), telling(-0.05, 0.05)), 'pray': shapes(LIFTED, LIFTED)}


def tuck(band):
    """Draws the back of a headband in, away from the head cloth over it. With few faces the two would cross."""
    for v in band.vertices:
        behind = min(1.0, max(0.0, (0.03 - v.co.y) / 0.08))
        v.co.x *= 1 - 0.07 * behind
        v.co.y *= 1 - 0.07 * behind


class Passer(story.Figure):
    def __init__(self, kit, who, clip):
        self.clip = clip
        super().__init__(kit, {'id': who, 'look': f'crowd-{who}', 'at': (0.0, 0.0), 'facing_deg': 180.0}, (0.0, -5.0))
        self.walk = OnTheSpot(STRIDE_M, clip == 'walk')
        self.phase = 0.0
        band = bpy.data.objects.get(f'{who}-band')
        if band:
            tuck(band.data)

    def arms(self, member):
        return ARMS[self.clip]

    def reach(self, m):
        if self.clip == 'walk':
            s = math.sin(math.tau * self.walk.step(m)[0])
            return max(0.0, s), max(0.0, -s)
        if self.clip == 'talk':
            beat = 0.5 + 0.5 * math.sin(math.tau * m.time / 2)
            out = 0.5 + 0.5 * math.sin(math.tau * m.time / 8)
            return beat * 0.8, out * 0.2
        return (0.0,)

    def look_up(self, m):
        return {'pray': 26, 'talk': 4}.get(self.clip, 0)


def takes(who, clip):
    """The recording of one person doing one thing."""
    scene, total = plan(CLIPS[clip])
    actor = Passer(story.Kit(lambda x, y: 0.0), who, clip)
    parts = [Take(o) for o in bpy.data.objects if o.type == 'MESH' and '-strap' not in o.name]  # nobody wears shoes here
    for frame in range(total):
        actor.update(moment(scene, frame))
        bpy.context.view_layer.update()
        graph = bpy.context.evaluated_depsgraph_get()
        for take in parts:
            take.grab(graph)
    return [take for take in parts if np.ptp(take.frames[0], axis=0).max() > 0.002]  # a part that is hidden is very small
