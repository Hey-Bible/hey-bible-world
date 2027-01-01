"""Wool clothes: cut around a standing figure, then left to hang by Blender's cloth simulation."""
import math

import bmesh
import bpy
import numpy as np
from mathutils import Vector, kdtree

from . import geometry as g
from .sleeves import along, in_sleeves

TILE_M = 0.25  # one repeat of the weave


def mesh_object(name, mesh, material=None):
    data = bpy.data.meshes.new(name)
    data.from_pydata(mesh[0], [], mesh[1])
    obj = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(obj)
    if material:
        data.materials.append(material)
    data.polygons.foreach_set('use_smooth', [True] * len(data.polygons))
    return obj


def apply(obj, modifier):
    with bpy.context.temp_override(object=obj, active_object=obj, selected_objects=[obj]):
        bpy.ops.object.modifier_apply(modifier=modifier.name)


def melt(name, solids, voxel, smooth, material):
    """One skin around several overlapping solids, in even squares."""
    obj = mesh_object(name, g.merge(*solids), material)
    mod = obj.modifiers.new('remesh', 'REMESH')
    mod.mode, mod.voxel_size = 'VOXEL', voxel
    apply(obj, mod)
    mod = obj.modifiers.new('smooth', 'SMOOTH')
    mod.iterations, mod.factor = smooth, 0.5
    apply(obj, mod)
    obj.data.polygons.foreach_set('use_smooth', [True] * len(obj.data.polygons))
    return obj


def points(obj):
    at = np.empty(len(obj.data.vertices) * 3)
    obj.data.vertices.foreach_get('co', at)
    return at.reshape(-1, 3)


def cut(obj, gone):
    """Deletes the points marked in `gone`."""
    data, at = obj.data, points(obj)
    faces = [list(p.vertices) for p in data.polygons if not any(gone[i] for i in p.vertices)]
    used = np.zeros(len(at), bool)
    used[[i for f in faces for i in f]] = True
    index = np.cumsum(used) - 1
    at = even_edges(at, faces)
    new = bpy.data.meshes.new(data.name)
    new.from_pydata(at[used].tolist(), [], [[int(index[i]) for i in f] for f in faces])
    for m in data.materials:
        new.materials.append(m)
    new.polygons.foreach_set('use_smooth', [True] * len(faces))
    obj.data = new


def even_edges(at, faces, rounds=30):
    """Takes the steps out of a cut edge."""
    seen = {}
    for f in faces:
        for a, b in zip(f, f[1:] + f[:1]):
            seen[min(a, b), max(a, b)] = seen.get((min(a, b), max(a, b)), 0) + 1
    beside = {}
    for (a, b), count in seen.items():
        if count == 1:
            beside.setdefault(a, []).append(b)
            beside.setdefault(b, []).append(a)
    rim = [i for i in beside if len(beside[i]) == 2]
    left, right = (np.array([beside[i][k] for i in rim]) for k in (0, 1))
    at = at.copy()
    for _ in range(rounds):
        at[rim] = at[rim] * 0.5 + (at[left] + at[right]) * 0.25
    return at


def flat_uv(obj, tile=TILE_M):
    """Lays the weave on from the front, the side or above, in true size."""
    data, at = obj.data, points(obj)
    layer = data.uv_layers.new(name='UVMap')
    n = np.empty(len(data.polygons) * 3)
    data.polygons.foreach_get('normal', n)
    side = np.abs(n.reshape(-1, 3)).argmax(1)
    axes = np.array([(1, 2), (0, 2), (0, 1)])
    loops, sizes = np.empty(len(data.loops), np.int32), np.empty(len(data.polygons), np.int32)
    data.loops.foreach_get('vertex_index', loops)
    data.polygons.foreach_get('loop_total', sizes)
    pick = axes[np.repeat(side, sizes)]
    uv = np.stack([at[loops, pick[:, 0]], at[loops, pick[:, 1]]], -1) / tile
    layer.uv.foreach_set('vector', uv.astype(np.float32).ravel())


def trim(obj, material, bands):
    """Weaves bands of another colour into the cloth, each from one height to another, while it still hangs at rest."""
    obj.data.materials.append(material)
    for face in obj.data.polygons:
        if any(low <= face.center.z < high for low, high in bands):
            face.material_index = len(obj.data.materials) - 1


