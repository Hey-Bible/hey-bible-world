"""Builds every model and the layout of the Bethlehem scene.

    Blender --background --factory-startup --python-exit-code 1 --python unreal/Models/build.py -- [only ...]

Reads build/unreal/bethlehem-judah and bethlehem-judah-wide (from `bun run unreal:area`), writes
build/unreal/bethlehem-judah/models/*.glb, layout.json and shots.json. Pass names (land, houses,
olives, rocks, plants, layout, shots) to build only those.

The place and its heights come from cited data. The houses, trees, terraces and track are staging.
"""
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from land import TRACK, Land, distance_to_track  # noqa: E402
from shapes import compact, fbm, graded_axis, grid_faces, merge, normals, rock, smoothstep, tube, write_glb  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(HERE))
DATA = os.path.join(ROOT, 'build', 'unreal', 'bethlehem-judah')
OUT = os.path.join(DATA, 'models')
SPLIT_M = 1250  # the near land mesh ends here and the far one begins
CENTRE = (18.0, -58.0)  # the middle of the village: the crest just south of the cited point
HOUSES = 105


def village_mask(x, y):
    r = np.hypot((np.asarray(x) - CENTRE[0]) / 150, (np.asarray(y) - CENTRE[1]) / 66)
    return 1 - smoothstep(0.7, 1.15, r)


# Houses: (x0, y0, x1, y1, height) rooms, the doors, and an outside stair. The front faces -y.
SHAPES = [
    {"rooms": [(-3.2, -2.6, 3.2, 2.6, 3.0)], "doors": [(-0.9, -2.6)], "windows": [(1.9, -2.6, 1.9)]},
    {"rooms": [(-4.4, -2.8, 4.4, 2.8, 3.2)], "doors": [(0.6, -2.8)], "windows": [(-2.6, -2.8, 2.0), (3.1, -2.8, 2.0)], "stair": (4.4, -2.4, 3.2)},
    {"rooms": [(-4.6, -1.0, 4.6, 3.6, 3.1), (-4.6, -4.4, -0.6, 0.4, 2.7)], "doors": [(1.6, -1.0)], "windows": [(-2.6, -4.4, 1.7), (3.6, -1.0, 2.0)]},
    {"rooms": [(-4.2, -2.6, 4.2, 2.6, 2.9), (-4.2, -2.6, 0.4, 2.6, 5.6)], "doors": [(2.0, -2.6)], "windows": [(-2.2, -2.6, 4.4), (-2.2, -2.6, 1.9)], "stair": (4.2, -2.2, 2.9)},
    {"rooms": [(-2.6, -2.4, 2.6, 2.4, 2.7)], "doors": [(0.3, -2.4)], "windows": []},
    {"rooms": [(-5.4, 0.2, 5.4, 4.4, 3.2), (-5.4, -4.4, -1.6, 0.8, 2.8), (2.4, -3.2, 5.4, 0.8, 4.9)], "doors": [(0.3, 0.2)], "windows": [(-3.4, -4.4, 1.8), (3.9, -3.2, 3.7)]},
]
FOUNDATION_M = 3.5


def box(x0, y0, z0, x1, y1, z1):
    v = np.array([(x, y, z) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)], float)
    f = [(0, 2, 1), (1, 2, 3), (4, 5, 6), (5, 7, 6), (0, 1, 4), (1, 5, 4), (2, 6, 3), (3, 6, 7), (0, 4, 2), (2, 4, 6), (1, 3, 5), (3, 7, 5)]
    return v, np.array(f)


def boolean(target, parts, operation):
    import bpy

    for k, (v, f) in enumerate(parts):
        mesh = bpy.data.meshes.new(f'part{k}')
        mesh.from_pydata(v.tolist(), [], np.asarray(f).tolist())
        tool = bpy.data.objects.new(f'part{k}', mesh)
        bpy.context.collection.objects.link(tool)
        m = target.modifiers.new('b', 'BOOLEAN')
        m.operation, m.object, m.solver = operation, tool, 'EXACT'
        bpy.context.view_layer.objects.active = target
        bpy.ops.object.modifier_apply(modifier=m.name)
        bpy.data.objects.remove(tool)


def hard_edged(boxes):
    """Boxes as one mesh in which every triangle keeps its own flat normal."""
    verts, faces = merge(boxes)
    flat = verts[faces].reshape(-1, 3)
    alone = np.arange(len(flat)).reshape(-1, 3)
    return flat, alone, normals(flat, alone)


