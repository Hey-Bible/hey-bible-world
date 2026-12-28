"""Poses a MakeHuman skeleton by saying where hands, feet and head go. Works on plain matrices, bone by bone.

The figure stands at the origin and faces -y; its left is +x.
"""
import math

from mathutils import Matrix, Quaternion, Vector

FINGERS = ('index', 'middle', 'ring', 'pinky')


def basis_of(y, z):
    """The rotation whose y and z axes are the given directions, at right angles."""
    return Matrix((y.cross(z), y, z)).transposed()


class Skeleton:
    """Rotations are given in the space of the figure and carry on down to the children."""

    def __init__(self, rig):
        self.rig = rig
        self.rest = {b.name: b.matrix_local.copy() for b in rig.data.bones}
        self.up = {b.name: b.parent.name if b.parent else None for b in rig.data.bones}
        self.order = sorted((b.name for b in rig.data.bones), key=self.depth)
        self.palm = {}
        for s in 'lr':
            a, b = self.way(f'middle_01_{s}'), self.way(f'middle_03_{s}')
            self.palm[s] = (b - a * b.dot(a)).normalized()
        self.clear()

    def depth(self, name):
        return 0 if self.up[name] is None else 1 + self.depth(self.up[name])

    def way(self, name):
        """The direction of a bone at rest."""
        return (self.rest[name].to_3x3() @ Vector((0, 1, 0))).normalized()

    def clear(self):
        self.pose, self.shift = {n: Quaternion() for n in self.order}, Vector((0, 0, 0))

    def carried(self, name, done=None):
        """Where a bone is before its own rotation."""
        up = self.up[name]
        if up is None:
            return self.rest[name].copy()
        parent = done[up] if done else self.solve(up)
        out = parent @ self.rest[up].inverted() @ self.rest[name]
        return Matrix.Translation(self.shift) @ out if name == 'pelvis' else out

    def turned(self, name, carried):
        return Matrix.Translation(carried.to_translation()) @ (self.pose[name].to_matrix() @ carried.to_3x3()).to_4x4()

    def solve(self, name):
        """The matrix of a bone in the pose so far."""
        return self.turned(name, self.carried(name))

    def head(self, name):
        return self.solve(name).to_translation()

    def turn(self, name, axis, degrees):
        self.pose[name] = Quaternion(axis, math.radians(degrees)) @ self.pose[name]

    def aim(self, name, to, child=None):
        """Turns a bone so that it (or the line to its child) points along `to`."""
        now = self.solve(name).to_3x3() @ Vector((0, 1, 0))
        if child:
            now = self.head(child) - self.head(name)
        self.pose[name] = now.normalized().rotation_difference(Vector(to).normalized()) @ self.pose[name]

    def limb(self, upper, lower, end, target, pole):
        """Bends a two-bone limb so that its end reaches the target, with the joint out towards the pole."""
        root = self.head(upper)
        a = (self.rest[lower].to_translation() - self.rest[upper].to_translation()).length
        b = (self.rest[end].to_translation() - self.rest[lower].to_translation()).length
        line = Vector(target) - root
        d = min(line.length, (a + b) * 0.995)
        line.normalize()
        out = Vector(pole) - line * Vector(pole).dot(line)
        out.normalize()
        along = (a * a - b * b + d * d) / (2 * d)
        joint = root + line * along + out * math.sqrt(max(a * a - along * along, 0))
        self.aim(upper, joint - root, lower)
        self.aim(lower, root + line * d - self.head(lower), end)

    def hand(self, side, fingers, palm):
        """Points the fingers one way and the palm another."""
        name = f'hand_{side}'
        along0 = (self.rest[f'middle_01_{side}'].to_translation() - self.rest[name].to_translation()).normalized()
        out0 = self.palm[side]
        out0 = (out0 - along0 * out0.dot(along0)).normalized()
        along1 = Vector(fingers).normalized()
        out1 = Vector(palm)
        out1 = (out1 - along1 * out1.dot(along1)).normalized()
        spin = (basis_of(along1, out1) @ basis_of(along0, out0).transposed()).to_quaternion()
        carried = (self.carried(name).to_3x3() @ self.rest[name].to_3x3().inverted()).to_quaternion()
        self.pose[name] = spin @ carried.inverted()

    def curl(self, side, degrees, thumb=0.0):
        """Closes the fingers towards the palm."""
        turned = self.solve(f'hand_{side}').to_3x3() @ self.rest[f'hand_{side}'].to_3x3().inverted()
        palm = turned @ self.palm[side]
        for finger in FINGERS:
            axis = (turned @ self.way(f'{finger}_01_{side}')).cross(palm).normalized()
            for k in (1, 2, 3):
                self.turn(f'{finger}_0{k}_{side}', axis, degrees)
        if not thumb:
            return
        across = turned @ (self.rest[f'pinky_01_{side}'].to_translation() - self.rest[f'index_01_{side}'].to_translation()).normalized()
        axis = (turned @ self.way(f'thumb_01_{side}')).cross(across).normalized()
        for k, share in ((1, 0.4), (2, 1.0), (3, 1.0)):
            self.turn(f'thumb_0{k}_{side}', axis, thumb * share)

    def key(self, frame):
        """Writes the pose as keys on the armature."""
        done = {}
        for name in self.order:
            carried = self.carried(name, done)
            done[name] = self.turned(name, carried)
            bone = self.rig.pose.bones[name]
            up = self.up[name]
            free = self.rest[name] if up is None else done[up] @ self.rest[up].inverted() @ self.rest[name]
            basis = free.inverted() @ done[name]
            bone.rotation_mode = 'QUATERNION'
            turn = basis.to_quaternion()
            if turn.dot(bone.rotation_quaternion) < 0:
                turn.negate()
            bone.rotation_quaternion = turn
            bone.keyframe_insert('rotation_quaternion', frame=frame)
            if name == 'pelvis':
                bone.location = basis.to_translation()
                bone.keyframe_insert('location', frame=frame)