def share_weights(obj, body, names):
    """Gives every point the bone weights of the nearest points of the body."""
    known = {body.vertex_groups[n].index: n for n in names if n in body.vertex_groups}
    tree, weights = kdtree.KDTree(len(body.data.vertices)), {}
    for v in body.data.vertices:
        own = {known[e.group]: e.weight for e in v.groups if e.group in known and e.weight > 0.01}
        if own:
            weights[v.index] = own
            tree.insert(v.co, v.index)
    tree.balance()
    groups = {}
    for v in obj.data.vertices:
        mix = {}
        for _, i, d in tree.find_n(v.co, 5):
            for n, w in weights[i].items():
                mix[n] = mix.get(n, 0) + w / (d + 0.01)
        total = sum(mix.values())
        for n, w in mix.items():
            if n not in groups:
                groups[n] = obj.vertex_groups.new(name=n)
            groups[n].add([v.index], w / total, 'REPLACE')


def group(obj, name, values):
    made = obj.vertex_groups.new(name=name)
    for i in np.flatnonzero(values > 0.001):
        made.add([int(i)], float(min(values[i], 1.0)), 'REPLACE')


def hang(obj, pin, frames, rests_on, mass=0.35, stiff=18.0, bend=2.5, gap=0.006, own=False, quality=5, friction=6.0):
    """Turns the mesh into cloth, held by the group `pin`, that touches only the objects in `rests_on`."""
    touch = bpy.data.collections.new(f'{obj.name}-touch')
    for other in rests_on:
        touch.objects.link(other)
    mod = obj.modifiers.new('Cloth', 'CLOTH')
    s, c = mod.settings, mod.collision_settings
    s.quality, s.mass, s.air_damping = quality, mass, 4.0
    s.tension_stiffness = s.compression_stiffness = stiff
    s.shear_stiffness, s.bending_stiffness = stiff * 0.35, bend
    s.tension_damping = s.compression_damping = s.shear_damping = 20.0
    s.bending_damping = 5.0
    s.vertex_group_mass, s.pin_stiffness = pin, 1.0
    c.use_collision, c.distance_min, c.collision_quality, c.friction = True, gap, 2, friction
    c.collection = touch
    c.use_self_collision, c.self_distance_min = own, 0.006
    soft = obj.modifiers.new('soft', 'SMOOTH')  # wool is thick: it does not crease as sharply as the simulation does
    soft.factor, soft.iterations = 0.5, 4
    mod.point_cache.frame_start, mod.point_cache.frame_end = frames


def guide(obj):
    """The same piece of clothing without the simulation: it goes along with the bones, and never shakes. A skirt goes
    along with the hips, not with each leg."""
    still = obj.copy()
    still.data = obj.data.copy()
    bpy.context.scene.collection.objects.link(still)
    still.modifiers.remove(still.modifiers['Cloth'])
    legs = {g.index for g in still.vertex_groups if g.name.startswith(('thigh', 'calf', 'foot', 'ball'))}
    hips = still.vertex_groups.get('pelvis')
    if legs and hips:
        for v in still.data.vertices:
            share = sum(w.weight for w in v.groups if w.group in legs)
            if share:
                hips.add([v.index], share, 'ADD')
        for k in sorted(legs, reverse=True):
            still.vertex_groups.remove(still.vertex_groups[k])
    keys = still.data.shape_keys
    if keys:  # the belt is tied before the scene starts
        keys.animation_data_clear()
        keys.key_blocks['belt'].value = 1
    return still


def solid(obj, thick, friction=8.0):
    """Makes cloth rest on this object."""
    obj.modifiers.new('Collision', 'COLLISION')
    c = obj.collision
    c.thickness_outer, c.thickness_inner, c.cloth_friction, c.damping = thick, 0.05, friction, 0.6


def plain_copy(body, share):
    """A coarser copy of the body for the cloth to rest on, on the same bones."""
    copy = body.copy()
    copy.data = body.data.copy()
    copy.modifiers.clear()
    bpy.context.scene.collection.objects.link(copy)
    mod = copy.modifiers.new('fewer', 'DECIMATE')
    mod.ratio = share
    apply(copy, mod)
    return copy


def rings(at, keep, levels, reach=0.03):
    """Half width, front and back of the points in `keep` at each height."""
    out = []
    for z in levels:
        near = at[keep & (np.abs(at[:, 2] - z) < reach)]
        out.append((np.abs(near[:, 0]).max(), near[:, 1].min(), near[:, 1].max()))
    return np.array(out)


