"""Records the people of a crowd as short loops, each a mesh and a picture that moves it.

    BLENDER_USER_RESOURCES=<repo>/build/tools/blender Blender --background --python-exit-code 1 \\
        --python unreal/Models/cast_crowd.py -- <real | story> [elder_walk ...]

Without names it makes everybody. Every name is made on its own, so several can run at the same time. The realistic people
need the MPFB add-on, as in cast_real.py. Writes <name>.glb and <name>.exr to build/unreal/crowd/<look>, with the
number of frames and rows in <name>.json and, for the realistic look, what everything is made of in <name>.materials.json.
"""
import json
import os
import sys

import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
from cast import looped, real_crowd, story_crowd  # noqa: E402
from cast.crowd import CLIPS, THINGS, recordings  # noqa: E402
from cast.stage import BUILD  # noqa: E402
from cast.timeline import FPS  # noqa: E402
from shapes import write_glb  # noqa: E402

KEPT = {'real': 0.30, 'story': 0.55}  # of the faces. A crowd is seen from some metres away, and there are many of them
WHOLE = ('eyes', 'beast_eye', 'sheep_eye', 'brow_', 'beard_', 'hair_')  # these are small, or cards with hair on them that would tear
DRAWN = 'ink', 'terracotta-deep'  # eyes and mouths of the storybook look. face_rows.py knows the points of a mouth, and it is small
FACE = 0.6  # of the faces of the skin: a face with fewer looks carved
VEIL = 0.75  # of the faces of a head cloth down the back: with fewer its folds cut through each other, and it seems to have slits


def share_of(look, who, take):
    names = take.shape[4]
    if who in THINGS and look == 'story':
        return 1.0  # boxes have no faces to spare
    if look == 'real' and names[0].startswith(WHOLE):
        return 1.0
    if look == 'story' and names[0] in DRAWN:
        return 1.0
    if names[0].startswith('veil_'):
        return VEIL
    return FACE if names[0].startswith('skin_') else KEPT[look]


def fewer(take, frame, share):
    """The same thing with fewer faces: its triangles, which corner has which picture coordinate and material, and its
    points at every frame. They ride on the triangles of the full mesh."""
    loops, sizes, slots, uv, names = take.shape
    if names[0].startswith('mantle_'):  # with fewer faces the edge of its woven band would be torn
        slots, names = np.zeros_like(slots), names[:1]
    ends = np.cumsum(sizes)
    faces = [loops[e - n:e].tolist() for e, n in zip(ends, sizes)]
    mesh = bpy.data.meshes.new('fewer')
    mesh.from_pydata(take.frames[frame].tolist(), [], faces)
    mesh.uv_layers.new(name='UVMap').uv.foreach_set('vector', uv.ravel())
    for name in names:
        mesh.materials.append(bpy.data.materials[name])
    mesh.polygons.foreach_set('material_index', slots)
    obj = bpy.data.objects.new('fewer', mesh)
    bpy.context.scene.collection.objects.link(obj)
    if share < 1:
        mod = obj.modifiers.new('fewer', 'DECIMATE')
        mod.ratio, mod.use_collapse_triangulate = share, True
    mod = obj.modifiers.new('triangles', 'TRIANGULATE')
    mod.quad_method = 'FIXED'
    done = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    count = len(done.polygons)
    corners, slot, at = np.empty(count * 3, np.int32), np.empty(count, np.int32), np.empty(len(done.vertices) * 3)
    done.loops.foreach_get('vertex_index', corners)
    done.polygons.foreach_get('material_index', slot)
    done.vertices.foreach_get('co', at)
    flat = np.empty(count * 6, np.float32)
    done.uv_layers[0].uv.foreach_get('vector', flat)
    at = at.reshape(-1, 3)
    obj.to_mesh_clear()
    if share == 1:
        return corners.reshape(-1, 3), flat.reshape(-1, 3, 2), slot, names, np.array(take.frames)

    fan = np.array([(f[0], f[k], f[k + 1]) for f in faces for k in range(1, len(f) - 1)])
    full = take.frames[frame]
    tree = BVHTree.FromPolygons(full.tolist(), fan.tolist())
    hits = [tree.find_nearest(p) for p in at.tolist()]
    on = fan[[hit[2] for hit in hits]]
    share_ = weights(np.array([hit[0] for hit in hits]), full[on])
    moved = np.stack([(points[on] * share_[..., None]).sum(1) for points in take.frames])
    return corners.reshape(-1, 3), flat.reshape(-1, 3, 2), slot, names, moved.astype(np.float32)