def house(index, shape, path=None, foundation=FOUNDATION_M):
    """Stone walls worn soft, a flat roof with a low parapet, wooden door and shutters. A shape may also list
    `lit` windows and wooden `beams`, and for a house that people go into: `open` doors, `hollow` boxes cut out of
    it, which get walls of plaster and a floor of earth, and `more` solid boxes. It is written to `path`, or else
    among the houses of the village."""
    import bpy

    solids, cuts, wood, panes = [], [], list(shape.get('beams', [])), []
    for x0, y0, x1, y1, top in shape["rooms"]:
        solids.append(box(x0, y0, -foundation, x1, y1, top + 0.45))
        cuts.append(box(x0 + 0.42, y0 + 0.42, top, x1 - 0.42, y1 - 0.42, top + 2))
    for x, y in shape["doors"]:
        cuts.append(box(x - 0.5, y - 1, 0.0, x + 0.5, y + 0.38, 1.85))
        wood.append(box(x - 0.6, y + 0.3, -0.05, x + 0.6, y + 0.36, 1.95))
        wood.append(box(x - 0.8, y - 0.06, 1.85, x + 0.8, y + 0.3, 2.05))
    for x, y, z in shape["windows"]:
        cuts.append(box(x - 0.24, y - 1, z, x + 0.24, y + 0.34, z + 0.55))
        wood.append(box(x - 0.3, y + 0.28, z - 0.05, x + 0.3, y + 0.33, z + 0.6))
    for x, y, z in shape.get("lit", []):
        cuts.append(box(x - 0.24, y - 1, z, x + 0.24, y + 0.30, z + 0.55))
        pane = y + shape.get('pane', 0.24)
        panes.append(box(x - 0.3, pane, z - 0.05, x + 0.3, pane + 0.03, z + 0.6))
    for x, y in shape.get("open", []):
        cuts.append(box(x - 0.5, y - 1, 0.0, x + 0.5, y + 0.8, 1.95))
        wood.append(box(x - 0.8, y - 0.06, 1.93, x + 0.8, y + 0.46, 2.09))
        wood.append(box(x + 0.52, y + 0.40, 0.03, x + 0.58, y + 1.30, 1.92))  # the door leaf, turned in
    cuts += shape.get("hollow", [])
    solids += shape.get("more", [])
    if "stair" in shape:
        x, y, top = shape["stair"]
        steps = 11
        for s in range(steps):
            solids.append(box(x - 0.1, y + s * 0.36, -foundation, x + 1.0, y + (s + 1) * 0.36 + 0.02, top * (s + 1) / steps))

    mesh = bpy.data.meshes.new('house')
    v, f = solids[0]
    mesh.from_pydata(v.tolist(), [], f.tolist())
    obj = bpy.data.objects.new('house', mesh)
    bpy.context.collection.objects.link(obj)
    # A room's roof is hollowed before the next room is added, so an upper room keeps its floor.
    rooms = len(shape["rooms"])
    order = sorted(range(rooms), key=lambda k: shape["rooms"][k][4])
    obj.data.clear_geometry()
    first = solids[order[0]]
    obj.data.from_pydata(first[0].tolist(), [], first[1].tolist())
    boolean(obj, [cuts[order[0]]], 'DIFFERENCE')
    for k in order[1:]:
        boolean(obj, [solids[k]], 'UNION')
        boolean(obj, [cuts[k]], 'DIFFERENCE')
    boolean(obj, solids[rooms:], 'UNION')
    boolean(obj, cuts[rooms:], 'DIFFERENCE')

    m = obj.modifiers.new('r', 'REMESH')
    m.mode, m.voxel_size = 'VOXEL', shape.get('voxel', 0.07)
    s = obj.modifiers.new('s', 'SMOOTH')
    s.factor, s.iterations = 0.5, 2
    done = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    done.calc_loop_triangles()
    verts = np.zeros(len(done.vertices) * 3)
    done.vertices.foreach_get('co', verts)
    verts = verts.reshape(-1, 3)
    faces = np.zeros(len(done.loop_triangles) * 3, np.int64)
    done.loop_triangles.foreach_get('vertices', faces)
    faces = faces.reshape(-1, 3)
    n = normals(verts, faces)
    a, b, z = verts[:, 0] + index * 31, verts[:, 1] + verts[:, 0] * 0.7, verts[:, 2]
    push = (fbm(a / 1.6 + z * 0.3, b / 1.6 + z / 1.6, 40 + index, 3) - 0.5) * 0.2 + (fbm(a / 0.35 + b, z / 0.24, 60 + index, 2) - 0.5) * 0.06
    for corners, _ in shape.get('hollow', []):  # plaster is smoother than stone, and a niche for a lamp is shallow
        push[((verts > corners.min(0) - 0.1) & (verts < corners.max(0) + 0.1)).all(1)] *= 0.1
    verts = verts + n * push[:, None]
    if 'hollow' in shape:
        verts, walls = plastered(verts, normals(verts, faces), shape['hollow'][0][0])
    bpy.data.objects.remove(obj)
    path = path or os.path.join(OUT, f'house_{index}.glb')
    name = os.path.basename(path)[:-4]
    n = normals(verts, faces)
    if 'hollow' in shape:
        flat = walls.any(1)  # up to its edge a wall is lit as a wall, or the rim of a niche gets a dark line
        n[flat] = walls[flat]
    parts = [(slot, *compact(verts, faces[of], n)) for slot, of in linings(verts, faces, shape.get('hollow', [])).items() if of.any()]
    parts.append(('Wood', *hard_edged(wood)))
    if panes:
        parts.append(('Window', *hard_edged(panes)))
    write_glb(path, name, parts)
    print(f'{name}: {len(faces)} triangles')