def oval(levels, half, middle, deep, folds, segments=120):
    """A closed upright solid with an oval outline at every level. `folds` says how deep the folds are there."""
    verts, faces = [], []
    for z, a, m, d, f in zip(levels, half, middle, deep, folds):
        for k in range(segments):
            t = math.tau * k / segments
            w = 1 + f * (math.sin(13 * t + 0.8 * math.sin(3 * t)) + 0.45 * math.sin(7 * t + 2))
            verts.append((a * w * math.cos(t), m + d * w * math.sin(t), z))
    for j in range(len(levels) - 1):
        for k in range(segments):
            n = (k + 1) % segments
            faces.append((j * segments + k, j * segments + n, (j + 1) * segments + n, (j + 1) * segments + k))
    faces.append(tuple(reversed(range(segments))))
    faces.append(tuple(range((len(levels) - 1) * segments, len(levels) * segments)))
    return verts, faces


def trunk(figure, hem, ease, flare, folds):
    """The solid that a garment is cut from, around the body from the hem to the neck, and the height of the waist."""
    at, bone = figure.points, figure.joint
    raised = figure.look.get('belt_up', 0.0)  # a woman with child ties it above her belly
    neck, chest, waist, hip = bone('neck_01').z - 0.02, bone('upperarm_l').z - 0.11, bone('spine_02').z + raised, bone('thigh_l').z - 0.03
    ribs = (waist + chest) / 2
    body = rings(at, figure.trunk, [waist, ribs, chest])
    hips = rings(at, figure.trunk, [hip])[0]
    wide = max(body[0, 0], hips[0]) + ease
    level = [hem - 0.06, hem + 0.3 * (hip - hem), hip, waist, ribs, chest, bone('upperarm_l').z + 0.02, neck + 0.01]
    half = [flare, flare * 0.94, max(wide + 0.02, flare * 0.80), wide + 0.015, body[1, 0] + ease, body[2, 0] + ease * 0.6, bone('upperarm_l').x * 0.75, 0.085]
    front = [body[0, 1], body[0, 1], min(hips[1], body[0, 1]), body[0, 1], body[1, 1], body[2, 1], body[2, 1] * 0.55, bone('neck_01').y - 0.07]
    back = [body[0, 2], body[0, 2], max(hips[2], body[0, 2]), body[0, 2], body[1, 2], body[2, 2], body[2, 2] * 0.85, bone('neck_01').y + 0.075]
    room = [0.0, 0.0, ease + 0.03, ease + 0.02, ease, ease * 0.8, 0.02, 0.0]
    waves = [folds, folds, folds * 0.8, folds * 0.35, 0, 0, 0, 0]
    if raised:
        belly = min(((*rings(at, figure.trunk, [z])[0], z) for z in np.linspace(hip, waist, 9)[1:-1]), key=lambda ring: ring[1])
        for line, value in ((level, belly[3]), (half, max(belly[0], body[0, 0]) + ease + 0.02), (front, belly[1]), (back, belly[2]), (room, ease + 0.02), (waves, folds * 0.5)):
            line.insert(3, value)
    middle = [(f + b) / 2 for f, b in zip(front, back)]
    deep = [(b - f) / 2 + e for f, b, e in zip(front, back, room)]
    deep[0], deep[1] = flare * 0.85, flare * 0.8
    return oval(level, half, middle, deep, waves), waist


