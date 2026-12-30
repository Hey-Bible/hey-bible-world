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
    """Revolves (radius, z) pairs, listed bottom to top. `depth` squashes y; folds ripple the hem. A rippled hem is
    closed with triangles around a point in its middle, because `fans` can only cut faces that bulge outward."""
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
    verts, faces = _rings_to_mesh(rings, cap_start=not folds)
    if folds:
        faces += [((i + 1) % segments, i, len(verts)) for i in range(segments)]
        verts.append((0.0, 0.0, low))
    return verts, faces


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


def blade(base, tip, width, bend=0.3, steps=4):
    """One flat, tapering blade of grass from `base` to `tip`, bulging upwards on the way."""
    (x0, y0, z0), (x1, y1, z1) = base, tip
    dx, dy = x1 - x0, y1 - y0
    n = math.hypot(dx, dy) or 1.0
    side = (-dy / n, dx / n)
    verts = []
    for i in range(steps):
        t = i / steps
        rise = t + bend * t * (1 - t)
        half = width / 2 * (1 - t) ** 0.6 * (0.7 + 0.6 * math.sin(math.pi * min(t + 0.2, 1)))
        x, y, z = x0 + dx * t * t, y0 + dy * t * t, z0 + (z1 - z0) * rise
        verts += [(x - side[0] * half, y - side[1] * half, z), (x + side[0] * half, y + side[1] * half, z)]
    verts.append(tip)
    faces = [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(steps - 1)]
    faces.append((2 * steps - 2, 2 * steps - 1, 2 * steps))
    return verts, faces


def grass_tuft(seed, blades=7, height=0.22):
    """A fan of broad blades."""
    rng = random.Random(seed)
    parts = []
    for i in range(blades):
        a = TAU * i / blades + rng.uniform(-0.4, 0.4)
        h = height * rng.uniform(0.55, 1.0)
        lean = h * rng.uniform(0.25, 0.75)
        x, y = math.cos(a), math.sin(a)
        parts.append(blade((x * 0.015, y * 0.015, -0.03), (x * lean, y * lean, h), height * 0.13))
    return merge(*parts)


def leaf(at, along, across, length, width):
    """A flat, pointed leaf from `at`, growing `along`."""
    def point(t, w):
        return tuple(at[k] + along[k] * length * t + across[k] * width * w for k in range(3))

    return [point(0, 0), point(0.3, -0.45), point(0.65, -0.42), point(1, 0), point(0.65, 0.42), point(0.3, 0.45)], [(0, 1, 2, 3, 4, 5)]


def foliage(crowns, per_crown, length, seed):
    """Leaves over the surface of some (x, y, z, radius) crowns. Returns the mesh and, for each
    vertex, the direction out of its crown: lit with those, a crown shades as one soft shape."""
    rng = random.Random(seed)
    parts, normals = [], []
    for cx, cy, cz, r in crowns:
        for d in sphere_points(per_crown, rng.randrange(9999)):
            if any(math.dist((cx + d[0] * r, cy + d[1] * r, cz + d[2] * r * 0.8), c[:3]) < c[3] * 0.72 for c in crowns if c[:3] != (cx, cy, cz)):
                continue
            swing = [rng.uniform(-0.9, 0.9) for _ in range(3)]
            along = _unit(tuple(d[k] * 0.75 + swing[k] for k in range(3)))
            across = _unit(_cross(along, tuple(d[k] + 0.2 * swing[k - 1] for k in range(3))))
            reach = r * rng.uniform(0.86, 1.02)
            at = (cx + d[0] * reach, cy + d[1] * reach, cz + d[2] * reach * 0.8)
            size = length * rng.uniform(0.75, 1.2)
            parts.append(leaf(at, along, across, size, size * 0.36))
            normals += [d] * 6
    return merge(*parts), normals


