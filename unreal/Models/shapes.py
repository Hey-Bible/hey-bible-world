"""Noise, simple meshes and a small GLB writer. Needs only numpy, so it can be tested without Blender.

Everything is in metres with x east, y north and z up.
"""
import json
import math
import struct

import numpy as np


def _hash(ix, iy, seed):
    n = (ix.astype(np.int64) * 374761393 + iy.astype(np.int64) * 668265263 + seed * 1442695041) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFF) / 0xFFFF


def noise(x, y, seed=0):
    """Smooth noise from 0 to 1 with a feature size of 1. The same input always gives the same value."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    ix, iy = np.floor(x), np.floor(y)
    fx, fy = x - ix, y - iy
    fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    top = _hash(ix, iy, seed) * (1 - fx) + _hash(ix + 1, iy, seed) * fx
    bottom = _hash(ix, iy + 1, seed) * (1 - fx) + _hash(ix + 1, iy + 1, seed) * fx
    return top * (1 - fy) + bottom * fy


def fbm(x, y, seed=0, octaves=4):
    """Layered noise from 0 to 1."""
    total, weight = 0.0, 0.0
    for o in range(octaves):
        total = total + noise(np.asarray(x) * 2**o, np.asarray(y) * 2**o, seed + o) / 2**o
        weight += 1 / 2**o
    return total / weight


def smoothstep(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def graded_axis(half_fine, step, growth, reach):
    """Grid lines from -reach to reach: `step` apart in the middle, then growing by `growth` each time."""
    out = list(np.arange(0, half_fine + step / 2, step))
    gap = step
    while out[-1] < reach:
        gap *= growth
        out.append(min(out[-1] + gap, reach))
    out = np.array(out)
    return np.concatenate([-out[:0:-1], out])


def grid_faces(rows, cols, keep=None):
    """Triangles of a grid whose rows run north to south and columns west to east, facing up."""
    i = np.arange(rows * cols, dtype=np.uint32).reshape(rows, cols)
    a, b, c, d = i[:-1, :-1], i[:-1, 1:], i[1:, :-1], i[1:, 1:]
    quads = np.stack([a, c, d, a, d, b], -1)
    if keep is not None:
        quads = quads[keep]
    return quads.reshape(-1, 3)


def with_skirt(drop, verts, faces, *extras):
    """Hangs a strip `drop` metres down from every open edge.

    Seen from far off, Unreal simplifies two meshes that meet at a seam in different ways. The strip hides the
    gap. It takes the normals and masks of the edge above it, so it looks like more of the same ground.
    """
    faces = np.asarray(faces, np.int64)
    edges = np.concatenate([faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 0]]])
    low, high = edges.min(1), edges.max(1)
    _, first, count = np.unique(low * len(verts) + high, return_index=True, return_counts=True)
    rim = edges[first[count == 1]]
    top, index = np.unique(rim, return_inverse=True)
    a, b = rim.T
    c, d = index.reshape(-1, 2).T + len(verts)
    hung = verts[top] - [0, 0, drop]
    faces = np.concatenate([faces, np.stack([a, c, b], -1), np.stack([b, c, d], -1)])
    return (np.concatenate([verts, hung]), faces, *[np.concatenate([e, e[top]]) for e in extras])


def merge(parts):
    """Joins (verts, faces) pairs into one."""
    verts, faces, base = [], [], 0
    for v, f in parts:
        verts.append(np.asarray(v, float))
        faces.append(np.asarray(f, np.int64) + base)
        base += len(v)
    return np.concatenate(verts), np.concatenate(faces)


def box(x0, y0, z0, x1, y1, z1):
    v = np.array([(x, y, z) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)], float)
    f = np.array([(0, 2, 1), (1, 2, 3), (4, 5, 6), (5, 7, 6), (0, 1, 4), (1, 5, 4), (2, 6, 3), (3, 6, 7), (0, 4, 2), (2, 4, 6), (1, 3, 5), (3, 7, 5)])
    flat = v[f].reshape(-1, 3)  # hard edges
    return flat, np.arange(len(flat)).reshape(-1, 3)


def compact(verts, faces, *extras):
    """Drops vertices no face uses. Extra per-vertex arrays are cut the same way."""
    used, index = np.unique(faces, return_inverse=True)
    return (verts[used], index.reshape(-1, 3), *[e[used] for e in extras])


def normals(verts, faces):
    p = verts[faces]
    n = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    out = np.zeros_like(verts, dtype=float)
    for k in range(3):
        np.add.at(out, faces[:, k], n)
    length = np.linalg.norm(out, axis=1, keepdims=True)
    return out / np.where(length > 0, length, 1)


def tube(path, radii, segments=9, twist=0.0, ridges=0.0, seed=0):
    """A tube along `path`, with optional ridges that wind around it like an old olive trunk."""
    path = np.asarray(path, float)
    along = np.gradient(path, axis=0)
    along /= np.linalg.norm(along, axis=1, keepdims=True)
    side = np.cross(along, [0.31, 0.95, 0.05])
    side /= np.linalg.norm(side, axis=1, keepdims=True)
    up = np.cross(along, side)
    angle = np.linspace(0, 2 * math.pi, segments, endpoint=False)
    rings = []
    for k, (p, r) in enumerate(zip(path, radii)):
        a = angle + twist * k
        bump = 1 + ridges * (np.sin(angle * 4 + seed) + 0.6 * np.sin(angle * 7 + 2 * seed + k * 0.3))
        rings.append(p + (np.cos(a) * bump)[:, None] * side[k] * r + (np.sin(a) * bump)[:, None] * up[k] * r)
    verts = np.concatenate(rings)
    faces = []
    for k in range(len(path) - 1):
        for s in range(segments):
            a, b = k * segments + s, k * segments + (s + 1) % segments
            c, d = a + segments, b + segments
            faces += [(a, c, b), (b, c, d)]
    return verts, np.array(faces)


def rock(seed, rings=22, segments=34):
    """A weathered limestone boulder about 1 m across."""
    rng = np.random.default_rng(seed)
    lat = np.linspace(0, math.pi, rings)
    lon = np.linspace(0, 2 * math.pi, segments, endpoint=False)
    la, lo = np.meshgrid(lat, lon, indexing='ij')
    d = np.stack([np.sin(la) * np.cos(lo), np.sin(la) * np.sin(lo), np.cos(la)], -1).reshape(-1, 3)
    r = np.full(len(d), 1.0)
    for _ in range(11):  # flat faces, as if split along joints
        n = rng.normal(size=3)
        n /= np.linalg.norm(n)
        r = np.minimum(r, rng.uniform(0.62, 0.95) / np.maximum(d @ n, 1e-3))
    r *= 0.94 + 0.12 * fbm(d[:, 0] * 3 + seed, d[:, 1] * 3 + d[:, 2] * 2, seed)
    verts = d * r[:, None] * [0.55, 0.45, 0.36] + [0, 0, 0.1]
    faces = []
    for i in range(rings - 1):
        for j in range(segments):
            a, b = i * segments + j, i * segments + (j + 1) % segments
            faces += [(a, a + segments, b), (b, a + segments, b + segments)]
    return verts, np.array(faces)


def write_glb(path, name, parts):
    """Writes one mesh. `parts` lists (material, verts, faces, normals, uv0 or None, uv1 or None)."""
    blob, views, accessors, primitives, materials = bytearray(), [], [], [], []

    def add(array, kind, component, target, bounds=False):
        views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": array.nbytes, "target": target})
        accessor = {"bufferView": len(views) - 1, "componentType": component, "count": len(array), "type": kind}
        if bounds:
            accessor |= {"min": array.min(0).tolist(), "max": array.max(0).tolist()}
        accessors.append(accessor)
        blob.extend(array.tobytes())
        return len(accessors) - 1

    def y_up(a):
        return np.ascontiguousarray(np.stack([a[:, 0], a[:, 2], -a[:, 1]], -1).astype('<f4'))

    for material, verts, faces, norms, *uvs in parts:
        attributes = {"POSITION": add(y_up(verts), "VEC3", 5126, 34962, True), "NORMAL": add(y_up(norms), "VEC3", 5126, 34962)}
        for k, uv in enumerate(uv for uv in uvs if uv is not None):
            attributes[f"TEXCOORD_{k}"] = add(np.ascontiguousarray(uv.astype('<f4')), "VEC2", 5126, 34962)
        index = np.ascontiguousarray(np.asarray(faces).astype('<u4')).reshape(-1)
        materials.append({"name": material})
        primitives.append({"attributes": attributes, "indices": add(index, "SCALAR", 5125, 34963), "material": len(materials) - 1})
    doc = {
        "asset": {"version": "2.0", "generator": "hey-bible-world"}, "scene": 0, "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0, "name": name}], "meshes": [{"name": name, "primitives": primitives}],
        "materials": materials, "accessors": accessors, "bufferViews": views, "buffers": [{"byteLength": len(blob)}],
    }
    text = json.dumps(doc).encode()
    text += b' ' * (-len(text) % 4)
    with open(path, 'wb') as f:
        f.write(struct.pack('<4sII', b'glTF', 2, 28 + len(text) + len(blob)))
        f.write(struct.pack('<I4s', len(text), b'JSON') + text)
        f.write(struct.pack('<I4s', len(blob), b'BIN\0') + blob)