def tunic(name, figure, material, hem=0.16, voxel=0.019, ease=0.035, sleeve=(0.068, 0.080, 0.100), flare=0.31, folds=0.085):
    """A long, wide tunic cut around the figure at rest. Returns it with the height of its belt."""
    bone, k = figure.joint, figure.joint('upperarm_l').z / 1.38  # the youth is smaller, and so are his clothes
    sleeve = [r * k for r in sleeve]
    body, waist = trunk(figure, hem, ease * k, flare * k, folds)
    solids, ends = [body], []
    for s in 'lr':
        shoulder, elbow, wrist = (bone(f'{n}_{s}') for n in ('upperarm', 'lowerarm', 'hand'))
        inner = bone(f'clavicle_{s}').lerp(shoulder, 0.35) + Vector((0, 0.01, -0.03))
        path = [(*inner, 0.066 * k), (*(shoulder - Vector((0, 0, 0.012))), sleeve[0]), (*shoulder.lerp(elbow, 0.5), sleeve[0]), (*elbow, sleeve[1]),
                (*elbow.lerp(wrist, 0.6), sleeve[2]), (*elbow.lerp(wrist, 1.15), sleeve[2] + 0.008)]
        solids.append(g.tube(path, 28))
        ends.append((elbow, wrist))
    obj = melt(name, solids, voxel, 5, material)
    p, neck = points(obj), bone('neck_01')
    gone = p[:, 2] < hem
    gone |= (np.hypot(p[:, 0] / (0.080 * k), (p[:, 1] - neck.y + 0.008) / (0.088 * k)) < 1) & (p[:, 2] > neck.z - 0.16)
    gone |= (np.abs(p[:, 0]) < 0.014) & (p[:, 1] < neck.y) & (p[:, 2] > neck.z - 0.10 * k)  # a short opening at the throat
    for elbow, wrist in ends:
        t, far = along(p, elbow, wrist)
        gone |= (far < 0.2) & (t > 0.95) & (p[:, 0] * elbow.x > 0)
    cut(obj, gone)
    return obj, waist


def mantle(name, figure, material, hem=0.34, voxel=0.021):
    """A sleeveless coat, open in front, that hangs from the shoulders over the tunic."""
    bone = figure.joint
    body, _ = trunk(figure, hem, 0.085, 0.36, 0.05)
    solids, arms = [body], []
    for s in 'lr':
        shoulder, elbow = bone(f'upperarm_{s}'), bone(f'lowerarm_{s}')
        inner = bone(f'clavicle_{s}').lerp(shoulder, 0.3) + Vector((0, 0.01, -0.01))
        solids.append(g.tube([(*inner, 0.092), (*shoulder, 0.100), (*shoulder.lerp(elbow, 0.5), 0.108), (*shoulder.lerp(elbow, 0.9), 0.120)], 28))
        arms.append((shoulder, elbow))
    obj = melt(name, solids, voxel, 5, material)
    p, neck = points(obj), bone('neck_01')
    gone = p[:, 2] < hem
    gone |= (np.hypot(p[:, 0] / 0.112, (p[:, 1] - neck.y + 0.015) / 0.112) < 1) & (p[:, 2] > neck.z - 0.16)
    gone |= (np.abs(p[:, 0]) < 0.10) & (p[:, 1] < neck.y)
    for shoulder, elbow in arms:
        t, far = along(p, shoulder, elbow)
        gone |= (far < 0.2) & (t > 0.62) & (np.abs(p[:, 0]) > abs(shoulder.x) + 0.02)
    cut(obj, gone)
    return obj


def cinch(obj, waist, figure, wide=0.012, folds=17):
    """Adds a shape in which the belt gathers the cloth to the body. Returns how firmly each point is held by it."""
    p = points(obj)
    forearms = [(figure.joint(f'lowerarm_{s}'), figure.joint(f'hand_{s}')) for s in 'lr']
    # On a short person the sleeves hang close to the waist. A belt that gathers them pulls them off the arms.
    trunk = (np.hypot(p[:, 0], p[:, 1]) < 0.30) & ~in_sleeves(p, forearms, figure.joint('upperarm_l').z / 1.38)
    held = np.where(trunk, np.clip(1 - (np.abs(p[:, 2] - waist) - 0.012) / 0.012, 0, 1), 0)
    a, m, d = belt_line(figure, waist, wide)
    angle = np.arctan2((p[:, 1] - m) / d, p[:, 0] / a)
    out = 1 + 0.035 * np.sin(folds * angle) + 0.02 * np.sin(7 * angle + 1)
    q = p.copy()
    q[:, 0], q[:, 1] = a * out * np.cos(angle), m + d * out * np.sin(angle)
    near = (np.clip(1 - (np.abs(p[:, 2] - waist) - 0.03) / 0.10, 0, 1) * trunk)[:, None]
    obj.shape_key_add(name='Basis')
    obj.shape_key_add(name='belt').data.foreach_set('co', (p + (q - p) * near).ravel())
    return held


def at_throat(p, neck):
    """1 just below the front of the collar, and less all around. The chest that comes with a MetaHuman head is under there."""
    front = p[(np.abs(p[:, 0]) < 0.02) & (p[:, 1] < neck.y)]
    edge = front[front[:, 2].argmax()]
    return np.exp(-0.5 * (((p - (edge - (0, 0, 0.03))) / 0.05) ** 2).sum(1))