def hand(side):
    """An open hand: fingers up, palm toward +y, thumb toward the body. `side` is 1 for the +x hand."""
    parts = [ellipsoid((0, 0, 0.022), (0.042, 0.023, 0.05), 18, 12)]
    for k, (x, top) in enumerate(((-0.03, 0.094), (-0.0105, 0.108), (0.0105, 0.105), (0.03, 0.088))):
        x, spread = -side * x, -side * x * 1.25
        parts.append(tube([(x, 0, 0.035, 0.0118), (x * 1.08, 0.003, 0.068, 0.0122), (spread, 0.007, top, 0.0095)], 10, 4))
    parts.append(tube([(-side * 0.026, 0.004, 0.0, 0.0155), (-side * 0.052, 0.01, 0.027, 0.014), (-side * 0.063, 0.012, 0.052, 0.0095)], 10))
    return merge(*parts)


def fist():
    """A closed hand around something upright, its fingers across the front (+y)."""
    knuckles = [ellipsoid((0.004, 0.036, -0.036 + 0.024 * k), (0.044, 0.024, 0.0135), 14, 8) for k in range(4)]
    return merge(ellipsoid((0, 0, 0), (0.046, 0.044, 0.054), 18, 12), *knuckles)


def soft_normals(mesh, center, radii, keep=0.4):
    """Normals part way between a lumpy surface's own and those of the smooth shape under it, so
    that wool shades as one soft form and still shows its curls."""
    verts, faces = mesh
    own = [[0.0, 0.0, 0.0] for _ in verts]
    for face in faces:
        if len(face) != 4:
            continue
        a, b, c, d = (verts[i] for i in face)
        n = _cross(tuple(c[k] - a[k] for k in range(3)), tuple(d[k] - b[k] for k in range(3)))
        for i in face:
            for k in range(3):
                own[i][k] += n[k]
    out = []
    for p, n in zip(verts, own):
        n = _unit(n)
        smooth = _unit(tuple((p[k] - center[k]) / radii[k] ** 2 for k in range(3)))
        out.append(_unit(tuple(keep * n[k] + (1 - keep) * smooth[k] for k in range(3))))
    return out


def star_light(width, height, center=0.0, pinch=0.6, segments=96):
    """A four-pointed light, `width` by `height`, with sides that curve inwards to soft points."""
    power = 2 / pinch
    outline = []
    for i in range(segments):
        a = TAU * i / segments
        c, s = math.cos(a), math.sin(a)
        outline.append((math.copysign(abs(c) ** power, c) * width / 2, center + math.copysign(abs(s) ** power, s) * height / 2))
    return flat(outline)


def lathe_point(profile, angle, z, depth=1.0, folds=0, fold_depth=0.0, lift=0.0):
    """The point on a lathe's surface at an angle (radians from +x) and a height."""
    low, high = profile[0][1], profile[-1][1]
    for (r0, z0), (r1, z1) in zip(profile, profile[1:]):
        if z0 <= z <= z1:
            r = r0 + (r1 - r0) * ((z - z0) / (z1 - z0) if z1 > z0 else 0)
            break
    else:
        raise ValueError(f"height {z} is outside the profile")
    fade = 1 - (z - low) / (high - low)
    r = r * (1 + fold_depth * fade * fade * math.cos(folds * angle)) + lift
    return r * math.cos(angle), r * depth * math.sin(angle), z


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


def cloud(seed, width=1.0, lobes=6):
    """A flat-bottomed storybook cloud, `width` wide, standing on z = 0."""
    rng = random.Random(seed)
    parts = []
    for i in range(lobes):
        t = (i + 0.5) / lobes
        r = width * (0.09 + 0.13 * math.sin(math.pi * t)) * rng.uniform(0.85, 1.2)
        x, z = width * (t - 0.5) * 0.7, r * rng.uniform(0.3, 0.7)
        verts, faces = disc(r, 40, (x, z))
        parts.append(([(vx, 0.0, max(vz, 0.0)) for vx, _, vz in verts], faces))
    foot = width * 0.045
    ends = [disc(foot, 24, (sx * width * 0.47, foot)) for sx in (-1, 1)]
    return merge(*parts, *ends, flat([(-width * 0.47, 0), (width * 0.47, 0), (width * 0.47, 2 * foot), (-width * 0.47, 2 * foot)]))


