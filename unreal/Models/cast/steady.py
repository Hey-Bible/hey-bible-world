"""Takes the shaking out of simulated cloth. No bpy.

The simulation never comes to rest: where cloth lies on cloth, its points jump to and fro by millimetres, at every
frame. Wool does not do that. How far each point is from where the bones alone would carry it is evened out over
time, and then put back on the bones, so that arms and legs move as before and the cloth follows them calmly.
"""
import numpy as np

QUICK, SLOW = 3.0, 12.0  # frames over which cloth is evened out where the body moves, and where it is still
MOVING_M = 0.006  # what the body moves in a frame when it counts as moving
HOLD = 4  # frames that a lift begins early and stays on
MORE = 2.5  # how much an evened lift may be made stronger again
STILL_M = 0.0008  # somebody stands still when the bones carry a garment less than this in a frame


def evened(a, width):
    """A weighted mean over the frames around each frame. The first and the last frame are held."""
    reach = int(np.ceil(3 * width))
    share = np.exp(-0.5 * (np.arange(-reach, reach + 1) / width) ** 2)
    share /= share.sum()
    long = np.concatenate([np.repeat(a[:1], reach, 0), a, np.repeat(a[-1:], reach, 0)])
    out = np.zeros_like(a)
    for k, part in enumerate(share):
        out += np.float32(part) * long[k:k + len(a)]
    return out


def without_jumps(a):
    """The middle one of five frames, so that a jump of a frame or two leaves no trace."""
    long = np.concatenate([np.repeat(a[:1], 2, 0), a, np.repeat(a[-1:], 2, 0)])
    return np.median(np.stack([long[k:k + len(a)] for k in range(5)]), axis=0).astype(a.dtype)


def steadied(cloth, bones):
    """The points of the cloth at every frame, without the shaking. `bones` is the same cloth, carried by the bones alone."""
    off = without_jumps(cloth - bones)
    pace = np.linalg.norm(np.diff(bones, axis=0, prepend=bones[:1]), axis=2)[..., None]
    moving = evened(np.clip(pace / MOVING_M, 0, 1), SLOW / 2)
    return bones + moving * evened(off, QUICK) + (1 - moving) * evened(off, SLOW)


def unrest(cloth, bones):
    """How far, in metres, the points of a garment turn off their path from frame to frame, on average, while its wearer
    stands still. Cloth that hangs calmly comes close to zero. None when the wearer never stands still. `bones` is the same
    cloth, carried by the bones alone: it tells who stands still, as cloth that shakes all over would seem to walk."""
    step = np.diff(cloth, axis=0)
    still = np.median(np.linalg.norm(np.diff(bones, axis=0), axis=2), axis=1) < STILL_M
    both = still[1:] & still[:-1]
    if not both.any():
        return None
    return float(np.linalg.norm(np.diff(step, axis=0)[both], axis=2).mean())


def eased(lift):
    """How far each point is lifted off the cloth below it. It comes and goes softly."""
    asked = np.linalg.norm(lift, axis=2)
    used = np.flatnonzero(asked.max(0) > 0)
    if not len(used):
        return lift
    asked, some = asked[:, used], lift[:, used]
    long = np.concatenate([np.repeat(asked[:1], HOLD, 0), asked, np.repeat(asked[-1:], HOLD, 0)])
    most = np.max(np.stack([long[k:k + len(asked)] for k in range(2 * HOLD + 1)]), axis=0)
    way, wanted = evened(some, QUICK), evened(most, HOLD / 2)
    more = wanted / np.maximum(np.linalg.norm(way, axis=2), 1e-9)
    out = lift.copy()
    out[:, used] = way * np.clip(more, 0, MORE)[..., None]  # no more than that: where lifts go to and fro, none is right
    return out


def edges(loops, sizes):
    """Every edge of a mesh from both sides, as pairs of points, out of the corners of its faces."""
    ends = np.cumsum(sizes)
    after = np.arange(1, len(loops) + 1)
    after[ends - 1] = ends - sizes
    a, b = loops, loops[after]
    return np.concatenate([a, b]), np.concatenate([b, a])


def outward(at, loops, sizes):
    """Which way each point of a garment faces: away from the body that stands at the middle."""
    ends = np.cumsum(sizes)
    start = ends - sizes
    corners = at[loops]
    face = np.cross(corners[start + 1] - corners[start], corners[ends - 1] - corners[start])
    out = np.zeros_like(at)
    np.add.at(out, loops, np.repeat(face, sizes, axis=0))
    out /= np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-12)
    aside = at[:, :2] - at[:, :2].mean(0)
    return out if (out[:, :2] * aside).sum() >= 0 else -out


def in_patches(lift, pairs, rounds=2):
    """Shares each lift with the points around it, so that no single point is torn out of the cloth."""
    a, b = pairs
    count = np.bincount(a, minlength=len(lift))[:, None] + 1
    for _ in range(rounds):
        total = lift.copy()
        np.add.at(total, a, lift[b])
        lift = total / count
    return lift


def rims(loops, sizes):
    """The points on the open edges of a cloth, such as cuffs and hems, each with the two beside it on that edge."""
    a, b = (half[:len(loops)] for half in edges(loops, sizes))
    low, high = np.minimum(a, b).astype(np.int64), np.maximum(a, b).astype(np.int64)
    _, first, count = np.unique(low << 32 | high, return_index=True, return_counts=True)
    open_edges = first[count == 1]
    one = np.concatenate([a[open_edges], b[open_edges]])
    other = np.concatenate([b[open_edges], a[open_edges]])
    order = np.argsort(one, kind='stable')
    points, start, count = np.unique(one[order], return_index=True, return_counts=True)
    plain = count == 2  # where two holes touch, a point has four
    return points[plain], other[order][start[plain]], other[order][start[plain] + 1]


def even_rims(frames, loops, sizes, rounds=8):
    """Takes the teeth out of the open edges of a cloth at every frame. It is cut even, but when it hangs, its edge comes to
    follow its squares in steps of some millimetres, and looks torn from close by."""
    rim, left, right = rims(loops, sizes)
    for _ in range(rounds):
        frames[:, rim] = frames[:, rim] * 0.5 + (frames[:, left] + frames[:, right]) * 0.25
    return frames