def weights(p, triangles):
    """How near each point is to each corner of its triangle, as shares."""
    a, b, c = triangles[:, 0], triangles[:, 1], triangles[:, 2]
    u, v, w = b - a, c - a, p - a
    uu, uv, vv, wu, wv = ((x * y).sum(1) for x, y in ((u, u), (u, v), (v, v), (w, u), (w, v)))
    under = np.maximum(uu * vv - uv * uv, 1e-18)
    s, t = np.clip((vv * wu - uv * wv) / under, 0, 1), np.clip((uu * wv - uv * wu) / under, 0, 1)
    return np.stack([1 - s - t, s, t], -1)


def write(folder, name, parts, clip):
    """Joins the parts, closes the loop, and writes the mesh and its picture."""
    first, faces, uvs, slots, names, moves = 0, [], [], [], [], []
    for tri, uv, slot, own, at in parts:
        names += [n for n in own if n not in names]
        faces.append(tri + first)
        uvs.append(uv)
        slots.append(np.array([names.index(n) for n in own])[slot])
        moves.append(at)
        first += at.shape[1]
    faces, uvs, slots = np.concatenate(faces), np.concatenate(uvs), np.concatenate(slots)
    at = looped.closed(np.concatenate(moves, axis=1)[clip.lead:], clip.frames, clip.blend)[::clip.every]
    at = at * (1, -1, 1)  # Unreal has y to the south
    faces = faces[:, ::-1]
    uvs = uvs[:, ::-1]
    rest, picture = looped.picture(at, faces)
    looped.write_exr(os.path.join(folder, f'{name}.exr'), picture)
    number, facing = looped.numbers(len(rest)), looped.normals(rest[None], faces)[0]
    glb = []
    for k, material in enumerate(names):
        some = slots == k
        # A corner is a point with a picture coordinate; corners that agree in both are one.
        point, uv = faces[some].ravel(), uvs[some].reshape(-1, 2)
        rows, index = np.unique(np.column_stack([point, np.round(uv, 5)]), axis=0, return_inverse=True)
        points = rows[:, 0].astype(int)
        glb.append((material, rest[points] * (1, -1, 1), index.reshape(-1, 3)[:, ::-1], facing[points] * (1, -1, 1), rows[:, 1:] * (1, -1) + (0, 1), number[points]))
    write_glb(os.path.join(folder, f'{name}.glb'), name, glb)
    with open(os.path.join(folder, f'{name}.json'), 'w') as f:
        json.dump({'frames': len(at), 'rows': looped.rows_for(len(rest))}, f)
    print(f'[crowd] {name}: {len(rest)} points, {len(faces)} triangles, {len(at)} frames, off by {np.abs(np.diff(at, axis=0)).max(initial=0):.3f} m at most from one to the next, '
          f'{np.abs(at[0] - at[-1]).max():.3f} m where it closes', flush=True)


def main():
    words = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    if not words or words[0] not in KEPT:
        raise SystemExit('Say which look: -- real or -- story.')
    look, names = words[0], words[1:] or recordings()
    unknown = set(names) - set(recordings())
    if unknown:
        raise SystemExit(f'Unknown: {", ".join(sorted(unknown))}. Choose from {", ".join(recordings())}.')
    folder = os.path.join(BUILD, 'crowd', look)
    pictures = os.path.join(folder, 'textures')
    os.makedirs(pictures, exist_ok=True)
    for name in names:
        who, clip = name.split('_')
        bpy.ops.wm.read_homefile(use_empty=True, use_factory_startup=look == 'story')
        bpy.context.scene.render.fps = FPS
        if look == 'real':
            takes, materials = real_crowd.takes(who, clip, pictures)
            with open(os.path.join(folder, f'{name}.materials.json'), 'w') as f:
                json.dump(materials, f)
        else:
            takes = story_crowd.takes(who, clip)
        middle = CLIPS[clip].lead + CLIPS[clip].blend
        write(folder, name, [fewer(take, middle, share_of(look, who, take)) for take in takes], CLIPS[clip])


main()
