"""Reads moving meshes out of Blender frame by frame, and writes them to one Alembic file."""
import os
import struct

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from . import steady
from .sleeves import sunk_in


class Take:
    """One object: its faces once, and its points at every frame."""

    def __init__(self, obj):
        self.obj, self.frames, self.shape = obj, [], None

    def grab(self, graph):
        real = self.obj.evaluated_get(graph)
        mesh = real.to_mesh()
        at = np.empty(len(mesh.vertices) * 3, np.float32)
        mesh.vertices.foreach_get('co', at)
        turn = np.array(real.matrix_world, np.float32)
        self.frames.append(at.reshape(-1, 3) @ turn[:3, :3].T + turn[:3, 3])
        if self.shape is None:
            self.shape = self._shape(mesh)
        real.to_mesh_clear()

    @staticmethod
    def _shape(mesh):
        loops = np.empty(len(mesh.loops), np.int32)
        mesh.loops.foreach_get('vertex_index', loops)
        sizes, slots = np.empty(len(mesh.polygons), np.int32), np.empty(len(mesh.polygons), np.int32)
        mesh.polygons.foreach_get('loop_total', sizes)
        mesh.polygons.foreach_get('material_index', slots)
        uv = np.zeros((len(mesh.loops), 2), np.float32)
        if mesh.uv_layers:
            flat = np.empty(len(mesh.loops) * 2, np.float32)
            mesh.uv_layers[0].uv.foreach_get('vector', flat)
            uv = flat.reshape(-1, 2)
        return loops, sizes, slots, uv, [m.name for m in mesh.materials]


def lifts(outer, inner, gap, reach, upright=False):
    """How far each point of the outer cloth has to go to lie on the inner one, at every frame. `upright` leaves out
    the places where the inner cloth has turned over, as it does in the folds at a belt: there it faces inwards. No
    lift goes inwards, seen from the outer cloth: at an armpit that would pull a hole into it."""
    loops, sizes = inner.shape[0], inner.shape[1]
    ends = np.cumsum(sizes)
    faces = [loops[end - size:end].tolist() for end, size in zip(ends, sizes)]
    pairs, out = steady.edges(*outer.shape[:2]), []
    for at, under in zip(outer.frames, inner.frames):
        tree = BVHTree.FromPolygons(under.tolist(), faces)
        lift, middle = np.zeros_like(at), under.mean(0)
        for i, p in enumerate(at):
            spot, normal, _, _ = tree.find_nearest(p, reach)
            if spot is None:
                continue
            if upright and (spot.x - middle[0]) * normal.x + (spot.y - middle[1]) * normal.y < 0:
                continue
            off = Vector(p) - spot
            if sunk_in(off.dot(normal), off.length, gap):
                lift[i] = np.array(spot + normal * gap) - p
        lift[(lift * steady.outward(at, *outer.shape[:2])).sum(1) < 0] = 0
        out.append(steady.in_patches(lift, pairs))
    return np.array(out)


def tidy(takes, guides, layers, room):
    """Makes the clothes hang calmly, and then lays them over each other from the inside out. `takes` and `guides` go
    by name; a guide is the same garment, carried by the bones alone. `room` says for a garment how far each point is
    let out, in metres."""
    for name, guide in guides.items():
        takes[name].frames = list(steady.steadied(np.array(takes[name].frames), np.array(guide.frames)))
    for name, out in room.items():
        takes[name].frames = [at + out[:, None] * steady.outward(at, *takes[name].shape[:2]) for at in takes[name].frames]
    for outer, inner, *how in layers:
        up = steady.eased(lifts(takes[outer], takes[inner], *how))
        takes[outer].frames = [at + lift for at, lift in zip(takes[outer].frames, up)]
    for name in guides:
        takes[name].frames = list(steady.even_rims(np.array(takes[name].frames), *takes[name].shape[:2]))


def write_points(path, frames):
    """Blender's mesh cache in the PC2 format."""
    with open(path, 'wb') as f:
        f.write(struct.pack('<12siiffi', b'POINTCACHE2\0', 1, len(frames[0]), 0.0, 1.0, len(frames)))
        for at in frames:
            f.write(at.astype('<f4').tobytes())


def joined(name, takes):
    """One still mesh out of all the takes, and its points at every frame."""
    first, loops, sizes, slots, uvs, names = 0, [], [], [], [], []
    for take in takes:
        loop, size, slot, uv, used = take.shape
        names += [n for n in used if n not in names]
        loops.append(loop + first)
        sizes.append(size)
        slots.append(np.array([names.index(n) for n in used], np.int32)[slot])
        uvs.append(uv)
        first += len(take.frames[0])
    frames = [np.concatenate([t.frames[k] for t in takes]) for k in range(len(takes[0].frames))]
    loops, sizes, slots, uvs = (np.concatenate(a) for a in (loops, sizes, slots, uvs))
    mesh = bpy.data.meshes.new(name)
    mesh.vertices.add(len(frames[0]))
    mesh.vertices.foreach_set('co', frames[0].ravel())
    mesh.loops.add(len(loops))
    mesh.loops.foreach_set('vertex_index', loops)
    mesh.polygons.add(len(sizes))
    mesh.polygons.foreach_set('loop_start', np.concatenate([[0], np.cumsum(sizes)[:-1]]).astype(np.int32))
    for n in names:
        mesh.materials.append(bpy.data.materials[n])
    mesh.polygons.foreach_set('material_index', slots)
    mesh.polygons.foreach_set('use_smooth', np.ones(len(sizes), bool))
    mesh.uv_layers.new(name='UVMap').uv.foreach_set('vector', uvs.ravel())
    mesh.update(calc_edges=True)
    into_triangles(mesh)
    if mesh.validate():
        raise RuntimeError(f'{name}: the joined mesh had broken faces')
    return mesh, frames


def into_triangles(mesh):
    """Unreal takes triangles only. The exporter could make them, but it writes them anew for every frame."""
    work = bmesh.new()
    work.from_mesh(mesh)
    bmesh.ops.triangulate(work, faces=work.faces, quad_method='SHORT_EDGE')
    work.to_mesh(mesh)
    work.free()


def export(name, takes, folder, fps, scratch):
    """Writes <folder>/<name>.abc from frame 0, in triangles, and returns the object that was written."""
    mesh, frames = joined(name, takes)
    scene = bpy.data.scenes.new(f'{name}-out')
    scene.render.fps = fps
    scene.frame_start, scene.frame_end = 0, len(frames) - 1
    obj = bpy.data.objects.new(name, mesh)
    scene.collection.objects.link(obj)
    obj.keyframe_insert('location', frame=0)  # the exporter leaves out moving objects that have no keys
    cache = os.path.join(scratch, f'{name}.pc2')
    write_points(cache, frames)
    mod = obj.modifiers.new('cache', 'MESH_CACHE')
    mod.cache_format, mod.filepath, mod.frame_start = 'PC2', cache, 0
    bpy.context.window.scene = scene
    temp, final = os.path.join(folder, f'{name}.part.abc'), os.path.join(folder, f'{name}.abc')
    bpy.ops.wm.alembic_export(filepath=temp, start=0, end=len(frames) - 1, uvs=True, normals=False, face_sets=True,
                              apply_subdiv=False, triangulate=False, as_background_job=False)
    os.replace(temp, final)
    mesh.calc_loop_triangles()
    print(f'[cast] {name}: {len(frames[0])} points, {len(mesh.loop_triangles)} triangles, {len(frames)} frames, '
          f'{os.path.getsize(final) / 1e6:.0f} MB, materials {", ".join(m.name for m in mesh.materials)}', flush=True)
    return obj
