"""Builds the floor, the layout and the shots of Mary's visit to Elizabeth (Luke 1:39-56).

    <Blender's own python3> unreal/Models/visitation.py [layout shots]

Needs numpy only. Reads build/unreal/visitation/scene.json (from `bun run unreal:scene nativity/visitation`) and what journey.py
wrote to build/unreal/journey, and writes to build/unreal/visitation. It works as annunciation.py does, with another yard and another
house. terrace.py makes the yard. All of it is staging: scenes/nativity/visitation.yaml says what we chose.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import annunciation  # noqa: E402

# On the stage, in metres right of and forward from the viewpoint.
YARD = (-5.6, -0.4, 5.6, 8.2)  # left, front, right, back, with its walls
GATE = (5.2, 3.35, 5.6, 4.95)  # the gap in the wall on the right
PATH = (5.6, 2.9, 14.8, 5.2)  # the level ground outside the gate, where Mary comes up
HOUSE_AT = (-3.9, 10.85)  # on the left, so that the hills can be seen beside it


class Terrace(annunciation.Yard):
    YARD, PATH, HOUSE_AT, HOUSE, MODEL = YARD, PATH, HOUSE_AT, 'house_3', 'terrace'


def lamps(stage):
    """What the bright ground and walls throw back at the two, whose faces look along the sun's way and not into it."""
    right, ahead = next(m['at'] for m in stage.figures() if m['pose'] == 'visiting')
    return {'faces': (right - 0.35, ahead - 1.9, 2.2)}


if __name__ == '__main__':
    annunciation.build(Terrace, 'visitation', lamps, sys.argv[1:])
