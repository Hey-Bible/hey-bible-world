"""Builds the presentation in the temple (Luke 2:22-38) in Unreal, in the morning, in two looks.

    UnrealEditor-Cmd unreal/HeyBibleWorld.uproject -run=pythonscript -script="<this file> [cast] [materials] [levels] [real | story]"

Run journey.py and shepherds.py first: the land and the temple come from the one, and what the cast's materials are made
from comes from the other. Then unreal/Models/presentation.py and cast_story.py (and cast_real.py). The realistic look also
needs faces.py. Makes /Game/Presentation/Realistic and /Game/Presentation/Storybook.
"""
import importlib
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import courts  # noqa: E402

importlib.reload(courts)  # a live editor keeps the old module between runs
courts.run(sys.argv[1:], 'presentation', ('mary', 'joseph', 'jesus', 'simeon', 'anna'))