def plastered(verts, n, corners, near=0.16):
    """Lays the walls, floor and ceiling of a room flat again, with only the soft waves of a hand. The small steps that
    the remeshing leaves would show under a lamp close by. Only what faces into the room moves, so a window that is cut
    into the other side of the wall stays where it is. Also gives the way each
    point on a wall faces: zero elsewhere, and in the corners between two walls."""
    low, high, out, walls = corners.min(0), corners.max(0), verts.copy(), np.zeros_like(verts)
    for axis in range(3):
        u, w = (k for k in range(3) if k != axis)
        inside = ((verts[:, [u, w]] > low[[u, w]] - 0.02) & (verts[:, [u, w]] < high[[u, w]] + 0.02)).all(1)
        for wall, way, depth in ((low[axis], 1, 0.004 if axis == 2 else 0.012), (high[axis], -1, 0.012)):
            deep, facing = (wall - verts[:, axis]) * way, n[:, axis] * way  # below the plaster, and turned to the room
            on = inside & (deep > -near) & (deep < np.where(facing > 0.3, 0.10, 0.06)) & (facing > -0.3)
            out[on, axis] = wall + depth * (fbm(verts[on, u] / 1.3 + 9 * axis, verts[on, w] / 1.3 + wall, 70, 2) - 0.5)
            walls[on, axis] = way
    walls[(walls != 0).sum(1) > 1] = 0
    return out, walls


def linings(verts, faces, hollows, near=0.13):
    """Which triangles are bare stone, which line a hollow with plaster, and which are its floor."""
    middle, inside = verts[faces].mean(1), np.zeros(len(faces), bool)
    for corners, _ in hollows:
        inside |= ((middle > corners.min(0) - near) & (middle < corners.max(0) + near)).all(1)
    across = np.cross(verts[faces[:, 1]] - verts[faces[:, 0]], verts[faces[:, 2]] - verts[faces[:, 0]])
    level = across[:, 2] > 0.75 * np.linalg.norm(across, axis=1)
    floor = inside & level & (middle[:, 2] < 0.2)
    return {'Stone': ~inside, 'Plaster': inside & ~floor, 'Earth': floor}


