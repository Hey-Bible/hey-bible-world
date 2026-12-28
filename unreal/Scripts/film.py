"""Joins rendered shots into one film with captions. Needs ffmpeg and Swift. Runs outside Unreal.

    python3 unreal/Scripts/film.py <film.json> <out.mp4> [--mode video|draft]

film.json lists {"look", "shot", "title", "line"}, and "places" to name on a shot whose camera stands
still. The frames come from render.py.
"""
import argparse
import json
import math
import os
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
RENDERS = os.path.join(os.path.dirname(os.path.dirname(HERE)), 'build', 'unreal', 'renders')
SIZES = {'video': (1920, 1080), 'draft': (1280, 720)}
FPS = 30


def run(*words):
    done = subprocess.run(words, capture_output=True, text=True)
    if done.returncode:
        raise SystemExit(f'{words[0]} failed:\n{done.stderr[-1500:]}')


def names(part, size):
    """Where each place is in the picture, for the camera of the first key: x, y, name, x, y, name..."""
    if 'places' not in part:
        return []
    data = os.path.join(os.path.dirname(RENDERS), 'journey')
    with open(os.path.join(data, 'shots.json')) as f:
        shot = json.load(f)[part['shot']]
    with open(os.path.join(data, 'journey.json')) as f:
        stops = {s['name']: s for s in json.load(f)['stops']}
    (ax, ay, az), (tx, ty, tz) = shot['keys'][0]['at'], shot['keys'][0]['to']
    long = math.dist((ax, ay, az), (tx, ty, tz))
    ahead = [(tx - ax) / long, (ty - ay) / long, (tz - az) / long]
    level = math.hypot(ahead[0], ahead[1])
    right = [ahead[1] / level, -ahead[0] / level, 0.0]
    up = [-right[1] * -ahead[2], right[0] * -ahead[2], level]
    out = []
    for name in part['places']:
        to = [stops[name]['x'] - ax, stops[name]['y'] - ay, 500 - az]
        side, rise, depth = (sum(a * b for a, b in zip(to, axis)) for axis in (right, up, ahead))
        scale = shot['lens_mm'] / 36 * size[0] / depth
        out += [f'{size[0] / 2 + side * scale:.0f}', f'{size[1] / 2 - rise * scale:.0f}', name]
    return out


def clip(number, part, mode, folder, caption):
    frames = os.path.join(RENDERS, part['look'].lower(), f"{part['shot']}-{mode}")
    count = len([f for f in os.listdir(frames) if f.endswith('.png')]) if os.path.isdir(frames) else 0
    if count < 2:
        raise SystemExit(f'{frames} has no frames. Render the shot first.')
    words, out = os.path.join(folder, f'{number}.png'), os.path.join(folder, f'{number}.mp4')
    run(caption, words, *map(str, SIZES[mode]), part['title'], part['line'], *names(part, SIZES[mode]))
    long = count / FPS
    fade = f'[1]format=rgba,fade=in:st=0.3:d=0.5:alpha=1,fade=out:st={long - 0.7:.2f}:d=0.5:alpha=1[c];[0][c]overlay=shortest=1,format=yuv420p'
    run('ffmpeg', '-y', '-framerate', str(FPS), '-i', os.path.join(frames, '%04d.png'), '-loop', '1', '-framerate', str(FPS), '-i', words,
        '-filter_complex', fade, '-c:v', 'libx264', '-crf', '23', '-preset', 'medium', '-threads', '3', out)
    return out


def main():
    words = argparse.ArgumentParser(description=__doc__)
    words.add_argument('film')
    words.add_argument('out')
    words.add_argument('--mode', choices=SIZES, default='video')
    given = words.parse_args()
    with open(given.film) as f:
        parts = json.load(f)
    with tempfile.TemporaryDirectory() as folder:
        caption = os.path.join(folder, 'caption')
        run('swiftc', '-o', caption, os.path.join(HERE, 'caption.swift'))
        with ThreadPoolExecutor(3) as pool:
            clips = list(pool.map(lambda n: clip(n, parts[n], given.mode, folder, caption), range(len(parts))))
        listing = os.path.join(folder, 'clips.txt')
        with open(listing, 'w') as f:
            f.writelines(f"file '{c}'\n" for c in clips)
        run('ffmpeg', '-y', '-f', 'concat', '-safe', '0', '-i', listing, '-c', 'copy', '-movflags', '+faststart', given.out)
    print(f'Wrote {given.out}')


main()
