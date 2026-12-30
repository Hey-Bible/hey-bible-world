"""Which points of a garment belong to its sleeves, and which have sunk into the cloth below. No bpy, so it is tested without Blender."""
import numpy as np

LOOSE_M = 0.13  # a wide sleeve on a grown man reaches this far from the line of his forearm


def along(p, start, end):
    """How far each point is along a line, 0 to 1 and on, and its distance from it."""
    start, line = np.array(start), np.array(end) - np.array(start)
    t = (p - start) @ line / (line @ line)
    return t, np.linalg.norm(p - start - np.clip(t, 0, 1.3)[:, None] * line, axis=1)


def in_sleeves(p, forearms, size=1.0):
    """True for the points around a forearm. `forearms` are pairs of elbow and wrist; `size` is 1 for a grown man."""
    out = np.zeros(len(p), bool)
    for elbow, wrist in forearms:
        out |= along(p, elbow, wrist)[1] < LOOSE_M * size
    return out


def sunk_in(near, far, gap):
    """True when a point of the outer cloth lies too close to the inner one, or behind it. `far` is its distance from the
    nearest spot there and `near` the part of it along the way that spot faces. At the sharp edge of a fold `near` is
    about 0 even for a point well outside: that one stays, or it would be pulled in and leave a hole."""
    return far < gap or near < -0.5 * far