def cloud_of_balls(centres, radii):
    """Balls melted into one smooth, lumpy shape."""
    import bpy

    mesh = bpy.data.meshes.new('crown')
    obj = bpy.data.objects.new('crown', mesh)
    bpy.context.collection.objects.link(obj)
    grid = np.linspace(0, math.pi, 13), np.linspace(0, 2 * math.pi, 18, endpoint=False)
    la, lo = np.meshgrid(*grid, indexing='ij')
    ball = np.stack([np.sin(la) * np.cos(lo), np.sin(la) * np.sin(lo), np.cos(la)], -1).reshape(-1, 3)
    faces = [(i * 18 + j, (i + 1) * 18 + j, (i + 1) * 18 + (j + 1) % 18, i * 18 + (j + 1) % 18) for i in range(12) for j in range(18)]
    verts, all_faces = merge([(ball * r + c, faces) for c, r in zip(centres, radii)])
    mesh.from_pydata(verts.tolist(), [], all_faces.tolist())
    m = obj.modifiers.new('r', 'REMESH')
    m.mode, m.voxel_size = 'VOXEL', 0.09
    s = obj.modifiers.new('s', 'SMOOTH')
    s.factor, s.iterations = 0.5, 4
    done = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    done.calc_loop_triangles()
    v = np.array([p.co[:] for p in done.vertices])
    f = np.array([t.vertices[:] for t in done.loop_triangles])
    bpy.data.objects.remove(obj)
    return v, f


def olive(index, seed):
    """An old olive: a short, ridged, splitting trunk under a loose grey-green crown."""
    rng = np.random.default_rng(seed)
    wood, tips = [], []
    lean = rng.normal(size=2) * 0.18

    def limb(start, heading, length, radius, depth):
        steps = 8
        path, p, d = [start], np.array(start, float), np.array(heading, float)
        for _ in range(steps):
            d = d + rng.normal(size=3) * 0.2 + [0, 0, 0.05]
            d /= np.linalg.norm(d)
            p = p + d * length / steps
            path.append(p.copy())
        radii = np.linspace(radius, radius * (0.6 if depth else 0.35), steps + 1)
        if depth == 3:
            radii[:3] *= [1.6, 1.22, 1.05]
        wood.append(tube(path, radii, 22 if depth == 3 else 8, 0.16, 0.10 if depth == 3 else 0.03, seed))
        if depth <= 1:
            tips.extend(path[2:])
        if depth == 0:
            return
        for k in range([0, 4, 3, 4][depth]):
            turn = 2 * math.pi * (k + rng.uniform(-0.25, 0.25)) / [1, 4, 3, 4][depth]
            out = np.array([math.cos(turn), math.sin(turn), rng.uniform(0.1, 0.75)])
            at = path[-1] if k else path[-2]
            limb(at, d * 0.3 + out, length * rng.uniform(0.74, 0.98), radii[-1] * 0.72, depth - 1)

    limb((0, 0, -0.35), (lean[0], lean[1], 1), 1.6, 0.3, 3)
    tips = np.array(tips)
    count = 24000
    at = tips[rng.integers(len(tips), size=count)] + rng.normal(size=(count, 3)) * [0.26, 0.26, 0.2]
    middle = tips.mean(0)
    along = rng.normal(size=(count, 3)) * 0.8 + (at - middle) * 0.5 + [0, 0, 0.1]
    along /= np.linalg.norm(along, axis=1, keepdims=True)
    side = np.cross(along, rng.normal(size=(count, 3)))
    side /= np.linalg.norm(side, axis=1, keepdims=True)
    long, wide = rng.uniform(0.10, 0.17, count)[:, None], rng.uniform(0.026, 0.04, count)[:, None]
    fold = np.cross(along, side) * wide * 0.35
    leaf = np.stack([at, at + along * long * 0.45 + side * wide + fold, at + along * long, at + along * long * 0.45 - side * wide + fold], 1).reshape(-1, 3)
    base = np.arange(count)[:, None] * 4
    lf = np.concatenate([base + [0, 1, 2], base + [0, 2, 3]])
    # Crown-shaped normals, so light falls across the tree and not on every leaf by itself.
    round_ = np.repeat(at - middle + [0, 0, 0.5], 4, 0)
    round_ /= np.linalg.norm(round_, axis=1, keepdims=True)
    ln = normals(leaf, lf)
    ln *= np.sign(np.sum(ln * round_, 1, keepdims=True) + 1e-9)
    ln = ln * 0.35 + round_ * 0.65
    ln /= np.linalg.norm(ln, axis=1, keepdims=True)
    shade = np.repeat(np.stack([rng.uniform(0, 1, count), np.clip(np.linalg.norm(at - middle, axis=1) / 2.2, 0, 1)], -1), 4, 0)
    wv, wf = merge(wood)
    write_glb(os.path.join(OUT, f'olive_{index}.glb'), f'olive_{index}', [
        ('Bark', wv, wf, normals(wv, wf), np.zeros((len(wv), 2))), ('Leaf', leaf, lf, ln, shade)])
    # The storybook tree has the same trunk and branches under a few soft lumps.
    lumps = []
    for tip in tips[rng.permutation(len(tips))]:
        if all(np.linalg.norm(tip - q) > 0.62 for q in lumps):
            lumps.append(tip)
    cv, cf = cloud_of_balls(np.array(lumps), rng.uniform(0.5, 0.78, len(lumps)))
    write_glb(os.path.join(OUT, f'olive_story_{index}.glb'), f'olive_story_{index}', [('Bark', wv, wf, normals(wv, wf)), ('Leaf', cv, cf, normals(cv, cf))])
    size = np.ptp(leaf, axis=0).round(1)
    print(f'olive_{index}: {len(wf) + len(lf)} triangles, {size} m')


