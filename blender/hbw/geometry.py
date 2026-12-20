"""Mesh generators in plain Python: no bpy, so they are tested without Blender.

Every generator returns (vertices, faces): a list of (x, y, z) tuples and a list of index tuples
wound so that normals point outwards. Everything the scene shows is modelled here from simple
shapes; there are no downloaded assets.
"""

import math
import random

TAU = math.tau


def merge(*meshes):
    """Joins meshes into one, renumbering the faces."""
    verts, faces = [], []
    for v, f in meshes:
        base = len(verts)
        verts.extend(v)
        faces.extend(tuple(i + base for i in face) for face in f)
    return verts, faces


def drop_unused(verts, faces):
    """Removes vertices that no face uses."""
    used = sorted({i for face in faces for i in face})
    index = {old: new for new, old in enumerate(used)}
    return [verts[i] for i in used], [tuple(index[i] for i in face) for face in faces]


def moved(mesh, offset=(0, 0, 0), scale=(1, 1, 1)):
    v, f = mesh
    return [tuple(p[k] * scale[k] + offset[k] for k in range(3)) for p in v], f


def bounds(mesh):
    v, _ = mesh
    return tuple(min(p[k] for p in v) for k in range(3)), tuple(max(p[k] for p in v) for k in range(3))


def _rings_to_mesh(rings, cap_start=True, cap_end=True):
    """Joins closed rings of equal length, running bottom to top and anticlockwise from above."""
    n = len(rings[0])
    verts = [p for ring in rings for p in ring]
    faces = []
    for j in range(len(rings) - 1):
        for i in range(n):
            k = (i + 1) % n
            faces.append((j * n + i, j * n + k, (j + 1) * n + k, (j + 1) * n + i))
    if cap_start:
        faces.append(tuple(reversed(range(n))))
    if cap_end:
        faces.append(tuple(range((len(rings) - 1) * n, len(rings) * n)))
    return verts, faces


def lathe(profile, segments=40, depth=1.0, folds=0, fold_depth=0.0):
    """Revolves (radius, z) pairs, listed bottom to top. `depth` squashes y; folds ripple the hem."""
    low, high = profile[0][1], profile[-1][1]
    rings = []
    for r, z in profile:
        fade = 1 - (z - low) / (high - low) if high > low else 0
        ring = []
        for i in range(segments):
            a = TAU * i / segments
            rr = r * (1 + fold_depth * fade * fade * math.cos(folds * a))
            ring.append((rr * math.cos(a), rr * depth * math.sin(a), z))
        rings.append(ring)
    return _rings_to_mesh(rings)


def ellipsoid(center, radii, segments=24, rings=14, bump=None):
    """A sphere stretched to `radii`. `bump(direction)` scales the radius, for wool and leaves."""
    cx, cy, cz = center
    out = []
    # Tiny end rings stand in for poles, which keeps every ring the same length.
    for j in range(rings + 1):
        phi = -math.pi / 2 + math.pi * min(max(j / rings, 0.004), 0.996)
        ring = []
        for i in range(segments):
            a = TAU * i / segments
            d = (math.cos(phi) * math.cos(a), math.cos(phi) * math.sin(a), math.sin(phi))
            s = bump(d) if bump else 1.0
            ring.append((cx + d[0] * radii[0] * s, cy + d[1] * radii[1] * s, cz + d[2] * radii[2] * s))
        out.append(ring)
    return _rings_to_mesh(out)


def sphere_points(n, seed=0):
    """Evenly spread directions (a Fibonacci sphere), nudged by a seeded amount."""
    rng = random.Random(seed)
    golden = math.pi * (3 - math.sqrt(5))
    points = []
    for i in range(n):
        z = 1 - 2 * (i + 0.5) / n
        r = math.sqrt(1 - z * z)
        a = golden * i + rng.uniform(-0.25, 0.25)
        points.append((r * math.cos(a), r * math.sin(a), z))
    return points


def puff(center, radii, lobes=34, amount=0.2, seed=0, segments=64, rings=40):
    """A cloud-like lump: rounded lobes meeting in creases. Used for wool and foliage."""
    centres = sphere_points(lobes, seed)
    reach = 2.5 / math.sqrt(lobes)

    def bump(d):
        best = 0.0
        for c in centres:
            dot = d[0] * c[0] + d[1] * c[1] + d[2] * c[2]
            angle = math.acos(max(-1.0, min(1.0, dot)))
            best = max(best, 1 - (angle / reach) ** 2)
        return 1 + amount * math.sqrt(max(best, 0.0)) - amount / 2

    return ellipsoid(center, radii, segments, rings, bump)


