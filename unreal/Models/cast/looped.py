"""Turns a recording of somebody into a short loop that a graphics card can play for many people at once. No bpy.

A loop is a picture with a row of points for every frame. The mesh carries the number of each point, and the material moves
it (see unreal/Scripts/crowd.py). All copies of one person share one mesh and one picture, however many they are.
"""
import struct

import numpy as np

WIDE = 1024  # points in a row of the picture. Whole numbers up to 2048 are exact in the half floats of a mesh


def closed(frames, long, blend):
    """`long` frames that go round without a jump: the last `blend` of them fade into what came before the first.
    `frames` holds `blend` more than that."""
    a = np.asarray(frames, np.float32)
    if len(a) < long + blend or blend > long:
        raise ValueError(f'A loop of {long} frames that fades over {blend} needs {long + blend} of them, not {len(a)}')
    out = a[blend:blend + long].copy()
    share = (np.arange(1, blend + 1) / blend).reshape(-1, *[1] * (a.ndim - 1))
    out[long - blend:] = a[long:long + blend] * (1 - share) + a[:blend] * share
    return out


def normals(at, faces):
    """Which way each point faces, over all frames: frames x points x 3."""
    out = np.zeros_like(at)
    a, b, c = (at[:, faces[:, k]] for k in range(3))
    face = np.cross(b - a, c - a)
    for k in range(3):
        for axis in range(3):
            for f in range(len(at)):
                out[f, :, axis] += np.bincount(faces[:, k], face[f, :, axis], at.shape[1])
    return out / np.maximum(np.linalg.norm(out, axis=2, keepdims=True), 1e-9)


def rows_for(points):
    return -(-points // WIDE)


def picture(at, faces):
    """The rest shape, and the picture: for every frame some rows with how far each point is from rest, and then some with
    where it faces."""
    rest = at.mean(0)
    rows = rows_for(at.shape[1])
    out = np.zeros((len(at), 2, rows * WIDE, 3), np.float32)
    out[:, 0, :at.shape[1]] = at - rest
    out[:, 1, :at.shape[1]] = normals(at, faces)
    return rest, out.reshape(len(at) * 2 * rows, WIDE, 3)


def numbers(points):
    """Where each point is in its row, and in which row: for the second set of picture coordinates."""
    k = np.arange(points)
    return np.stack([k % WIDE, k // WIDE], -1).astype(np.float32)


def write_exr(path, rgb):
    """A picture of half floats, not packed. Row 0 is the top."""
    high, wide = rgb.shape[:2]

    def entry(name, kind, value):
        return name.encode() + b'\0' + kind.encode() + b'\0' + struct.pack('<i', len(value)) + value
    channels = b''.join(c + b'\0' + struct.pack('<iBxxxii', 1, 0, 1, 1) for c in (b'B', b'G', b'R')) + b'\0'
    box = struct.pack('<4i', 0, 0, wide - 1, high - 1)
    head = struct.pack('<ii', 20000630, 2) + entry('channels', 'chlist', channels) + entry('compression', 'compression', b'\0')
    head += entry('dataWindow', 'box2i', box) + entry('displayWindow', 'box2i', box) + entry('lineOrder', 'lineOrder', b'\0')
    head += entry('pixelAspectRatio', 'float', struct.pack('<f', 1)) + entry('screenWindowCenter', 'v2f', struct.pack('<2f', 0, 0))
    head += entry('screenWindowWidth', 'float', struct.pack('<f', 1)) + b'\0'
    size = wide * 6
    lines = np.asarray(rgb)[..., ::-1].transpose(0, 2, 1).astype('<f2')
    first = len(head) + 8 * high
    with open(path, 'wb') as f:
        f.write(head + b''.join(struct.pack('<Q', first + k * (8 + size)) for k in range(high)))
        for k in range(high):
            f.write(struct.pack('<ii', k, size) + lines[k].tobytes())


def read_exr(path):
    """A picture that write_exr made."""
    with open(path, 'rb') as f:
        data = f.read()
    at, wide, high = 8, 0, 0
    while data[at]:
        name, kind = data[at:at + 80].split(b"\0", 2)[:2]
        at += len(name) + len(kind) + 2
        size = struct.unpack_from('<i', data, at)[0]
        if name == b'dataWindow':
            wide, high = (n + 1 for n in struct.unpack_from('<4i', data, at + 4)[2:])
        at += 4 + size
    lines = np.frombuffer(data, np.dtype([('head', '<i4', 2), ('line', '<f2', (3, wide))]), high, at + 1 + 8 * high)
    return lines['line'].transpose(0, 2, 1)[..., ::-1].astype(np.float32)