def tuft(name, seed, blades, height, spread, width=1.0):
    rng = np.random.default_rng(seed)
    parts = []
    for _ in range(blades):
        turn, lean = rng.uniform(0, 2 * math.pi), rng.uniform(0.15, 0.75)
        h, w = height * rng.uniform(0.5, 1.0), rng.uniform(0.0018, 0.0038) * width
        root = np.array([*(rng.normal(size=2) * spread), -0.03])
        out, side = np.array([math.cos(turn), math.sin(turn), 0]), np.array([-math.sin(turn), math.cos(turn), 0])
        t = np.array([0, 0.4, 0.75, 1.0])
        mid = root + out * (lean * h * t**2)[:, None] + np.array([0, 0, 1]) * (h * t * (1 - 0.3 * lean * t))[:, None]
        left, right = mid[:3] - side * w * (1 - t[:3, None] * 0.5), mid[:3] + side * w * (1 - t[:3, None] * 0.5)
        v = np.concatenate([left, right, mid[3:]])
        parts.append((v, [(0, 3, 1), (1, 3, 4), (1, 4, 2), (2, 4, 5), (2, 5, 6)]))
    v, f = merge(parts)
    up = np.tile([0.0, 0.0, 1.0], (len(v), 1)) + normals(v, f) * 0.3
    up /= np.linalg.norm(up, axis=1, keepdims=True)
    uv = np.stack([np.repeat(rng.uniform(0, 1, blades), 7), np.clip(v[:, 2] / height, 0, 1)], -1)
    write_glb(os.path.join(OUT, f'{name}.glb'), name, [('Grass', v, f, up, uv)])


def shrub(index, seed):
    """Low thorny scrub, the kind that covers stony ground nobody farms."""
    rng = np.random.default_rng(seed)
    count = 2600
    d = rng.normal(size=(count, 3))
    d[:, 2] = np.abs(d[:, 2])
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    lump = 0.65 + 0.5 * fbm(d[:, 0] * 2 + seed, d[:, 1] * 2, seed, 2)
    at = d * [0.5, 0.5, 0.42] * (lump * rng.uniform(0.55, 1, count) ** 0.5)[:, None]
    along = d + rng.normal(size=(count, 3)) * 0.6
    along /= np.linalg.norm(along, axis=1, keepdims=True)
    side = np.cross(along, rng.normal(size=(count, 3)))
    side /= np.linalg.norm(side, axis=1, keepdims=True)
    long, wide = rng.uniform(0.05, 0.12, count)[:, None], rng.uniform(0.012, 0.024, count)[:, None]
    v = np.stack([at - along * long * 0.4, at + side * wide, at + along * long, at - side * wide], 1).reshape(-1, 3)
    base = np.arange(count)[:, None] * 4
    f = np.concatenate([base + [0, 1, 2], base + [0, 2, 3]])
    n = np.repeat(d * [1, 1, 1] + [0, 0, 0.4], 4, 0)
    n /= np.linalg.norm(n, axis=1, keepdims=True)
    uv = np.repeat(np.stack([rng.uniform(0, 1, count), np.clip(np.linalg.norm(at, axis=1) / 0.5, 0, 1)], -1), 4, 0)
    write_glb(os.path.join(OUT, f'shrub_{index}.glb'), f'shrub_{index}', [('Shrub', v, f, n, uv)])
    balls = np.array([[0, 0, 0.12], [0.24, 0.08, 0.08], [-0.2, 0.14, 0.06], [0.02, -0.24, 0.06]]) * rng.uniform(0.85, 1.15, (4, 1))
    cv, cf = cloud_of_balls(balls * 4, np.array([0.3, 0.22, 0.2, 0.2]) * 4)  # built large, so the 9 cm voxels stay fine
    write_glb(os.path.join(OUT, f'shrub_story_{index}.glb'), f'shrub_story_{index}', [('Shrub', cv / 4, cf, normals(cv, cf))])


