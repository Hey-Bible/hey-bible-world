"""Builds the land from Nazareth to Bethlehem, its villages and both roads.

    <Blender's own python3> unreal/Models/journey.py [land villages roads extras layout shots]

Needs numpy only. Reads build/unreal/journey (from `bun run unreal:journey`), writes models/*.glb,
layout.json and shots.json there. Houses, trees, rocks and grass are the models of build.py.

The places, the heights, and what the sources say about the roads are data. The rest is staging.
"""
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from country import HALF_M, ROAD_HALF_M, STORY_ROAD_HALF_M, TUCK_M, Country, Patch, distance_to_path, dryness, resample  # noqa: E402
from land import TRACK  # noqa: E402
import temple  # noqa: E402
from shapes import box, compact, fbm, graded_axis, grid_faces, merge, normals, smoothstep, tube, with_skirt, write_glb  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(HERE))
DATA = os.path.join(ROOT, 'build', 'unreal', 'journey')
OUT = os.path.join(DATA, 'models')
BLOCK = 1160  # cells along one side of a block of land
SKIRT_M = 90.0
BEYOND_M = 60000  # how far the land is carried on past the edge of the data, for the horizon
RIVER_HALF_M = 45.0  # it runs in under the banks
HOUSE_RADIUS = [4.4, 5.6, 6.2, 5.4, 3.8, 7.2]
HOUSE_SHARE = [0.24, 0.2, 0.18, 0.14, 0.14, 0.10]
TEMPLE_KEEP = (140.0, 230.0)  # nothing is scattered here. The temple is a little larger: `clear_site` takes away the rest, so that every other place stays as it was


def slug(stop):
    return stop['place'].split('.')[1].replace('-', '_')


def up(gx, gy):
    n = np.stack([-gx, -gy, np.ones_like(gx)], -1).reshape(-1, 3)
    return n / np.linalg.norm(n, axis=1, keepdims=True)


def pair(a, b):
    return np.stack([np.broadcast_to(a, np.shape(b)) if np.ndim(a) == 0 else a, np.broadcast_to(b, np.shape(a)) if np.ndim(b) == 0 else b], -1).reshape(-1, 2)


def patches(country):
    for stop in country.info['stops']:
        yield Patch(country, stop, [TRACK] if stop['place'] == 'place.bethlehem-judah' else ())


def green_belt(country):
    """How near each sample of the country is to the river: 1 on its banks, 0 from 400 m away."""
    best = np.full(country.h.shape, 1e9)
    reach = 14
    for x, y in country.river[::2]:
        i, j = round((country.north - y) / country.step), round((x - country.west) / country.step)
        rows, cols = slice(max(0, i - reach), i + reach + 1), slice(max(0, j - reach), j + reach + 1)
        gaps = np.hypot(country.x[cols][None, :] - x, country.y[rows][:, None] - y)
        best[rows, cols] = np.minimum(best[rows, cols], gaps)
    return 1 - smoothstep(120, 400, best)


def tuck_under(country):
    """How far the open land is lowered under each village patch."""
    down = np.zeros(country.h.shape)
    n = round(HALF_M / country.step)
    inside = n - np.maximum(*np.abs(np.mgrid[-n:n + 1, -n:n + 1]))
    for patch in patches(country):
        i, j = round((country.north - patch.y0) / country.step), round((patch.x0 - country.west) / country.step)
        down[i - n:i + n + 1, j - n:j + n + 1] = TUCK_M[np.minimum(inside, len(TUCK_M) - 1)]
    return down


