"""Builds the floor, the layout and the shots of the naming of John (Luke 1:57-66).

    <Blender's own python3> unreal/Models/naming.py [layout shots]

Needs numpy only. Reads build/unreal/naming/scene.json (from `bun run unreal:scene nativity/naming`) and what journey.py wrote to
build/unreal/journey, and writes to build/unreal/naming. It is the yard of the visitation, three months later: run terrace.py first.
All of it is staging: scenes/nativity/naming.yaml says what we chose.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import annunciation  # noqa: E402
from visitation import Terrace  # noqa: E402


def lamps(stage):
    """What the bright ground and walls throw back at their faces."""
    return {'faces': (0.75, 3.0, 2.3)}


if __name__ == '__main__':
    annunciation.build(Terrace, 'naming', lamps, sys.argv[1:])
