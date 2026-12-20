"""Seeded scatter for set dressing. No bpy."""

import math
import random


def scatter(count, radius, keep_clear, seed, inner=0.0):
    """Points within `radius` of the origin that avoid every (x, y, clearance) in keep_clear."""
    rng = random.Random(seed)
    points = []
    for _ in range(count * 40):
        if len(points) == count:
            break
        r = math.sqrt(rng.uniform(inner * inner, radius * radius))
        a = rng.uniform(0, math.tau)
        x, y = r * math.cos(a), r * math.sin(a)
        if all(math.hypot(x - cx, y - cy) >= c for cx, cy, c in keep_clear):
            points.append((x, y))
    return points


def village(count, seed, spread=9.0):
    """Houses as (x, y, width, depth, height, turn_deg) around the village centre, life size, in
    metres. Close together and not overlapping by more than a shared wall."""
    rng = random.Random(seed)
    houses = []
    for i in range(count):
        for attempt in range(200):
            reach = spread * (0.4 + i / count) * (1 + attempt / 60)
            x, y = rng.uniform(-2.4, 2.4) * reach, rng.uniform(-0.6, 0.6) * reach
            w, d = rng.uniform(5, 8), rng.uniform(5, 7)
            if all(abs(x - h[0]) > (w + h[2]) * 0.42 or abs(y - h[1]) > (d + h[3]) * 0.42 for h in houses):
                break
        houses.append((x, y, w, d, rng.uniform(2.8, 3.6) * (2 if rng.random() < 0.25 else 1), rng.uniform(-8, 8)))
    return houses


def host_lights(count, seed):
    """Lights of the heavenly host as (x, height, depth, size), in metres from the angel: arcs that
    rise from behind the angel and fill the sky."""
    rng = random.Random(seed)
    lights = []
    rows = 6
    for i in range(count):
        row = i % rows
        in_row = (i // rows + 0.5 + rng.uniform(-0.22, 0.22)) / math.ceil(count / rows)
        a = math.pi * (0.06 + 0.88 * in_row)
        r = 7.5 + row * 3.1 + rng.uniform(-0.7, 0.7)
        lights.append((r * 1.45 * math.cos(a), 1.5 + r * 0.82 * math.sin(a), 14 + row * 1.5, rng.uniform(0.45, 1.05) * (1.2 - row * 0.09)))
    return lights


def star_field(count, seed):
    """Directions above the horizon with a size and a twinkle phase."""
    rng = random.Random(seed)
    stars = []
    for _ in range(count):
        z = rng.uniform(0.07, 0.95)
        a = rng.uniform(0, math.tau)
        r = math.sqrt(1 - z * z)
        stars.append((r * math.cos(a), r * math.sin(a), z, rng.choice((0.5, 0.6, 0.7, 1.0, 1.5)), rng.uniform(0, math.tau)))
    return stars
