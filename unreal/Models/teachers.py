"""Builds the layout and the shots of Jesus at twelve among the teachers (Luke 2:46-49).

    <Blender's own python3> unreal/Models/teachers.py [layout shots]

Needs numpy only. Reads build/unreal/teachers/scene.json (from `bun run unreal:scene childhood/teachers`) and what journey.py and
temple.py wrote to build/unreal/journey, and writes to build/unreal/teachers. The land and the temple are those of the journey.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import presentation  # noqa: E402

if __name__ == '__main__':
    presentation.build('teachers', sys.argv[1:])