def belt_line(figure, waist, wide):
    """Half width, middle and half depth of the waist, with some room."""
    ring = rings(figure.points, figure.trunk, [waist])[0]
    return ring[0] + wide, (ring[1] + ring[2]) / 2, (ring[2] - ring[1]) / 2 + wide


def welded(obj):
    """Makes points in the same place one. Where many of them meet, as on top of a dome, the layers of cloth would be pushed apart to a hole."""
    mesh = bmesh.new()
    mesh.from_mesh(obj.data)
    bmesh.ops.remove_doubles(mesh, verts=mesh.verts, dist=1e-5)
    mesh.to_mesh(obj.data)
    mesh.free()


def head_cloth(name, figure, material, long=0.52, open_deg=62, full=0.75, hold=11):
    """A sheet over the crown that falls to the shoulders, open at the face.

    The part over the crown is a piece of its own, because it does not move. Returns both pieces, how firmly
    a cord holds each point of the falling piece, and the line of the cord.
    """
    skull = figure.points[figure.skull]
    crown = skull[:, 2].max()
    brow = figure.joint('head').z + 0.62 * (crown - figure.joint('head').z)
    ring = skull[np.abs(skull[:, 2] - brow) < 0.02]
    a, back, front = np.abs(ring[:, 0]).max() + 0.011, ring[:, 1].max() + 0.011, ring[:, 1].min() - 0.009
    mid, deep = (back + front) / 2, (back - front) / 2
    rows, columns, verts, faces, held = 46, 84, [], [], []
    dome = 12
    for j in range(rows):
        t = j / dome
        if t <= 1:
            size, z, gap = math.sin(t * math.pi / 2), brow + (crown + 0.012 - brow) * math.cos(t * math.pi / 2), 0.0
        else:
            down = (j - dome) / (rows - 1 - dome)
            size, z, gap = 1 + 0.13 * min(down * 5, 1) + full * down, brow - long * down * 0.92, math.radians(open_deg) * (0.8 + 0.2 * min(1, down * 6))
        for i in range(columns):
            turn = -math.pi / 2 + gap + (math.tau - 2 * gap) * i / (columns - 1)  # from the face around the back to the face
            wave = 1 + (0.03 * math.sin(turn * 11) if t > 1 else 0.012 * math.sin(turn * 9 + 5 * t) * t)
            verts.append((a * size * wave * math.cos(turn), mid + (deep * size * wave) * math.sin(turn), z))
            held.append(1.0 if j <= dome else 0.9 * max(0.0, 1 - (j - dome) / hold))
    split = (dome - 1) * columns
    for j in range(rows - 1):
        for i in range(columns - 1):
            k = j * columns + i
            faces.append((k, k + columns, k + columns + 1, k + 1))
    crown_piece = mesh_object(f'{name}-crown', (verts[:split + 2 * columns], [f for f in faces if max(f) < split + 2 * columns]), material)
    welded(crown_piece)
    fall = mesh_object(name, (verts[split:], [tuple(i - split for i in f) for f in faces if min(f) >= split]), material)
    return crown_piece, fall, np.array(held[split:]), (a, mid, deep, brow)


def cord(name, line, z, thick, material, tall=1.0, turns=0):
    """A band around an oval, as a tube that may be flattened."""
    a, m, d = line
    n = 72
    path = [(a * math.cos(math.tau * k / n), m + d * math.sin(math.tau * k / n), z + 0.004 * math.sin(math.tau * k / n * 3)) for k in range(n)]
    verts, faces, around = [], [], 10
    for k, (x, y, h) in enumerate(path):
        t = math.tau * k / n
        for i in range(around):
            s = math.tau * i / around
            r = thick * (1 + (0.25 * math.sin(2 * s + turns * t) if turns else 0))
            verts.append((x + r * math.cos(s) * math.cos(t), y + r * math.cos(s) * math.sin(t), h + r * tall * math.sin(s)))
    for k in range(n):
        for i in range(around):
            a0, b0 = k * around, ((k + 1) % n) * around
            faces.append((a0 + i, b0 + i, b0 + (i + 1) % around, a0 + (i + 1) % around))
    return mesh_object(name, (verts, faces), material)