def land_meshes(land):
    axis = graded_axis(330, 0.66, 1.0145, 29500)
    x, y = np.meshgrid(axis, axis[::-1])
    print(f'land: {len(axis)} x {len(axis)} points')
    h, wall, track, village = land.staged(x, y)
    verts = np.stack([x, y, h], -1).reshape(-1, 3)
    gx = np.gradient(h, axis, axis=1)
    gy = np.gradient(h, axis[::-1], axis=0)
    n = np.stack([-gx, -gy, np.ones_like(h)], -1).reshape(-1, 3)
    n /= np.linalg.norm(n, axis=1, keepdims=True)
    uv0, uv1 = np.stack([wall, track], -1).reshape(-1, 2), np.stack([village, np.zeros_like(h)], -1).reshape(-1, 2)
    reach = np.maximum(np.abs(x), np.abs(y))
    corner = np.maximum.reduce([reach[:-1, :-1], reach[1:, :-1], reach[:-1, 1:], reach[1:, 1:]])
    for name, keep in (('land_near', corner <= SPLIT_M), ('land_far', corner > SPLIT_M)):
        v, f, vn, a, b = compact(verts, grid_faces(*h.shape, keep), n, uv0, uv1)
        write_glb(os.path.join(OUT, f'{name}.glb'), name, [('Land', v, f, vn, a, b)])
        print(f'{name}: {len(f)} triangles, {v.min(0).round()} to {v.max(0).round()}')


def layout(land):
    rng = np.random.default_rng(1)
    items = {}

    def put(kind, x, y, yaw=0.0, scale=1.0, sink=0.0):
        z = float(land.staged(x, y)[0]) - sink
        items.setdefault(kind, []).append([round(float(v), 3) for v in (x, y, z, yaw, scale)])

    radius = [4.4, 5.6, 6.2, 5.4, 3.8, 7.2]
    homes = []
    for _ in range(40000):
        if len(homes) >= HOUSES:
            break
        x, y = CENTRE[0] + rng.normal() * 62, CENTRE[1] + rng.normal() * 27
        kind = int(rng.choice(6, p=[0.24, 0.2, 0.18, 0.14, 0.14, 0.10]))
        r = radius[kind]
        if village_mask(x, y) < 0.3 or land.slope(x, y) > 0.34 or distance_to_track(x, y) < r + 0.6:
            continue
        if any(math.hypot(x - a, y - b) < (r + q) * 0.82 for a, b, q in homes):
            continue
        d = 6
        gx = float(land.measured(x + d, y) - land.measured(x - d, y))
        gy = float(land.measured(x, y + d) - land.measured(x, y - d))
        # The front looks downhill, as near as a village that grew by itself keeps to it.
        yaw = math.degrees(math.atan2(-gy, -gx)) + 90 + rng.normal() * 9
        put(f'house_{kind}', x, y, yaw, rng.uniform(0.94, 1.07))
        homes.append((x, y, r))
    print(f'{len(homes)} houses')

    spots = np.array(homes)

    def clear(x, y, margin):
        return distance_to_track(x, y) > margin and np.all(np.hypot(x - spots[:, 0], y - spots[:, 1]) > spots[:, 2] + margin)

    trees = []
    for _ in range(90000):
        if len(trees) >= 3600:
            break
        x, y = rng.uniform(-1150, 1150, 2) if rng.uniform() < 0.6 else rng.normal(size=2) * 260 + [-40, -160]
        grove = float(fbm(x / 130, y / 130, 33, 3))
        inside = float(village_mask(x, y))
        if inside > 0.2 and rng.uniform() > 0.12 or grove < 0.49 and rng.uniform() > 0.05:
            continue
        if land.slope(x, y) > 0.5 or not clear(x, y, 2.6) or any(math.hypot(x - a, y - b) < 7.0 for a, b in trees):
            continue
        put(f'olive_{rng.integers(3)}', x, y, rng.uniform(0, 360), rng.uniform(0.95, 1.55))
        trees.append((x, y))
    print(f'{len(trees)} olives')

    for _ in range(16000):
        x, y = rng.normal(size=2) * 430 + [-80, -180]
        if abs(x) > 1150 or abs(y) > 1150 or village_mask(x, y) > 0.3 or not clear(x, y, 1.0) or fbm(x / 38, y / 38, 71, 3) < 0.47:
            continue
        put(f'shrub_{rng.integers(2)}', x, y, rng.uniform(0, 360), float(np.clip(rng.lognormal(-0.1, 0.4), 0.4, 2.0)))

    for _ in range(7000):
        x, y = rng.normal(size=2) * 420 + [-120, -220]
        if abs(x) > 1100 or abs(y) > 1100 or not clear(x, y, 0.8):
            continue
        size = float(np.clip(rng.lognormal(-0.9, 0.55), 0.15, 1.9))
        put(f'rock_{rng.integers(4)}', x, y, rng.uniform(0, 360), size, 0.12 * size)

    # Grass is placed all at once: there is too much of it to place one by one.
    n = 90000
    x, y = -60 + rng.normal(size=n) * 120, -170 + rng.normal(size=n) * 95
    keep = (distance_to_track(x, y) > 1.3) & (fbm(x / 6, y / 6, 50, 2) > 0.40) & (village_mask(x, y) < rng.uniform(0.1, 1.4, n) ** 2)
    keep &= np.hypot(x[:, None] - spots[:, 0], y[:, None] - spots[:, 1]).min(1) > 4
    x, y = x[keep], y[keep]
    rows = np.stack([x, y, land.staged(x, y)[0], rng.uniform(0, 360, len(x)), rng.uniform(0.7, 1.7, len(x))], -1).round(3)
    for k in range(3):
        items[f'tuft_{k}'] = rows[k::3].tolist()
    checks = [[x, y, round(float(land.staged(x, y)[0]), 2)] for x, y in ((0, 0), (300, -200), (-400, 350), (800, 900), (-300, -700))]
    with open(os.path.join(DATA, 'layout.json'), 'w') as f:
        json.dump({"note": "Metres east, north and up from the cited location; [x, y, z, yaw, scale]. Staging, not claims.",
                   "track": TRACK, "land_checks": checks, "items": items}, f)
    print({k: len(v) for k, v in sorted(items.items())})


