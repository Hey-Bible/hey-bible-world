"""How the faces of a crowd move: what goes into the picture of a recording after its last frame. No bpy.

There are four things that a face can do, and each has as many rows as one frame has: how far every point goes when the face does
it fully. unreal/Scripts/shaders/crowd_moves.hlsl adds them up. A model faces -y here, with z up, in metres.
"""
import numpy as np

from .looped import WIDE

DOES = ('blink', 'speak', 'smile', 'gaze')  # gaze is for one radian to the side, against the clock seen from above
# MakeHuman's face shapes for each, and how much of them.
SHAPES = {
    'blink': {'eye-left-closure': 1.0, 'eye-right-closure': 1.0},
    'speak': {'mouth-open': 0.42},
    'smile': {'mouth-corner-puller': 0.55, 'eye-left-slit': 0.2, 'eye-right-slit': 0.2, 'eyebrows-left-up': 0.2, 'eyebrows-right-up': 0.2},
}
EYES_M = 0.19  # from the outer end of one drawn eye to that of the other, on somebody of usual size
SUNK_M, SHUT = 0.015, 0.3  # a drawn mouth waits this deep in the face, and this much of its height is left
FLAT, RAISED_M, WIDER, SLIDES = 0.75, 0.008, 0.16, 0.22  # drawn eyes that blink, brows that go up, a smile that widens, and eyes that slide


def fitted(here, there):
    """The turn and the shift that lay the points `here` on the points `there`, and how far the worst of them is off."""
    a, b = here - here.mean(0), there - there.mean(0)
    u, _, v = np.linalg.svd(a.T @ b)
    turn = (u * (1, 1, np.sign(np.linalg.det(u @ v)))) @ v
    shift = there.mean(0) - here.mean(0) @ turn
    return turn, shift, np.linalg.norm(here @ turn + shift - there, axis=1).max()


def about(points, middle):
    """How far points go for one radian around an upright axis."""
    off = points - middle
    return np.stack([-off[:, 1], off[:, 0], np.zeros(len(off))], -1)


def gaze(eyes):
    """Two eyeballs that turn, each around its own middle."""
    out, east = np.zeros_like(eyes), eyes[:, 0] > (eyes[:, 0].min() + eyes[:, 0].max()) / 2
    for one in (east, ~east):
        out[one] = about(eyes[one], (eyes[one].min(0) + eyes[one].max(0)) / 2)
    return out


def drawn(parts, hair):
    """The four moves of a storybook face, by surface. `parts` has the points of a person. In ink are the eyes and, further down, the mouth.
    `hair` names the surface of the brows: what is hair on one person is the headband of another."""
    ink = parts['ink']
    eye = ink[:, 2] > ink[:, 2].max() - 0.05
    eyes, mouth = ink[eye], ink[~eye]
    tall = np.ptp(eyes[:, 0]) / EYES_M  # a child is drawn smaller
    high, front = (eyes[:, 2].min() + eyes[:, 2].max()) / 2, eyes[:, 1].min()
    out = {name: np.zeros((len(DOES), len(points), 3)) for name, points in parts.items()}
    out['ink'][0, eye, 2] = FLAT * (high - eyes[:, 2])
    out['ink'][3, eye] = SLIDES * about(eyes, np.array((eyes[:, 0].mean(), front + 0.15 * tall, 0)))
    out['ink'][1, ~eye, 1] = -SUNK_M * tall
    out['ink'][1, ~eye, 2] = (1 / SHUT - 1) * (mouth[:, 2] - mouth[:, 2].mean())
    points = parts[hair]
    up = points[:, 2] - high
    brow = (up > 0.025 * tall) & (up < 0.075 * tall) & (points[:, 1] < front + 0.03 * tall) & (abs(abs(points[:, 0]) - 0.06 * tall) < 0.045 * tall)
    out[hair][2, brow, 2] = RAISED_M * tall
    line = parts.get('terracotta-deep')
    if line is not None:
        middle = line.mean(0)
        out['terracotta-deep'][2] = np.stack([WIDER * (line[:, 0] - middle[0]), np.zeros(len(line)), 0.16 * abs(line[:, 0] - middle[0])], -1)
    return out


def with_rows(picture, frames, rows, numbers, moves):
    """The picture of a recording with the rows of its face at the end, in place of any that it had. `numbers` says where each point is in its
    row and in which row, and `moves` how far it goes: four x points x 3."""
    own = picture[:2 * frames * rows]
    if len(own) != 2 * frames * rows:
        raise ValueError(f'{frames} frames of {rows} rows need {2 * frames * rows} rows, not {len(own)}')
    more = np.zeros((len(DOES), rows, WIDE, 3), np.float32)
    across, down = numbers.astype(int).T
    more[:, down, across] = moves * (1, -1, 1)  # Unreal has y to the south
    return np.concatenate([own, more.reshape(-1, WIDE, 3)])
