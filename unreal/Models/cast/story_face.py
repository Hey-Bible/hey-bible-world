"""How the drawn faces of the storybook people move in a scene: they blink, look, smile, and speak if the text lets them. No bpy.

When and how much comes from face_life.py, which moves the realistic faces too, so both looks tell the same. Here it becomes
what a drawn face can do: its curved eyes go flat for a blink and slide a little to what they look at, its smile widens, and
under the smile a mouth opens. No parts are added, so the pictures stay as fast to draw.
"""
import math

import numpy as np

from . import geometry as g

HEAD, HEAD_R = (0, 0, 0), (0.15, 0.148, 0.172)  # the middle of a drawn head, and how far it reaches across, ahead and up
HIDDEN = 1e-4  # the scale of a part that is not to be seen; Alembic files keep no other switch

FLAT, SHUT = 0.75, 0.90  # how much of its height a curved eye and an open eye loses in a blink
SLIDES = {'closed': 0.20, 'open': 0.32}  # how far drawn eyes go to the side, of the way that real ones would turn
CLIMB_M = 0.0005  # and how far up for each degree
SMILES = [(-0.042, -0.057), (-0.016, -0.080), (0.016, -0.080), (0.042, -0.057)]  # the smile at its widest: across and up
LIP, MOUTH, MOUTH_M = -0.073, -0.078, 0.019  # the edge under which a mouth opens, the middle of the drawn mouth, and half its height
QUIET, LOUD = 0.065, 0.24  # how far the jaw of face_life.py is open when nothing is said, and in a loud syllable
RAISED_M, HIGHEST_M = 0.022, 0.013  # how far brows go up, and where a headband begins
STARTLED, SEES = 0.35, 0.5  # from how much awe on eyes are open, and from how much praise on those of Simeon
WINK = (0.5, 0.9, 1.0, 1.0, 0.8, 0.4)  # the lids while curved eyes and open ones change places


def wide_open(name, who, m):
    """Whether somebody has open eyes. Most smile with curved ones; "my eyes have seen your salvation" (Luke 2:30) needs open ones."""
    return m.awe > STARTLED or name == 'magi' and who == 'jesus' or name == 'presentation' and who == 'simeon' and m.praise > SEES


def around(middle, across=1.0, tall=1.0, turn_deg=0.0, shift=(0.0, 0.0, 0.0)):
    """Location, turn and scale of a part that grows around its own middle, slides around the head and is shifted. Its points are those of the head."""
    a = math.radians(turn_deg)
    x, y, z = middle[0] * (1 - across), 0.0, middle[2] * (1 - tall)
    at = x * math.cos(a) - y * math.sin(a) + shift[0], x * math.sin(a) + y * math.cos(a) + shift[1], z + shift[2]
    return at, (0.0, 0.0, a), (across, 1.0, tall)


def put(obj, place):
    obj.location, obj.rotation_euler, obj.scale = place


def hide(obj):
    obj.scale = (HIDDEN,) * 3


def closing(lids, awake):
    """The lids of every frame, closed also where the eyes change from curved to open, so that nobody sees it happen."""
    out = np.array(lids, float)
    for k in np.flatnonzero(np.diff(np.asarray(awake, int))) + 1:
        for step, closed in enumerate(WINK):
            at = k - 3 + step
            if 0 <= at < len(out):
                out[at] = max(out[at], closed)
    return out


class Face:
    """The parts of one drawn face, and how each of them is in every frame."""

    def __init__(self, kit, figure, part):
        """`part` finds a part of this person by the end of its name."""
        self.figure = figure
        self.eyes = [(side, part(f'closed{side}'), part(f'open{side}'), part(f'glint{side}'), part(f'brow{side}')) for side in (-1, 1)]
        self.mouth = part('gasp')
        self.smile = kit.blend(part('smile'), g.tube([(*g.on_ellipsoid(HEAD, HEAD_R, x, z, 0.002), 0.0042) for x, z in SMILES], 8, 4))
        self.line = part('smile')

    def learn(self, does, awake, speaks):
        """Takes what face_life.py says for every frame, whether the eyes are open, and from 0 to 1 whether they speak."""
        self.awake = np.asarray(awake, bool)
        self.lids = closing(does['eyeBlinkL'], self.awake)
        self.side = 42 * (does['eyeLookLeftL'] - does['eyeLookRightL'])
        self.up = 30 * does['eyeLookUpL'] - 40 * does['eyeLookDownL']
        self.smiles = np.clip(does['mouthCornerPullL'] / 0.5, 0, 1)
        self.says = np.clip((does['jawOpen'] - QUIET) / (LOUD - QUIET), 0, 1) * speaks
        self.round, self.brows = does['mouthFunnelUL'], does['browRaiseInL']

    def update(self, k, m):
        lid, awake = self.lids[k], self.awake[k]
        for side, closed, opened, glint, brow in self.eyes:
            shift = (0, 0, CLIMB_M * self.up[k])
            brow.location = (0, 0, min(HIGHEST_M, 0.012 * m.awe + RAISED_M * self.brows[k]))
            if not awake:
                put(closed, around((side * 0.06, 0, 0.018), tall=1 - FLAT * lid, turn_deg=SLIDES['closed'] * self.side[k], shift=shift))
                hide(opened), hide(glint)
                continue
            turned = SLIDES['open'] * self.side[k]
            put(opened, around((side * 0.06, 0, 0.018), 1 + 0.35 * lid, 1 - SHUT * lid, turned, shift))
            hide(closed)
            if lid > 0.3:
                hide(glint)
            else:
                put(glint, around((0, 0, 0), turn_deg=turned, shift=shift))
        startled = m.awe > STARTLED
        self.smile(self.smiles[k])
        self.line.scale = (HIDDEN if startled else 1.0,) * 3
        if startled:
            put(self.mouth, around((0, 0, MOUTH)))
            return
        says = self.says[k]
        if says < 0.08:
            hide(self.mouth)
            return
        drop = MOUTH_M * says - (LIP - MOUTH)  # its upper edge stays at the lip
        put(self.mouth, around((0, 0, MOUTH), 1.5 - 1.2 * self.round[k], says, shift=(0, -0.35 * drop, -drop)))