def _unit(v):
    n = math.sqrt(sum(c * c for c in v)) or 1.0
    return tuple(c / n for c in v)


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def smooth_path(points, steps=6):
    """A Catmull-Rom curve through the points. Each point may carry extra values, such as a radius."""
    if len(points) < 3:
        return [tuple(p) for p in points]
    size = len(points[0])
    out = []
    for i in range(len(points) - 1):
        p0, p1, p2 = points[max(i - 1, 0)], points[i], points[i + 1]
        p3 = points[min(i + 2, len(points) - 1)]
        for s in range(steps):
            t = s / steps
            out.append(
                tuple(
                    0.5
                    * (
                        2 * p1[k]
                        + (p2[k] - p0[k]) * t
                        + (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * t * t
                        + (3 * p1[k] - p0[k] - 3 * p2[k] + p3[k]) * t * t * t
                    )
                    for k in range(size)
                )
            )
    out.append(tuple(points[-1]))
    return out


def tube(points, segments=12, steps=6):
    """A tube through (x, y, z, radius) points. The same number of points always gives the same
    topology, so two poses of one sleeve can be blended."""
    path = smooth_path(points, steps)
    rings = []
    side = None
    for i, p in enumerate(path):
        a, b = path[max(i - 1, 0)], path[min(i + 1, len(path) - 1)]
        along = _unit(tuple(b[k] - a[k] for k in range(3)))
        if side is None:
            helper = (0, 0, 1) if abs(along[2]) < 0.9 else (0, 1, 0)
            side = _unit(_cross(helper, along))
        else:  # carry the frame along the curve so the tube does not twist
            dot = sum(side[k] * along[k] for k in range(3))
            side = _unit(tuple(side[k] - dot * along[k] for k in range(3)))
        up = _cross(along, side)
        r = max(p[3], 0.0005)
        rings.append(
            [
                tuple(p[k] + r * (math.cos(TAU * s / segments) * side[k] + math.sin(TAU * s / segments) * up[k]) for k in range(3))
                for s in range(segments)
            ]
        )
    return _rings_to_mesh(rings)


def box(size, base=(0, 0, 0)):
    """A box standing on `base`."""
    w, d, h = size
    x, y, z = base
    ring = [(x - w / 2, y - d / 2), (x + w / 2, y - d / 2), (x + w / 2, y + d / 2), (x - w / 2, y + d / 2)]
    return _rings_to_mesh([[(a, b, z) for a, b in ring], [(a, b, z + h) for a, b in ring]])


def arc_sheet(rows, columns=28):
    """A sheet wrapped around the z axis and open at the front (+y). Each row is
    (radius_x, radius_y, y_offset, z, half_opening_deg), listed top to bottom. A row with no opening
    is joined at the front, so that it leaves no seam."""
    verts, faces = [], []
    closed = [row[4] == 0 for row in rows]
    for rx, ry, oy, z, opening in rows:
        start, end = 90 + opening, 450 - opening
        for i in range(columns + 1):
            a = math.radians(start + (end - start) * i / columns)
            verts.append((rx * math.cos(a), oy + ry * math.sin(a), z))
    n = columns + 1

    def at(j, i):
        return j * n + (0 if closed[j] and i == columns else i)

    for j in range(len(rows) - 1):
        for i in range(columns):
            faces.append((at(j, i), at(j + 1, i), at(j + 1, i + 1), at(j, i + 1)))
    return drop_unused(verts, faces)


def beard(center, radii, side_top=0.35, front_top=-0.3, length=1.3, columns=30, rows=10):
    """The lower part of a slightly larger head: from the ears, around the jaw, below the mouth."""
    cx, cy, cz = center
    rings = []
    for j in range(rows + 1):
        ring = []
        for i in range(columns):
            a = TAU * i / columns
            front = max(math.sin(a), 0.0) ** 1.5
            top = math.asin(side_top + (front_top - side_top) * front)
            phi = -math.pi / 2 * 0.99 + (top + math.pi / 2 * 0.99) * j / rows
            z = math.sin(phi) * radii[2]
            z *= 1 + (length - 1) * max(math.sin(a), 0.0) if z < 0 else 1
            ring.append((cx + math.cos(phi) * math.cos(a) * radii[0], cy + math.cos(phi) * math.sin(a) * radii[1], cz + z))
        rings.append(ring)
    return _rings_to_mesh(rings)


def on_ellipsoid(center, radii, x, z, lift=0.0):
    """The front (+y) surface point of an ellipsoid at a given x and z, for placing a face on a head."""
    u, w = (x - center[0]) / radii[0], (z - center[2]) / radii[2]
    y = math.sqrt(max(1 - u * u - w * w, 0.0))
    return (x, center[1] + y * radii[1] + lift, z)


def rock(seed, segments=18, rings=10):
    """A low boulder about 1 m across, sitting a little into the ground."""
    rng = random.Random(seed)
    dents = [(d, rng.uniform(0.72, 0.95)) for d in sphere_points(11, seed)]

    def bump(d):
        # Flat facets: the distance to the nearest cutting plane.
        return min([1.0] + [h / dot for c, h in dents if (dot := sum(d[k] * c[k] for k in range(3))) > 0.2])

    return ellipsoid((0, 0, 0.16), (0.5, 0.42, 0.34), segments, rings, bump)


def grass_tuft(seed, blades=6, height=0.22):
    rng = random.Random(seed)
    parts = []
    for i in range(blades):
        a = TAU * i / blades + rng.uniform(-0.4, 0.4)
        h = height * rng.uniform(0.6, 1.0)
        lean = h * rng.uniform(0.35, 0.8)
        x, y = math.cos(a), math.sin(a)
        parts.append(tube([(x * 0.02, y * 0.02, -0.04, 0.016), (x * lean * 0.4, y * lean * 0.4, h * 0.6, 0.012), (x * lean, y * lean, h, 0.001)], 5, 3))
    return merge(*parts)


# Flat shapes, drawn in the x-z plane facing -y. The light and the sticker's edge are made of these.


def flat(outline):
    """One flat polygon from (x, z) points given anticlockwise as seen from -y."""
    return [(x, 0.0, z) for x, z in outline], [tuple(range(len(outline)))]


def disc(radius, segments=72, center=(0, 0)):
    return flat([(center[0] + radius * math.cos(TAU * i / segments), center[1] + radius * math.sin(TAU * i / segments)) for i in range(segments)])


def flame(width, height, sway=0.12, segments=24):
    """A flame standing on z = 0: round below, with a tip that leans to one side."""
    right, left = [], []
    for i in range(segments + 1):
        s = i / segments
        half = width / 2 * math.sin(math.pi * min(s * 0.94 + 0.06, 1.0) ** 0.62) ** 0.9 if s < 1 else 0.0
        lean = sway * width * math.sin(s * math.pi * 1.5) * s
        right.append((lean + half, s * height))
        left.append((lean - half, s * height))
    return flat(right + left[-2::-1])


def column(foot, top, height, segments=20):
    """A shaft of light: `foot` wide on the ground with a rounded base, `top` wide above."""
    base = [(foot / 2 * math.cos(a), foot * 0.16 * math.sin(a)) for a in (math.pi + math.pi * i / segments for i in range(segments + 1))]
    return flat([*base, (top / 2, height), (-top / 2, height)])


def rays(count, inner, outer, width, alternate=0.6, sweep=TAU, start=0.0):
    """Tapered rays around the origin over `sweep` radians, every second one shorter."""
    parts = []
    for i in range(count):
        a = start + sweep * (i / count if sweep == TAU else i / (count - 1))
        far = outer if i % 2 == 0 else inner + (outer - inner) * alternate
        c, s = math.cos(a), math.sin(a)
        point = lambda r, w: (r * c - w * s, r * s + w * c)  # noqa: E731
        parts.append(flat([point(inner, -width / 2), point(far, 0), point(inner, width / 2)]))
    return merge(*parts)


def sparkle(radius, waist=0.2, points=4):
    """A star with `points` long points, for stars and the lights of the host."""
    outline = []
    for i in range(points * 2):
        a = TAU * i / (points * 2) + math.pi / 2
        r = radius if i % 2 == 0 else radius * waist
        outline.append((r * math.cos(a), r * math.sin(a)))
    return flat(outline)


def cloud_outline(width, height, lobe=0.2, depth=0.04, corner=0.26, grow=0.0, samples=1440):
    """The edge of a die-cut sticker: a rounded rectangle `width` by `height` whose edge is a row of
    rounded lobes that touch that size. `grow` moves the whole edge outwards, for the white border."""
    w, h = width / 2 - depth, height / 2 - depth
    straight = [2 * (h - corner), 2 * (w - corner)] * 2
    turn = math.pi / 2 * corner
    total = sum(straight) + 4 * turn
    lobes = 2 * round(total / lobe / 2)
    # Corner centres and the direction of travel along the side before each corner, anticlockwise.
    corners = [(w - corner, h - corner), (corner - w, h - corner), (corner - w, corner - h), (w - corner, corner - h)]
    out = []
    for i in range(samples):
        s = along = total * i / samples
        for k in range(4):
            normal = math.pi / 2 * k
            cx, cz = corners[k]
            if s < straight[k]:
                back = straight[k] - s
                x = cx + corner * math.cos(normal) + back * math.sin(normal)
                z = cz + corner * math.sin(normal) - back * math.cos(normal)
                break
            s -= straight[k]
            if s < turn:
                normal += s / corner
                x, z = cx + corner * math.cos(normal), cz + corner * math.sin(normal)
                break
            s -= turn
        push = depth * abs(math.sin(math.pi * lobes * along / total)) ** 0.75 + grow
        out.append((x + push * math.cos(normal), z + push * math.sin(normal)))
    return out


def band(inner, outer):
    """A flat band between two outlines with the same number of points."""
    n = len(inner)
    verts = [(x, 0.0, z) for x, z in inner] + [(x, 0.0, z) for x, z in outer]
    return verts, [(i, n + i, n + (i + 1) % n, (i + 1) % n) for i in range(n)]
