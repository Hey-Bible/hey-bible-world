"""Paints the pictures for the realistic cast: woven wool, fleece, bark, and tinted copies of the CC0 skins and hair."""
import os

import bpy
import numpy as np

SIZE = 1024


def save(path, rgb, alpha=None):
    """Writes values from 0 to 1 as they are into an 8-bit PNG. Row 0 is the bottom."""
    h, w = rgb.shape[:2]
    image = bpy.data.images.new(os.path.basename(path), w, h, alpha=alpha is not None)
    full = np.ones((h, w, 4), np.float32)
    full[..., :3] = np.clip(rgb, 0, 1)
    if alpha is not None:
        full[..., 3] = np.clip(alpha, 0, 1)
    image.pixels.foreach_set(full.ravel())
    image.filepath_raw, image.file_format = path, 'PNG'
    image.save()
    bpy.data.images.remove(image)
    return path


def load(path):
    image = bpy.data.images.load(path)
    w, h = image.size
    full = np.empty(w * h * 4, np.float32)
    image.pixels.foreach_get(full)
    bpy.data.images.remove(image)
    return full.reshape(h, w, 4)


def noise(seed, cells, size=SIZE):
    """Smooth random values around 0 that repeat at the edges. `cells` is waves per picture, up and across."""
    random = np.random.default_rng(seed)
    fy, fx = np.fft.fftfreq(size) * size, np.fft.fftfreq(size) * size
    ky, kx = np.meshgrid(fy / cells[0], fx / cells[1], indexing='ij')
    wave = np.fft.fft2(random.standard_normal((size, size))) * np.exp(-(kx ** 2 + ky ** 2))
    out = np.real(np.fft.ifft2(wave))
    return out / out.std()


def normals(height, strength):
    """A tangent-space normal picture (green up) from heights that repeat."""
    dx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) * strength
    dy = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) * strength
    n = np.stack([-dx, -dy, np.ones_like(dx)], -1)
    return n / np.linalg.norm(n, axis=-1, keepdims=True) * 0.5 + 0.5


def weave(folder, name, colour, stripe=None, threads=110, seed=1, even=0.0):
    """Coarse hand-woven wool, one repeat. A stripe is (colour, [(from, to), ...]) up the picture, 0 to 1.
    `even` from 0 to 1 makes it finer cloth: its threads and its colour differ less."""
    v, u = np.meshgrid(np.arange(SIZE) / SIZE, np.arange(SIZE) / SIZE, indexing='ij')
    wander = 0.10 * noise(seed, (6, 6))
    a, b = u * threads + wander, v * threads + np.roll(wander, 200, 0)
    over = (np.floor(a) + np.floor(b)) % 2
    round_a, round_b = np.sin(np.pi * (a % 1)), np.sin(np.pi * (b % 1))
    height = np.where(over > 0, round_a * (0.6 + 0.4 * round_b), round_b * (0.6 + 0.4 * round_a))
    slub = noise(seed + 1, (90, 5)) * over + noise(seed + 2, (5, 90)) * (1 - over)
    slub = slub * (1 - even)
    height = height + 0.18 * slub + 0.10 * noise(seed + 3, (160, 160))
    rgb = np.ones((SIZE, SIZE, 1)) * np.array(colour)
    if stripe:
        for low, high in stripe[1]:
            rgb[(v >= low) & (v < high)] = stripe[0]
    shade = 0.80 + 0.22 * np.clip(height, 0, 1.3) + 0.05 * slub + (1 - even) * (0.045 * noise(seed + 4, (3, 3)) + 0.03 * noise(seed + 5, (12, 12)))
    return {'colour': save(os.path.join(folder, f'{name}.png'), rgb * shade[..., None]),
            'normal': save(os.path.join(folder, f'{name}_n.png'), normals(height, 1.1)), 'rough': 0.95, 'kind': 'cloth'}


def fleece(folder, name, colour, seed=5):
    """Crimped locks of wool."""
    lock, curl = np.abs(noise(seed, (16, 16))), np.abs(noise(seed + 1, (44, 44)))
    height = 0.9 * np.sqrt(np.clip(lock, 0, 2.5)) + 0.5 * np.sqrt(np.clip(curl, 0, 2.5)) + 0.10 * noise(seed + 2, (180, 180))
    height /= height.max()
    shade = 0.50 + 0.62 * height + 0.04 * noise(seed + 3, (3, 3))
    rgb = np.array(colour) * shade[..., None]
    return {'colour': save(os.path.join(folder, f'{name}.png'), rgb),
            'normal': save(os.path.join(folder, f'{name}_n.png'), normals(height, 9.0)), 'rough': 1.0, 'kind': 'wool'}


def grain(folder, name, colour, seed, rough, kind, across=70, along=4, strength=3.0):
    """Wood or leather: streaks along the picture's height."""
    streak = noise(seed, (along, across)) + 0.5 * noise(seed + 1, (along * 3, across * 2))
    shade = 0.92 + 0.13 * streak + 0.07 * noise(seed + 2, (4, 4))
    return {'colour': save(os.path.join(folder, f'{name}.png'), np.array(colour) * shade[..., None]),
            'normal': save(os.path.join(folder, f'{name}_n.png'), normals(streak, strength)), 'rough': rough, 'kind': kind}


def tinted(folder, name, source, tint, kind, rough, alpha=False, gray=0.0, gain=1.0):
    """A copy of a CC0 picture in another colour."""
    full = load(source)
    rgb = full[..., :3]
    light = rgb.mean(-1, keepdims=True)
    rgb = (rgb * (1 - gray) + light * gray) * gain * np.array(tint)
    out = {'colour': save(os.path.join(folder, f'{name}.png'), rgb, full[..., 3] if alpha else None), 'rough': rough, 'kind': kind}
    if alpha:
        out['alpha'] = True
    return out