def camera_shots(land):
    """Adds the ground to the heights in shots.json."""
    with open(os.path.join(os.path.dirname(HERE), 'Scripts', 'shots.json')) as f:
        shots = json.load(f)
    for key in (key for shot in shots.values() for key in shot['keys']):
        for end in ('at', 'to'):
            x, y, above = key[end]
            key[end] = [x, y, round(float(land.staged(x, y)[0]) + above, 2)]
    with open(os.path.join(DATA, 'shots.json'), 'w') as f:
        json.dump(shots, f)


def main():
    only = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    os.makedirs(OUT, exist_ok=True)
    land = Land(DATA, DATA + '-wide', village_mask)

    def rocks():
        for k in range(4):
            v, f = rock(k + 1)
            write_glb(os.path.join(OUT, f'rock_{k}.glb'), f'rock_{k}', [('Rock', v, f, normals(v, f))])

    steps = {
        "land": lambda: land_meshes(land),
        "houses": lambda: [house(k, s) for k, s in enumerate(SHAPES)],
        "olives": lambda: [olive(k, 11 + k) for k in range(3)],
        "rocks": rocks,
        "plants": lambda: [
            shrub(0, 5), shrub(1, 8),
            tuft('tuft_0', 1, 130, 0.34, 0.09), tuft('tuft_1', 2, 200, 0.24, 0.16), tuft('tuft_2', 3, 90, 0.5, 0.06),
            tuft('tuft_story_0', 1, 9, 0.34, 0.05, 13), tuft('tuft_story_1', 2, 11, 0.24, 0.07, 13), tuft('tuft_story_2', 3, 7, 0.45, 0.04, 13)],
        "layout": lambda: layout(land),
        "shots": lambda: camera_shots(land),
    }
    unknown = set(only) - set(steps)
    if unknown:
        raise SystemExit(f'Unknown: {", ".join(sorted(unknown))}. Choose from {", ".join(steps)}.')
    for name, step in steps.items():
        if only and name not in only:
            continue
        step()


if __name__ == '__main__':
    main()