def land(country):
    """The open land in blocks. Blocks overlap, and run on under the village patches."""
    x, y = np.meshgrid(country.x, country.y)
    belt = green_belt(country)
    dgy, dgx = np.gradient(country.h, country.y, country.x)
    heights = country.h - tuck_under(country)
    rows, cols = heights.shape[0] - 1, heights.shape[1] - 1
    over = len(TUCK_M) - 1
    for a, i0 in enumerate(range(0, rows, BLOCK)):
        for b, j0 in enumerate(range(0, cols, BLOCK)):
            i1, j1 = min(i0 + BLOCK, rows), min(j0 + BLOCK, cols)
            r, c = np.arange(max(i0 - over, 0), min(i1 + over, rows) + 1), np.arange(max(j0 - over, 0), min(j1 + over, cols) + 1)
            cut = slice(r[0], r[-1] + 1), slice(c[0], c[-1] + 1)
            outside = np.maximum(np.maximum(i0 - r, r - i1).clip(0)[:, None], np.maximum(j0 - c, c - j1).clip(0)[None, :])
            bx, by, bh = x[cut], y[cut], heights[cut] - TUCK_M[outside]
            # Pivots are whole multiples of 30 m apart, so textures meet at the seams.
            px, py = bx[0, bx.shape[1] // 2], by[by.shape[0] // 2, 0]
            verts = np.stack([bx - px, by - py, bh], -1).reshape(-1, 3)
            water = (country.water[cut] > 0).astype(float)
            name = f'country_{a}_{b}'
            write_glb(os.path.join(OUT, f'{name}.glb'), name, [
                ('Land', verts, grid_faces(*bh.shape), up(dgx[cut], dgy[cut]), pair(0.0, 0 * bh), pair(0 * bh, water), pair(dryness(bx, by, country.h[cut]), belt[cut]))])
            yield name, px, py
            print(f'{name}: {2 * (len(r) - 1) * (len(c) - 1)} triangles', flush=True)
    yield from beyond(country)


def beyond(country):
    """Past the edge of the data the land is carried on, flatter and flatter. It is only there for the horizon."""
    out = np.concatenate([[0], np.geomspace(300, BEYOND_M, 14)])
    h, w = country.h, country.water > 0

    def soft(line):
        wide = np.ones(301) / 301
        return np.convolve(np.pad(line, 150, mode='edge'), wide, 'valid')

    sides = {
        'west': (h[:, 0], w[:, 0], lambda d, s: (country.x[0] - d, s), country.y, False),
        'east': (h[:, -1], w[:, -1], lambda d, s: (country.x[-1] + d, s), country.y, True),
        'north': (h[0], w[0], lambda d, s: (s, country.y[0] + d), country.x, True),
        'south': (h[-1], w[-1], lambda d, s: (s, country.y[-1] - d), country.x, False),
    }
    for name, (line, wet, where, along, flip) in sides.items():
        s = np.concatenate([[along[0] + math.copysign(BEYOND_M, along[0] - along[-1])], along, [along[-1] - math.copysign(BEYOND_M, along[0] - along[-1])]])
        line, wet = np.pad(line, 1, mode='edge'), np.pad(wet.astype(float), 1, mode='edge')
        far = soft(line)
        t = smoothstep(0, 9000, out)[:, None]
        heights = line * (1 - t) + far * t
        water = np.repeat(wet[None], len(out), 0)
        if name == 'west':  # the sea is a few kilometres past the edge
            shore = smoothstep(3000, 14000, out)[:, None]
            heights = heights * (1 - shore)
            water = np.maximum(water, (heights < 1.0).astype(float))
        px, py = where(out[:, None], s[None, :])
        px, py = np.broadcast_to(px, heights.shape), np.broadcast_to(py, heights.shape)
        verts = np.stack([px, py, heights], -1).reshape(-1, 3)
        faces = grid_faces(*heights.shape)
        n = normals(verts, faces)
        if n[:, 2].mean() < 0:
            faces, n = faces[:, ::-1], -n
        label = f'beyond_{name}'
        write_glb(os.path.join(OUT, f'{label}.glb'), label, [
            ('Land', *with_skirt(SKIRT_M, verts, faces, n, pair(0.0, 0 * heights), pair(0 * heights, water), pair(dryness(px, py, heights), 0 * heights)))])
        yield label, 0.0, 0.0


def patch_axis():
    """Fine in the middle, out to the rim, and then the part that is tucked under the open land."""
    rim = HALF_M + 30.0 * np.arange(1, len(TUCK_M))
    return np.concatenate([-rim[::-1], graded_axis(420, 1.4, 1.022, HALF_M), rim])


def patch_ground(patch):
    axis = patch_axis()
    x, y = np.meshgrid(patch.x0 + axis, patch.y0 + axis[::-1])
    return axis, x, y, patch.ground(x, y)


def village_land(country, patch, ground):
    axis, x, y, (h, wall, track, village) = ground
    gy, gx = np.gradient(h, axis[::-1], axis)
    dgy, dgx = np.gradient(country.h, country.y, country.x)
    rim = smoothstep(HALF_M - 120, HALF_M, np.maximum(np.abs(x - patch.x0), np.abs(y - patch.y0)))
    i, j, fr, fc = country.cell(x, y)
    for own, wide in ((gx, dgx), (gy, dgy)):  # at the rim, shade as the country does
        around = (wide[i, j] * (1 - fc) + wide[i, j + 1] * fc) * (1 - fr) + (wide[i + 1, j] * (1 - fc) + wide[i + 1, j + 1] * fc) * fr
        own[:] = own * (1 - rim) + around * rim
    verts = np.stack([x - patch.x0, y - patch.y0, h], -1).reshape(-1, 3)
    name = f'ground_{slug(patch.stop)}'
    write_glb(os.path.join(OUT, f'{name}.glb'), name, [
        ('Land', verts, grid_faces(*h.shape), up(gx, gy), pair(wall, track), pair(village, 0 * h), pair(patch.dry(x, y), 0 * h))])
    return name, patch.x0, patch.y0


def ribbon(country, path, half, edge, lift):
    """A strip laid on the country mesh. `edge` is how much wider than `half` it runs out to nothing."""
    along = np.gradient(path, axis=0)
    along /= np.linalg.norm(along, axis=1, keepdims=True) + 1e-9
    side = np.stack([along[:, 1], -along[:, 0]], -1)  # to the right
    offsets = np.array([-half - edge, -half, 0, half, half + edge])
    mask = np.array([0.0, 1, 1, 1, 0])
    x = path[:, None, 0] + side[:, None, 0] * offsets
    y = path[:, None, 1] + side[:, None, 1] * offsets
    h = country.on_mesh(x, y) + lift * np.array([0, 1, 1, 1, 0])
    return x, y, h, np.broadcast_to(mask, x.shape)


def roads(country):
    """Roads and river on the open land. Inside a patch the road is worn into the ground itself.

    They lie a little above the ground, or the land would poke through where Unreal simplifies it.
    """
    middles = [(p.x0, p.y0) for p in patches(country)]
    dgy, dgx = np.gradient(country.h, country.y, country.x)
    jobs = [(f'road_{k}', p, ROAD_HALF_M * 0.8, 1.2, 0.5, True) for k, p in country.roads.items()]
    jobs += [(f'road_story_{k}', p, STORY_ROAD_HALF_M, 1.5, 1.2, True) for k, p in country.roads.items()]
    # On the map level, seen from 100 km up, only a very wide line shows.
    jobs += [(f'road_map_{k}', resample(p, 60.0), 380.0, 1.0, 40.0, False) for k, p in country.roads.items()]
    jobs.append(('river', country.river, RIVER_HALF_M, 1.0, 0.0, False))
    for name, path, half, edge, lift, is_road in jobs:
        x, y, h, mask = ribbon(country, path, half, edge, lift)
        if name == 'river':  # flat from bank to bank, in the bed that was cut for it
            h, mask = np.repeat(country.river_h[:, None], x.shape[1], 1), np.ones(x.shape)
        inside = np.zeros(len(path), bool)
        for a, b in middles if is_road else ():
            inside |= np.maximum(np.abs(path[:, 0] - a), np.abs(path[:, 1] - b)) < HALF_M - 1
        faces = grid_faces(*x.shape, np.repeat(~(inside[:-1] & inside[1:])[:, None], 4, 1))
        i, j, _, _ = country.cell(x, y)
        px, py = (round(v / 30) * 30.0 for v in path[len(path) // 2])
        verts = np.stack([x - px, y - py, h], -1).reshape(-1, 3)
        if normals(verts, faces)[:, 2].mean() < 0:
            faces = faces[:, ::-1]
        zero = 0 * h
        v, f, vn, u0, u1, u2 = compact(verts, faces, up(dgx[i, j], dgy[i, j]), pair(zero, mask if is_road else zero),
                                       pair(zero, mask if name == 'river' else zero), pair(dryness(x, y, h), zero + 1 if name == 'river' else zero))
        write_glb(os.path.join(OUT, f'{name}.glb'), name, [('Land', v, f, vn, u0, u1, u2)])
        yield name, px, py


def temple_place(country):
    """The middle of the temple platform, from place.jerusalem-temple, and the height of its top."""
    x, y = country.info['temple']
    a, b = np.meshgrid(np.linspace(-1, 1, 15) * temple.HALF[0], np.linspace(-1, 1, 23) * temple.HALF[1])
    return x, y, float(country.on_mesh(x + a, y + b).max()) + 1.0


def extras(country):
    """What only one place needs: Jerusalem's wall and Jericho's palms."""
    wall = merge([box(-6.5, -1.6, -14, 6.5, 1.6, 9), *(box(x, -1.6, 9, x + 1.2, -0.9, 10.3) for x in (-6, -3.6, -1.2, 1.2, 3.6))])
    write_glb(os.path.join(OUT, 'wall.glb'), 'wall', [('Ashlar', *wall, normals(*wall))])
    tower = box(-5, -5, -16, 5, 5, 15)
    write_glb(os.path.join(OUT, 'tower.glb'), 'tower', [('Ashlar', *tower, normals(*tower))])
    for k in range(2):
        palm(k)


def palm(index):
    """A date palm: a ringed trunk and a head of arching fronds."""
    rng = np.random.default_rng(70 + index)
    height = 9.0 + 2 * index
    s = np.linspace(0, 1, 24)
    lean = rng.normal(size=2) * 0.7
    path = np.stack([lean[0] * s**2, lean[1] * s**2, -0.4 + (height + 0.4) * s], -1)
    trunk = tube(path, 0.24 - 0.05 * s + 0.02 * (np.arange(24) % 2), 10, 0.3, 0.06, index)
    fine, broad = [], []
    for k in range(34):
        turn, rise = k * 2.4 + rng.normal() * 0.2, rng.uniform(-0.5, 1.25)
        out = np.array([math.cos(turn), math.sin(turn), 0])
        t = np.linspace(0, 1, 9)
        long = rng.uniform(2.7, 3.6)
        spine = path[-1] + out * (long * np.sin(t * 1.35) / math.sin(1.35) * math.cos(rise * 0.7))[:, None] + np.array([0, 0, 1]) * (long * (math.sin(rise) * t - 0.62 * t**2))[:, None]
        side = np.array([-out[1], out[0], 0])
        width = 0.42 * np.sin(np.clip(t * 1.05 + 0.12, 0, 1) * math.pi)[:, None] + 0.02
        droop = np.array([0, 0, -0.16])
        v = np.concatenate([spine - side * width + droop, spine, spine + side * width + droop])
        f = [tri for i in range(8) for a, b in ((0, 9), (9, 18)) for tri in ((a + i, b + i, a + i + 1), (b + i, b + i + 1, a + i + 1))]
        broad.append((v, f))
        v = np.concatenate([spine - side * width * 0.45 + droop / 2, spine, spine + side * width * 0.45 + droop / 2])
        fine.append((v, f))  # keeps the frond whole from far away
        for i in np.linspace(0.08, 0.99, 30):
            at = np.array([np.interp(i, t, spine[:, a]) for a in range(3)])
            on = np.array([np.interp(min(i + 0.05, 1), t, spine[:, a]) for a in range(3)]) - at + out * 1e-3
            on /= np.linalg.norm(on)
            for sign in (-1, 1):
                tip = at + (side * sign * 0.8 + on * 0.6 + [0, 0, -0.18]) * 0.62 * math.sin(math.pi * min(i * 0.8 + 0.2, 1))**0.7
                fine.append((np.stack([at - on * 0.05, tip, at + on * 0.06]), [(0, 1, 2)]))
    tv, tf = trunk
    for name, leaves in ((f'palm_{index}', fine), (f'palm_story_{index}', broad)):
        v, f = merge(leaves)
        n = v - path[-1] + [0, 0, 1.2]
        n /= np.linalg.norm(n, axis=1, keepdims=True)
        uv = pair(np.repeat(rng.uniform(0, 0.6, len(leaves)), [len(p[0]) for p in leaves]), np.clip(np.linalg.norm(v - path[-1], axis=1) / 3, 0, 1))
        write_glb(os.path.join(OUT, f'{name}.glb'), name, [('Bark', tv, tf, normals(tv, tf), np.zeros((len(tv), 2))), ('Leaf', v, f, n, uv)])


class Items:
    """Where every copy of a model stands: [x, y, z, yaw, scale]."""

    def __init__(self):
        self.of = {}

    def put(self, kind, x, y, z, yaw, scale):
        rows = np.stack(np.broadcast_arrays(x, y, z, yaw, scale), -1).reshape(-1, 5)
        self.of.setdefault(kind, []).append(rows)

    def spread(self, rng, kinds, x, y, z, scale):
        """Shares points out between several shapes of the same thing, each turned its own way."""
        pick, yaw = rng.integers(len(kinds), size=len(x)), rng.uniform(0, 360, len(x))
        for k, kind in enumerate(kinds):
            m = pick == k
            self.put(kind, x[m], y[m], z[m], yaw[m], scale[m])

    def done(self):
        return {k: np.concatenate(v).round(2).tolist() for k, v in sorted(self.of.items())}


def thin_out(x, y, gap):
    """Keeps one point per square of `gap` metres."""
    _, first = np.unique(np.stack([np.floor(x / gap), np.floor(y / gap)], -1), axis=0, return_index=True)
    return np.sort(first)


def furnish(country, patch, ground, items, rng):
    """Houses, trees, scrub, rocks and grass around one village."""
    axis, _, _, (heights, *_rest) = ground
    stop, (cx, cy), (sx, sy) = patch.stop, patch.middle, patch.stop['size_m']

    def height(x, y):
        """On the mesh of the patch, so nothing floats."""
        c = np.interp(x - patch.x0, axis, np.arange(len(axis)))
        r = np.interp(patch.y0 - y, axis, np.arange(len(axis)))
        i, j = np.minimum(r.astype(int), len(axis) - 2), np.minimum(c.astype(int), len(axis) - 2)
        fr, fc = r - i, c - j
        return (heights[i, j] * (1 - fc) + heights[i, j + 1] * fc) * (1 - fr) + (heights[i + 1, j] * (1 - fc) + heights[i + 1, j + 1] * fc) * fr

    town = stop['houses'] > 300
    n = stop['houses'] * 60
    x, y = cx + rng.normal(size=n) * sx * (0.52 if town else 0.42), cy + rng.normal(size=n) * sy * (0.52 if town else 0.42)
    kind = rng.choice(6, size=n, p=HOUSE_SHARE)
    r = np.array(HOUSE_RADIUS)[kind]
    fit = (patch.village(x, y) > 0.3) & (country.slope(x, y) < 0.42) & (patch.on_track(x, y) > r + 1.0)
    if stop['place'] == 'place.jerusalem':
        tx, ty, _ = temple_place(country)
        fit &= (np.abs(x - tx) > TEMPLE_KEEP[0] + r) | (np.abs(y - ty) > TEMPLE_KEEP[1] + r)
        city_wall(patch, height, items)
    homes = np.zeros((0, 3))
    d = 12.0
    for k in np.flatnonzero(fit):
        if len(homes) >= stop['houses']:
            break
        if np.any(np.hypot(homes[:, 0] - x[k], homes[:, 1] - y[k]) < (homes[:, 2] + r[k]) * 0.8):
            continue
        gx = country.smooth(x[k] + d, y[k]) - country.smooth(x[k] - d, y[k])
        gy = country.smooth(x[k], y[k] + d) - country.smooth(x[k], y[k] - d)
        yaw = math.degrees(math.atan2(-gy, -gx)) + 90 + rng.normal() * 9
        items.put(f'house_{kind[k]}', x[k], y[k], height(x[k:k + 1], y[k:k + 1]), yaw, rng.uniform(0.94, 1.07))
        homes = np.vstack([homes, [x[k], y[k], r[k]]])
    print(f"{stop['name']}: {len(homes)} houses", flush=True)

    def clear(x, y, margin):
        ok = patch.on_track(x, y) > margin + ROAD_HALF_M
        for part in np.array_split(np.arange(len(x)), len(x) // 5000 + 1):
            ok[part] &= (np.hypot(x[part, None] - homes[:, 0], y[part, None] - homes[:, 1]) - homes[:, 2]).min(1) > margin
        if stop['place'] == 'place.jerusalem':
            ok &= (np.abs(x - tx) > TEMPLE_KEEP[0] + 8) | (np.abs(y - ty) > TEMPLE_KEEP[1] + 8)
        return ok

    def scatter(count, spread, margin, gap):
        x, y = cx + rng.normal(size=count) * spread, cy + rng.normal(size=count) * spread
        keep = np.maximum(np.abs(x - patch.x0), np.abs(y - patch.y0)) < HALF_M - 15
        x, y = x[keep], y[keep]
        k = thin_out(x, y, gap)
        x, y = x[k], y[k]
        k = clear(x, y, margin)
        return x[k], y[k]

    x, y = scatter(9000, 480, 2.6, 7.5)
    dry = patch.dry(x, y)
    oasis = stop['place'] == 'place.jericho'
    grove = fbm(x / 130, y / 130, 33, 3)
    keep = ((grove > 0.47) | (rng.uniform(size=len(x)) < 0.08)) & (patch.village(x, y) < 0.2 + 0.8 * (rng.uniform(size=len(x)) < 0.1)) & (country.slope(x, y) < 0.5)
    keep &= rng.uniform(size=len(x)) > dry * 1.1
    x, y = x[keep], y[keep]
    if oasis:
        items.spread(rng, ['palm_0', 'palm_1', 'palm_0', 'palm_1', 'olive_0'], x, y, height(x, y), rng.uniform(0.8, 1.3, len(x)))
    else:
        items.spread(rng, ['olive_0', 'olive_1', 'olive_2'], x, y, height(x, y), rng.uniform(0.95, 1.55, len(x)))

    x, y = scatter(7000, 420, 1.0, 2.0)
    keep = (patch.village(x, y) < 0.3) & (fbm(x / 38, y / 38, 71, 3) > 0.47)
    x, y = x[keep], y[keep]
    items.spread(rng, ['shrub_0', 'shrub_1'], x, y, height(x, y), np.clip(rng.lognormal(-0.1, 0.4, len(x)), 0.4, 2.0))

    x, y = scatter(4500, 420, 0.8, 1.5)
    size = np.clip(rng.lognormal(-0.8, 0.55, len(x)), 0.15, 1.9)
    items.spread(rng, [f'rock_{k}' for k in range(4)], x, y, height(x, y) - 0.12 * size, size)

    if stop['place'] in ('place.nazareth', 'place.bethlehem-judah', 'place.hill-country-of-judea'):  # the villages seen from the ground
        n = 40000
        x, y = cx + rng.normal(size=n) * 150, cy + rng.normal(size=n) * 120
        keep = (fbm(x / 6, y / 6, 50, 2) > 0.40) & (patch.village(x, y) < rng.uniform(0.1, 1.4, n) ** 2)
        x, y = x[keep], y[keep]
        keep = clear(x, y, -1.0)
        x, y = x[keep], y[keep]
        items.spread(rng, [f'tuft_{k}' for k in range(3)], x, y, height(x, y), rng.uniform(0.7, 1.7, len(x)))


def city_wall(patch, height, items):
    a, b = (v * 1.13 for v in patch.stop['size_m'])
    turn = np.linspace(0, 2 * math.pi, 900)
    wobble = 1 + 0.10 * np.sin(turn * 3 + 0.7) + 0.05 * np.sin(turn * 5)
    ring = resample(np.stack([patch.middle[0] + a * wobble * np.cos(turn), patch.middle[1] + b * wobble * np.sin(turn)], -1), 12.0)
    along = np.degrees(np.arctan2(*np.gradient(ring, axis=0).T[::-1])) + 180  # the battlements face out
    gate = patch.on_track(ring[:, 0], ring[:, 1]) < 9
    x, y, z = ring[:, 0], ring[:, 1], height(ring[:, 0], ring[:, 1])
    z = np.convolve(np.pad(z, 3, mode='wrap'), np.ones(7) / 7, 'valid')
    items.put('wall', x[~gate], y[~gate], z[~gate], along[~gate], 1.0)
    items.put('tower', x[::7], y[::7], z[::7], along[::7], 1.0)


def clear_site(country, items):
    """Takes away what stands where the temple and its outer stairs are."""
    x, y, _ = temple_place(country)
    for name, rows in items.items():
        a, b = (np.abs(np.array([row[k] for row in rows]) - at) for k, at in ((0, x), (1, y)))
        on = (a < temple.HALF[0] + 9) & (b < temple.HALF[1] + 9)
        for gate, side in ((temple.WEST_GATES[-1], -1), (temple.AXIS, 1)):
            east = side * (np.array([row[0] for row in rows]) - x) - temple.HALF[0]
            on |= (east > 0) & (east < 45) & (np.abs(np.array([row[1] for row in rows]) - y - gate) < 13)
        items[name] = [row for row, gone in zip(rows, on) if not gone]
    return items


def countryside(country, items, rng):
    """Trees and scrub along both roads and the river, thinner the further away."""
    hub = [(p.x0, p.y0) for p in patches(country) if 'seed' not in p.stop]  # `off_later` sees to the others
    paths = [p[::6] for p in country.roads.values()]

    def near(paths, count, spread, gap):
        path = np.concatenate(paths)
        at = path[rng.integers(len(path), size=count)] + rng.normal(size=(count, 2)) * spread * rng.lognormal(0, 0.6, (count, 1))
        at = at[thin_out(at[:, 0], at[:, 1], gap)]
        i, j, _, _ = country.cell(*at.T)
        keep = country.water[i, j] == 0
        for a, b in hub:
            keep &= np.maximum(np.abs(at[:, 0] - a), np.abs(at[:, 1] - b)) > HALF_M + 4
        for path in (*country.roads.values(), country.river):
            keep &= distance_to_path(at[:, 0], at[:, 1], path, 30.0) > (24 if path is country.river else 9)
        return at[keep].T

    x, y = near(paths, 520000, 650, 9.0)
    z, slope = country.on_mesh(x, y), country.slope(x, y)
    grove = fbm(x / 420, y / 420, 33, 3) * 0.6 + fbm(x / 110, y / 110, 34, 2) * 0.4
    chance = np.where(grove > 0.545, 0.85, 0.05) * (1 - dryness(x, y, z)) ** 2 * (1 - smoothstep(0.35, 0.55, slope))
    keep = rng.uniform(size=len(x)) < chance
    x, y, z = x[keep], y[keep], z[keep]
    items.spread(rng, ['olive_0', 'olive_1', 'olive_2'], x, y, z, rng.uniform(0.9, 1.6, len(x)))
    print(f'{len(x)} trees along the roads')

    x, y = near(paths, 260000, 420, 6.0)
    z = country.on_mesh(x, y)
    keep = (fbm(x / 90, y / 90, 71, 3) > 0.5) & (rng.uniform(size=len(x)) > 0.75 * dryness(x, y, z))
    x, y, z = x[keep], y[keep], z[keep]
    items.spread(rng, ['shrub_0', 'shrub_1'], x, y, z, np.clip(rng.lognormal(0.35, 0.45, len(x)), 0.6, 3.5))
    print(f'{len(x)} shrubs along the roads')

    x, y = near([country.river], 90000, 45, 5.0)
    z = country.on_mesh(x, y)
    items.spread(rng, ['shrub_0', 'shrub_1', 'olive_1'], x, y, z, rng.uniform(1.2, 2.6, len(x)))
    print(f'{len(x)} by the river')


def off_later(country, items):
    """Takes the countryside off the ground of villages that were added later. Left out while it is drawn, they would move every tree after them."""
    for patch in (p for p in patches(country) if 'seed' in p.stop):
        items.of = {kind: [rows[np.maximum(np.abs(rows[:, 0] - patch.x0), np.abs(rows[:, 1] - patch.y0)) > HALF_M + 4] for rows in parts] for kind, parts in items.of.items()}
    return items


def resolve(country, shots):
    """Turns shot keys, given from a place or a point on a road and in metres above the ground, into positions."""
    stops = {s['place'].split('.')[1]: s for s in country.info['stops']}

    def point(key):
        name, dx, dy, above = key
        if '@' in name:  # such as hills@93.5: a road, and how many km along it
            road, km = name.split('@')
            path = country.roads[road]
            x, y = path[min(round(float(km) * 1000 / 5), len(path) - 1)]
        else:
            x, y = stops[name]['x'], stops[name]['y']
        x, y = float(x) + dx, float(y) + dy
        return [round(x, 1), round(y, 1), round(float(country.on_mesh(x, y)) + above, 1)]

    for shot in shots.values():
        for key in shot['keys']:
            key['at'], key['to'] = point(key['at']), point(key['to'])
    return shots


def main():
    steps = ('land', 'villages', 'roads', 'extras', 'layout', 'shots')
    only = sys.argv[1:] or steps
    unknown = set(only) - set(steps)
    if unknown:
        raise SystemExit(f'Unknown: {", ".join(sorted(unknown))}. Choose from {", ".join(steps)}.')
    os.makedirs(OUT, exist_ok=True)
    country = Country(DATA)
    pivots_file = os.path.join(DATA, 'pivots.json')
    pivots = {}
    if os.path.exists(pivots_file):
        with open(pivots_file) as f:
            pivots = json.load(f)
    if 'land' in only:
        pivots |= {name: [float(x), float(y)] for name, x, y in land(country)}
    if 'roads' in only:
        pivots |= {name: [float(x), float(y)] for name, x, y in roads(country)}
    if 'extras' in only:
        extras(country)
    items, rng = Items(), np.random.default_rng(4)
    if {'villages', 'layout'} & set(only):
        for patch in patches(country):
            ground = patch_ground(patch)
            if 'villages' in only:
                name, x, y = village_land(country, patch, ground)
                pivots[name] = [float(x), float(y)]
            if 'layout' in only:
                seed = patch.stop.get('seed')
                furnish(country, patch, ground, items, rng if seed is None else np.random.default_rng(seed))
    if pivots:
        text = json.dumps(pivots)
        with open(pivots_file, 'w') as f:
            f.write(text)
    if 'shots' in only:
        with open(os.path.join(os.path.dirname(HERE), 'Scripts', 'journey_shots.json')) as f:
            shots = resolve(country, json.load(f))
        with open(os.path.join(DATA, 'shots.json'), 'w') as f:
            json.dump(shots, f)
    if 'layout' not in only:
        return
    wild = Items()
    countryside(country, wild, rng)
    for kind, parts in off_later(country, wild).of.items():
        items.of.setdefault(kind, []).extend(parts)
    home = country.info['stops'][0]
    x, y = home['x'] + 30, home['y'] - 60
    with open(os.path.join(DATA, 'layout.json'), 'w') as f:
        json.dump({'note': 'Metres east and north of Bethlehem and above sea level; [x, y, z, yaw, scale]. Staging, not claims.',
                   'land': pivots, 'start': [x, y, float(country.on_mesh(x, y)) + 3], 'items': clear_site(country, items.done())}, f)


if __name__ == '__main__':
    main()
