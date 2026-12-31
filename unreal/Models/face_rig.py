"""What each expression does to the bones of a MetaHuman face, read from the standard face that comes with Unreal. Needs numpy.

Epic's servers would make such a rig for every single face, after a sign-in. We use the standard one instead: all heads share its
bones, and their rest turns are the same. How far a lid or a jaw goes differs a little from face to face; we leave that out.

A DNA file holds big-endian numbers, and every list starts with its length. The order is the one in DNA.h of the RigLogic plugin.
"""
import os
import struct

import numpy as np

ENGINE = os.environ.get('UNREAL_ENGINE', '/Users/Shared/Epic Games/UE_5.9')
DNA = os.path.join(ENGINE, 'Engine/Plugins/MetaHuman/MetaHumanCoreTechLib/Content/ArchetypeDNA/SKM_Face.dna')
PARTS = 9  # numbers for each bone: shift, turn and scale
SMALL_CM, SMALL_DEG = 0.0005, 0.01


class Reader:
    def __init__(self, raw, at=0):
        self.raw, self.at = raw, at

    def number(self, kind='H'):
        value = struct.unpack_from('>' + kind, self.raw, self.at)[0]
        self.at += struct.calcsize(kind)
        return value

    def list(self, kind='H'):
        count = self.number('I')
        values = np.frombuffer(self.raw, '>u2' if kind == 'H' else '>f4', count, self.at)
        self.at += values.nbytes
        return values.astype(int if kind == 'H' else float)

    def text(self):
        size = self.number('I')
        self.at += size
        return self.raw[self.at - size:self.at].decode()

    def texts(self):
        return [self.text() for _ in range(self.number('I'))]

    def levels(self):
        """Which things belong to which level of detail: not needed here."""
        self.list()
        for _ in range(self.number('I')):
            self.list()


def sections(raw):
    if raw[:3] != b'DNA' or struct.unpack_from('>HH', raw, 3) != (2, 5):
        raise RuntimeError(f'This is no DNA file of version 2.5: {raw[:8]}')
    return {name.decode(): at for name, _, at, _ in struct.iter_unpack('>4sIII', raw[11:11 + 16 * struct.unpack_from('>I', raw, 7)[0]])}


class Rig:
    """The bones, the controls, and how much of which control moves which bone."""

    def __init__(self, path=DNA):
        with open(path, 'rb') as f:
            raw = f.read()
        at = sections(raw)
        r = Reader(raw, at['defn'])
        for _ in range(4):
            r.levels()
        r.texts()
        self.controls = [name.removeprefix('CTRL_expressions.') for name in r.texts()]
        self.bones = r.texts()
        r = Reader(raw, at['bhvr'])
        self.corrections = r.number()
        for kind in 'HHffff':
            r.list(kind)  # what the sliders of an animator do to the controls: we set the controls ourselves
        self.mixed, self.of, self.share = r.list(), r.list(), r.list('f')
        rows, columns = r.number(), r.number()
        if rows != len(self.bones) * PARTS or columns < len(self.controls) + self.corrections:  # a few more follow the neck: we leave them at 0
            raise RuntimeError(f'The rig has {rows} rows and {columns} columns, for {len(self.bones)} bones and {len(self.controls)} controls')
        columns = len(self.controls) + self.corrections
        self.matrix = np.zeros((rows, columns), np.float32)
        for _ in range(r.number('I')):
            r.list()
            ins, outs, values = r.list(), r.list(), r.list('f')
            r.list()
            ours = ins < columns
            self.matrix[np.ix_(outs, ins[ours])] = values.reshape(len(outs), len(ins))[:, ours]

    def inputs(self, frames):
        """The controls of every frame (name -> a number for each frame) as a table, with the corrections for controls that work together."""
        count = max(len(line) for line in frames.values())
        table = np.zeros((count, self.matrix.shape[1]), np.float32)
        for name, line in frames.items():
            table[:, self.controls.index(name)] = np.clip(line, 0, 1)
        plain, first = len(self.controls), {}
        for row, column, share in zip(self.mixed, self.of, self.share):
            part = table[:, column] * share if column < table.shape[1] else np.zeros(count, np.float32)  # beyond the table are turns of the neck
            first[row] = first[row] * part if row in first else part
        for row, line in first.items():
            if row >= plain:
                table[:, row] = np.clip(line, 0, 1)
        return table

    def moves(self, frames):
        """How the bones move: their names, and frames x bones x 9 (cm, degrees, scale) in the terms of the DNA file."""
        out = (self.inputs(frames) @ self.matrix.T).reshape(-1, len(self.bones), PARTS)
        size = np.abs(out).max(0)
        busy = (size[:, :3].max(1) > SMALL_CM) | (size[:, 3:6].max(1) > SMALL_DEG) | (size[:, 6:].max(1) > 0.001)
        return [name for name, moves in zip(self.bones, busy) if moves], out[:, busy]


def times(a, b):
    aw, ax, ay, az = np.moveaxis(a, -1, 0)
    bw, bx, by, bz = np.moveaxis(b, -1, 0)
    return np.stack([aw * bw - ax * bx - ay * by - az * bz, aw * bx + ax * bw + ay * bz - az * by,
                     aw * by - ax * bz + ay * bw + az * bx, aw * bz + ax * by - ay * bx + az * bw], -1)


def in_unreal(moves):
    """Shift (cm), turn (quaternion, w first) and growth of each bone as Unreal wants them, on top of its rest: y goes the other way, and the
    turn is about x, then y, then z. With this, the rest of the standard face is the same as in Unreal, to the last digit."""
    shift = moves[..., :3] * (1, -1, 1)
    half = np.radians(moves[..., 3:6] * (-1, 1, -1)) / 2
    turn = np.zeros((*moves.shape[:-1], 4))
    turn[..., 0] = 1
    for axis in (2, 1, 0):
        one = np.zeros_like(turn)
        one[..., 0], one[..., 1 + axis] = np.cos(half[..., axis]), np.sin(half[..., axis])
        turn = times(turn, one)
    return np.concatenate([shift, turn, moves[..., 6:9]], -1)
