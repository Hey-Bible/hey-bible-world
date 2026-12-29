"""Puts a MetaHuman head on one of our people, and hair on the head. Plain Python, so it is tested without Unreal.

Hair. Epic's beards and brows are combed on one of two heads, a man's and a smaller one. A binding would move them to another head, but on the Mac
Unreal hides hair that is bound or puts it beside the face. Every MetaHuman head has the same points in the same order,
so we can compare the two heads point by point: near the hair, how far must each axis be stretched and shifted?
That leaves 2 to 3 millimetres of error, too little to see.

Movement. The cast is animated in Blender, where <name>.head.json is written: how chest, neck and head have moved since
rest, on the stage, as a quaternion (w first) and a shift in metres with y forward. Unreal has centimetres with y south.
The MetaHuman's root carries our seat of the head and the movement of the chest; its neck and head bones add theirs.

A move is (quaternion, shift, scale), and `after(a, b)` is what comes of doing b first and then a.
"""
import math

ROOT, CHEST, NECK, MIDDLE, HEAD = 'root', 'spine_05', 'neck_01', 'neck_02', 'head'
NAPE = (0.0, -6.0, 152.0)  # the back of the neck, in centimetres; a chest is drawn in towards it, so its front moves most

# The part of the standard head, which is the man's, that each kind of hair grows on, in centimetres: x across, y to the front, z up.
AREAS = {
    'Beards': ((-9, 9), (0, 15), (146.5, 158)),
    'Mustaches': ((-4, 4), (8, 15), (153, 159)),
    'Eyebrows': ((-7, 7), (6, 15), (161, 167)),
    'Hair': ((-11, 11), (-11, 13), (163, 175)),
    'Eyelashes': ((-6, 6), (7, 15), (160, 164)),
}


def line(before, after):
    """The scale and shift that bring one list of numbers closest to another."""
    count = len(before)
    middle, target = sum(before) / count, sum(after) / count
    spread = sum((b - middle) ** 2 for b in before)
    if not spread:
        raise ValueError('all points lie at the same place, so there is no scale to find')
    scale = sum((b - middle) * (a - target) for b, a in zip(before, after)) / spread
    return scale, target - scale * middle


def fit(kind, standard, combed_on, ours):
    """(scale, shift) of a kind of hair, three numbers each, from the head it was combed on to ours. The standard head only
    says which points are near that hair."""
    if not len(standard) == len(combed_on) == len(ours):
        raise ValueError(f'the heads differ: {len(standard)}, {len(combed_on)} and {len(ours)} points')
    area = AREAS[kind]
    near = [i for i, point in enumerate(standard) if all(low < value < high for value, (low, high) in zip(point, area))]
    if not near:
        raise ValueError(f'the standard head has no points where {kind} grow')
    axes = [line([combed_on[i][axis] for i in near], [ours[i][axis] for i in near]) for axis in range(3)]
    return tuple(scale for scale, _ in axes), tuple(shift for _, shift in axes)


# ---- Moves ----

def times(a, b):
    aw, ax, ay, az = a
    bw, bx, by, bz = b
    return (aw * bw - ax * bx - ay * by - az * bz, aw * bx + ax * bw + ay * bz - az * by,
            aw * by - ax * bz + ay * bw + az * bx, aw * bz + ax * by - ay * bx + az * bw)


def back(q):
    return q[0], -q[1], -q[2], -q[3]


def turned(q, point):
    return times(times(q, (0.0, *point)), back(q))[1:]


def moved(move, point):
    q, shift, scale = move
    return tuple(p * scale + s for p, s in zip(turned(q, point), shift))


def after(a, b):
    return times(a[0], b[0]), moved(a, b[1]), a[2] * b[2]


def undone(move):
    q, shift, scale = move
    return back(q), tuple(-v / scale for v in turned(back(q), shift)), 1 / scale


def halfway(a, b):
    """The turn in the middle of two that are not far apart."""
    sign = 1 if sum(x * y for x, y in zip(a, b)) > 0 else -1
    total = [x + sign * y for x, y in zip(a, b)]
    size = math.sqrt(sum(v * v for v in total))
    return tuple(v / size for v in total)


# ---- The head ----

def on_stage(seven):
    """A move as Blender wrote it, in Unreal's units and with its y to the south."""
    w, x, y, z, *shift = seven
    return (w, -x, y, -z), (shift[0] * 100, -shift[1] * 100, shift[2] * 100), 1.0


def seat(theirs, ours, size=1.0):
    """Scales and shifts a MetaHuman head so that its skull fills the one the head cloth was laid on, with the eyes as high.

    theirs: eyes, front and back of the skull in centimetres, y to the front. ours: the same in metres, y to the back.
    size: less than 1 where the head cloth is still too tight.
    """
    scale = size * 100 * (ours['back'] - ours['front']) / (theirs['front'] - theirs['back'])
    middle = -50 * (ours['front'] + ours['back']) - scale * (theirs['front'] + theirs['back']) / 2
    return (1.0, 0.0, 0.0, 0.0), (0.0, middle, 100 * ours['eyes'] - scale * theirs['eyes']), scale


def bones(rest, seated, turns, chest_size=1.0):
    """Where root, neck and head go in one frame, each as seen from its parent bone.

    rest: the MetaHuman's bones at rest, seen from its feet. seated: from seat(). turns: one frame of <name>.head.json.
    chest_size: less than 1 draws in the shoulders and chest that come with the head, where they push through the clothes.
    Neck and head only turn, because a neck does not stretch. The root is shifted so that the head still ends up exactly
    where ours was; what is left of the difference is at the foot of the neck, under the clothes.
    """
    chest, neck, head = (after(on_stage(turns[bone]), seated) for bone in ('spine_03', 'neck_01', 'head'))
    turn = {bone: times(back(chest[0]), move[0]) for bone, move in ((NECK, neck), (HEAD, head))}
    turn[MIDDLE] = halfway(turn[NECK], turn[HEAD])
    q, at, _ = rest[CHEST]
    narrow = q, tuple(n + chest_size * (a - n) for a, n in zip(at, NAPE)), chest_size
    out, seen = {CHEST: after(undone(rest['spine_04']), narrow)}, narrow
    at = rest[NECK][1]  # the foot of the neck stays where it is, whatever the chest does
    for bone, child in ((NECK, MIDDLE), (MIDDLE, HEAD), (HEAD, None)):
        q = times(turn[bone], rest[bone][0])
        out[bone] = after(undone(seen), (q, at, 1.0))
        seen = q, at, 1.0
        if child:
            at = moved(seen, moved(undone(rest[bone]), rest[child][1]))
    wanted, got = moved(head, rest[HEAD][1]), moved(chest, seen[1])
    shift = tuple(c + w - g for c, w, g in zip(chest[1], wanted, got))
    return {ROOT: after((chest[0], shift, chest[2]), rest[ROOT]), **out}


def seen_from(rest_bone, scale, shift):
    """How hair with this fit hangs on a bone: its turn, shift and scale from there."""
    q, at, _ = undone(rest_bone)
    return q, tuple(a + b for a, b in zip(turned(q, shift), at)), scale