def sprig(pairs=5, length=1.0, bend=0.25, swell=1.0):
    """A botanical sprig growing up from the origin. Returns (stem, leaves). `swell` fattens it, for
    the white edge behind it."""
    path = [(bend * (t / 12) ** 2 * length, t / 12 * length) for t in range(13)]
    left = [(x - 0.012 * swell**2 * length * (1 - i / 14), z) for i, (x, z) in enumerate(path)]
    right = [(x + 0.012 * swell**2 * length * (1 - i / 14), z) for i, (x, z) in enumerate(path)]
    stem = flat(right + left[::-1])
    leaves = []
    for i in range(pairs + 1):
        t = 0.22 + 0.78 * i / pairs
        x, z = bend * t * t * length, t * length
        tilt = math.atan2(2 * bend * t, 1)
        for side in ((-1, 1) if i < pairs else (0,)):
            a = tilt + side * 0.85
            along, across = (math.sin(a), 0, math.cos(a)), (math.cos(a), 0, -math.sin(a))
            size = length * (0.34 - 0.13 * t)
            back = size * (swell - 1) * 0.35
            v, f = leaf((x - along[0] * back, 0, z - along[2] * back), along, across, size + 2 * back, size * 0.4 * swell)
            leaves.append((v, [tuple(reversed(f[0]))]))
    return stem, merge(*leaves)


def cloud_outline(width, height, lobe=0.2, depth=0.04, corner=0.26, grow=0.0, samples=1440, seed=3):
    """The edge of a die-cut sticker: a rounded rectangle whose edge is a row of rounded lobes of
    uneven width, as if cut by hand, that stay inside `width` by `height`. `grow` moves the whole
    edge outwards, for the white border."""
    w, h = width / 2 - depth, height / 2 - depth
    straight = [2 * (h - corner), 2 * (w - corner)] * 2
    turn = math.pi / 2 * corner
    total = sum(straight) + 4 * turn
    rng = random.Random(seed)
    widths = [rng.uniform(0.6, 1.45) for _ in range(round(total / lobe))]
    ends, reached = [], 0.0
    for part in widths:
        reached += part / sum(widths) * total
        ends.append(reached)
    ends[-1] = total
    # Corner centres and the direction of travel along the side before each corner, anticlockwise.
    corners = [(w - corner, h - corner), (corner - w, h - corner), (corner - w, corner - h), (w - corner, corner - h)]
    out = []
    current = 0
    for i in range(samples):
        s = along = total * i / samples
        while along > ends[current]:
            current += 1
        begin = ends[current - 1] if current else 0.0
        across = (along - begin) / (ends[current] - begin)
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
        push = depth * (widths[current] / 1.45) * math.sin(math.pi * across) ** 0.6 + grow
        out.append((x + push * math.cos(normal), z + push * math.sin(normal)))
    return out


def band(inner, outer):
    """A flat band between two outlines with the same number of points."""
    n = len(inner)
    verts = [(x, 0.0, z) for x, z in inner] + [(x, 0.0, z) for x, z in outer]
    return verts, [(i, n + i, n + (i + 1) % n, (i + 1) % n) for i in range(n)]


def fans(faces):
    """Cuts faces with more than four corners into triangles, always in the same way. Such faces have to
    bulge outward all round, as the ends of tubes do; `lathe` closes a rippled hem itself. Left whole, the Alembic writer
    cuts them anew in every frame as the tube bends."""
    cut = []
    for face in faces:
        if len(face) <= 4:
            cut.append(face)
            continue
        cut += [(face[0], face[k], face[k + 1]) for k in range(1, len(face) - 1)]
    return cut
