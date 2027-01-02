"""Builds Mary's visit to Elizabeth (Luke 1:39-56) in Unreal, in the late afternoon, in two looks.

    UnrealEditor-Cmd unreal/HeyBibleWorld.uproject -run=pythonscript -script="<this file> [models] [cast] [materials] [levels] [real | story]"

Run journey.py, shepherds.py and magi.py first: the land comes from the first, what the cast's materials are made from comes from
the second, and clay and straw from the third. Then unreal/Models/visitation.py, terrace.py and cast_story.py (and
cast_real.py). The realistic look also needs faces.py. Makes /Game/Visitation/Realistic and /Game/Visitation/Storybook.
"""
import importlib
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import courts  # noqa: E402

importlib.reload(courts)  # a live editor keeps the old module between runs
from looks import earth, put  # noqa: E402
from night import lamp  # noqa: E402

SLOTS = ('Straw', 'Clay')
BOUNCED = unreal.Color(r=255, g=236, b=210)


def surfaces(look):
    """What the yard is made of: the materials of the house of the wise men. Stone, wood and leaves are those of the land."""
    return {slot: unreal.load_asset(f'/Game/Magi/Materials/M_{look}_{slot}') for slot in SLOTS} | earth(look)


def light(look, spots):
    """What the bright ground and the walls throw back at the two. Without it their faces are dark under their veils."""
    if look == 'Story':
        return
    part = lamp('Light from the walls', spots['faces'], 0.0, 14.0, BOUNCED, 7.0, '', size=60)
    part.get_owner().tags = []  # it is there all the time
    put(part, cast_shadows=False)


courts.run(sys.argv[1:], 'visitation', ('mary', 'elizabeth'), sun=courts.nothing, surfaces=surfaces, light=light)
