"""Measures what flickers while the visitor stands still.

    <Blender's own python3> unreal/Scripts/flicker.py <folder>

First run the app with flicker_check.json as <folder>/demo.json (docs/unreal.md, "Build the app") and -UseFixedTimeStep
-FPS=30. It films twelve pictures of each view in VIEWS, in both looks. Needs numpy and ffmpeg. A pixel counts when it changes
by more than a tenth of the full range. The changes are marked in <folder>/still_<view>.png.
"""
import subprocess
import sys

import numpy as np

VIEWS = [f'{look}_{view}' for look in ('storybook', 'realistic') for view in ('arrival', 'east_gate', 'women', 'air', 'east_wall', 'altar')]
WIDE, HIGH, EACH = 1920, 1080, 12
SETTLE = 2  # after a jump the first pictures are still being smoothed
BAR = 60  # the toolbar, in lines


def main(folder):
    film = subprocess.Popen(['ffmpeg', '-v', 'error', '-i', f'{folder}/frames/%05d.png', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], stdout=subprocess.PIPE)
    for view in VIEWS:
        raw = film.stdout.read(WIDE * HIGH * 3 * EACH)
        if len(raw) < WIDE * HIGH * 3 * EACH:
            raise RuntimeError(f'The film ends before {view}: it needs {EACH * len(VIEWS)} pictures of {WIDE} x {HIGH}')
        frames = np.frombuffer(raw, np.uint8).reshape(EACH, HIGH, WIDE, 3)[SETTLE:]
        change = (frames.max(0).astype(int) - frames.min(0)).max(-1)
        change[:BAR] = 0
        moved = change > 25
        print(f'{view}: {moved.sum()} pixels change')
        picture = (frames[-1] * 0.45).astype(np.uint8)
        picture[moved] = [255, 80, 0]
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{WIDE}x{HIGH}', '-i', '-', f'{folder}/still_{view}.png'],
                       input=picture.tobytes(), check=True)


if __name__ == '__main__':
    main(sys.argv[1])
