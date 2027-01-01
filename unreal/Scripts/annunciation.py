"""Builds Gabriel's visit to Mary (Luke 1:26-38) in Unreal, in the afternoon, in two looks.

    UnrealEditor-Cmd unreal/HeyBibleWorld.uproject -run=pythonscript -script="<this file> [models] [cast] [materials] [levels] [real | story]"

Run journey.py, shepherds.py and magi.py first: the land comes from the first, what the cast's materials are made from comes from
the second, and clay, straw, wool and plaster from the third. Then unreal/Models/annunciation.py, yard.py and cast_story.py (and
cast_real.py). The realistic look also needs faces.py. Makes /Game/Annunciation/Realistic and /Game/Annunciation/Storybook.
"""
import importlib
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import courts  # noqa: E402

importlib.reload(courts)  # a live editor keeps the old module between runs
from looks import put  # noqa: E402
from night import lamp  # noqa: E402

SLOTS = ('Straw', 'Clay', 'Plaster', 'Earth')
FLEECE = {'Story': 'M_Story_cream', 'Real': 'M_Real_fleece'}  # the wool in her basket is the wool in her hands
WARM = unreal.Color(r=255, g=232, b=196)


def surfaces(look):
    """What the yard is made of: the materials of the house of the wise men, and the wool."""
    return {slot: unreal.load_asset(f'/Game/Magi/Materials/M_{look}_{slot}') for slot in SLOTS} | {'Fleece': unreal.load_asset(f'/Game/Annunciation/Materials/{FLEECE[look]}')}


def light(look, spots):
    """The soft light that comes with Gabriel. It grows with the cue Glory, and lights him, Mary and the wall behind them."""
    if look == 'Story':
        part = lamp('Gabriel light', spots['angel'], 0.0, 1.5, WARM, 5.5, 'Glory', falloff=1.5)
    else:
        part = lamp('Gabriel light', spots['angel'], 0.0, 30.0, WARM, 9.0, 'Glory', size=40)
    put(part, cast_shadows=False)


courts.run(sys.argv[1:], 'annunciation', ('mary', 'gabriel'), sun=courts.nothing, surfaces=surfaces, light=light)
