"""Joins rendered shots into one film with captions. Needs ffmpeg and Swift. Runs outside Unreal.

    python3 unreal/Scripts/film.py <film.json> <out.mp4> [--mode video|draft]

film.json lists {"look", "shot", "title", "line"}. The frames come from render.py.
"""
import argparse
import json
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


def clip(number, part, mode, folder, caption):
    frames = os.path.join(RENDERS, part['look'].lower(), f"{part['shot']}-{mode}")
    count = len([f for f in os.listdir(frames) if f.endswith('.png')]) if os.path.isdir(frames) else 0
    if count < 2:
        raise SystemExit(f'{frames} has no frames. Render the shot first.')
    words, out = os.path.join(folder, f'{number}.png'), os.path.join(folder, f'{number}.mp4')
    run(caption, words, *map(str, SIZES[mode]), part['title'], part['line'])
    long = count / FPS
    fade = f'[1]format=rgba,fade=in:st=0.3:d=0.5:alpha=1,fade=out:st={long - 0.7:.2f}:d=0.5:alpha=1[c];[0][c]overlay=shortest=1,format=yuv420p'
    run('ffmpeg', '-y', '-framerate', str(FPS), '-i', os.path.join(frames, '%04d.png'), '-loop', '1', '-framerate', str(FPS), '-i', words,
        '-filter_complex', fade, '-c:v', 'libx264', '-crf', '19', '-preset', 'medium', '-threads', '3', out)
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
