"""How the drawn faces of the storybook people move in a scene: they blink, look, smile, and speak if the text lets them. No bpy.

When and how much comes from face_life.py, which moves the realistic faces too, so both looks tell the same. Here it becomes
what a drawn face can do: its curved eyes go flat for a blink and slide a little to what they look at, and its smile widens. There
is only ever one mouth: to speak, the lower edge of the smile goes down, and the dark part between the lips lies inside it. No
parts are added, so the pictures stay as fast to draw. The crowd opens its mouths in the same way: see face_rows.py.
"""
import math

import numpy as np

from . import geometry as g

HEAD, HEAD_R = (0, 0, 0), (0.15, 0.148, 0.172)  # the middle of a drawn head, and how far it reaches across, ahead and up
ROUND = 12, 8  # the segments and rings of a mouth
HIDDEN = 1e-4  # the scale of a part that is not to be seen; Alembic files keep no other switch

FLAT, SHUT = 0.75, 0.90  # how much of its height a curved eye and an open eye loses in a blink
SLIDES = {'closed': 0.20, 'open': 0.32}  # how far drawn eyes go to the side, of the way that real ones would turn
CLIMB_M = 0.0005  # and how far up for each degree
SMILES = [(-0.042, -0.057), (-0.016, -0.080), (0.016, -0.080), (0.042, -0.057)]  # the smile at its widest: across and up
SMILE, LINE_M = [(-0.028, -0.068), (-0.011, -0.077), (0.011, -0.077), (0.028, -0.068)], 0.0042  # the smile at rest, and half the width of its line
DEEP_M, ENDS_M = 0.030, 0.0285  # how far the middle of the lower lip goes down in a loud syllable, and how far from the middle a mouth ends
DARK_M, LIPS_M = 0.0235, 0.0030  # the dark part between the lips: how far it goes from the middle, and how wide the lips around it are
QUIET, LOUD = 0.065, 0.24  # how far the jaw of face_life.py is open when nothing is said, and in a loud syllable
RAISED_M, HIGHEST_M = 0.022, 0.013  # how far brows go up, and where a headband begins
STARTLED, SEES = 0.35, 0.5  # from how much awe on eyes are open, and from how much praise on those of Simeon
WINK = (0.5, 0.9, 1.0, 1.0, 0.8, 0.4)  # the lids while curved eyes and open ones change places


def stroke(points, radius):
    """A line drawn on the face, through points across and up."""
    return g.tube([(*g.on_ellipsoid(HEAD, HEAD_R, x, z, 0.002), radius) for x, z in points], 8, 4)


def on_face(x, z, lift=0.0):
    """Points of the face at these places across and up, and lifted off it by so much."""
    return np.stack([x, HEAD_R[1] * np.sqrt(1 - (x / HEAD_R[0]) ** 2 - (z / HEAD_R[2]) ** 2) + lift, z], -1)


def smile_at(x):
    """How high the line of the smile is."""
    path = np.array(g.smooth_path([(px, 0, pz, 0) for px, pz in SMILE], 4))
    return np.interp(x, path[:, 0], path[:, 2])


def drop(x):
    return DEEP_M * np.sqrt(np.clip(1 - (x / ENDS_M) ** 2, 0, 1))


def open_smile():
    """The line of the smile when its mouth is wide open: the upper edge stays, and the lower one goes down along the face."""
    out = np.array(stroke(SMILE, LINE_M)[0])
    x, z = out[:, 0], out[:, 2]
    down = np.where(z < smile_at(x) - 0.1 * LINE_M, drop(x), 0)
    out += on_face(x, z - down) - on_face(x, z)
    return out


def dark(opening):
    """The points of the dark part between the lips, for an opening from 0 to 1. Closed, it lies inside the line. It has the faces of the
    round mouth of somebody who is startled, so one can become the other."""
    across, ahead, up = np.array(g.ellipsoid((0, 0, 0), (1, 1, 1), *ROUND)[0]).T
    x = DARK_M * across * (0.5 + 0.5 * opening)
    high = up / np.maximum(np.sqrt(1 - np.minimum(across ** 2, 1)), 1e-3)  # from -1 at the lower lip to 1 at the upper one
    top, low = 0.8 * LINE_M, drop(x) + LINE_M - LIPS_M
    under = opening * (top + (low - top) * (1 - high) / 2) + (1 - opening) * (0.0018 - 0.001 * up)  # a wide smile hangs a little lower
    lift = opening * (0.0075 + 0.005 * ahead) + (1 - opening) * (0.001 + 0.001 * ahead)
    return on_face(x, smile_at(x) - under, lift)


def wide_open(name, who, m):
    """Whether somebody has open eyes. Most smile with curved ones; "my eyes have seen your salvation" (Luke 2:30) needs open ones,
    and so do a boy who listens and those who marvel at him."""
    if name == 'teachers':
        return who in ('jesus', 'mary') or m.amazed > SEES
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
        self.line = part('smile')
        self.smile, self.opens = kit.blend(self.line, stroke(SMILES, LINE_M)), kit.blend(self.line, (open_smile(), None))
        self.closed, self.open = (kit.blend(self.mouth, (dark(opening), None)) for opening in (0, 1))

    def learn(self, does, awake, speaks):
        """Takes what face_life.py says for every frame, whether the eyes are open, and from 0 to 1 whether they speak."""
        self.awake = np.asarray(awake, bool)
        self.lids = closing(does['eyeBlinkL'], self.awake)
        self.side = 42 * (does['eyeLookLeftL'] - does['eyeLookRightL'])
        self.up = 30 * does['eyeLookUpL'] - 40 * does['eyeLookDownL']
        self.smiles = np.clip(does['mouthCornerPullL'] / 0.5, 0, 1)
        self.says = np.clip((does['jawOpen'] - QUIET) / (LOUD - QUIET), 0, 1) * speaks
        self.brows = does['browRaiseInL']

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
        startled, says = m.awe > STARTLED, self.says[k]
        self.smile(self.smiles[k])
        self.opens(says)
        self.line.scale = (HIDDEN if startled else 1.0,) * 3
        self.closed(0.0 if startled else 1 - says)  # a startled mouth is round
        self.open(0.0 if startled else says)
        self.mouth.scale = (1.0,) * 3
