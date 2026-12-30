"""Builds the presentation in the temple (Luke 2:22-38) in Unreal, in the morning, in two looks.

    UnrealEditor-Cmd unreal/HeyBibleWorld.uproject -run=pythonscript -script="<this file> [cast] [materials] [levels] [real | story]"

Run journey.py and shepherds.py first: the land and the temple come from the one, and what the cast's materials are made
from comes from the other. Then unreal/Models/presentation.py and cast_story.py (and cast_real.py). The realistic look also
needs faces.py. Makes /Game/Presentation/Realistic and /Game/Presentation/Storybook.
"""
import importlib
import os
import sys

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import heads  # noqa: E402
import looks  # noqa: E402
import scene  # noqa: E402
import night  # noqa: E402

for module in (looks, scene, heads, night):
    importlib.reload(module)  # a live editor keeps the old module between runs

DATA = os.path.join(os.path.dirname(os.path.dirname(HERE)), 'build', 'unreal', 'presentation')
GAME = '/Game/Presentation'
PEOPLE = ('mary', 'joseph', 'jesus', 'simeon', 'anna')
MORNING = unreal.Rotator(0, -26, 106 + 90)  # as MorningSun in HbwTraveller.cpp, so the light stays when the scene begins


def story_materials(heading):
    night.story_colours(GAME, 'people')


def real_materials(heading):
    night.real_clothes(DATA, GAME)


def morning():
    """Turns the sun of the land to where it stands in the app when somebody is near the temple."""
    for actor in scene.actors.get_all_level_actors():
        if isinstance(actor, unreal.DirectionalLight):
            actor.set_actor_rotation(MORNING, False)


class StoryDay(night.StoryNight):
    GAME = GAME

    @classmethod
    def surfaces(cls):
        return super().surfaces() | looks.temple_materials('Story')

    @classmethod
    def cast(cls):
        return {'people': cls.cloth}

    @staticmethod
    def light(spots, heading):
        looks.Storybook.light(scene.actors, wide=True)
        morning()


class RealDay(night.RealNight):
    GAME = GAME

    @classmethod
    def surfaces(cls):
        return super().surfaces() | looks.temple_materials('Real')

    @classmethod
    def cast(cls):
        return {name: cls.cloth for name in PEOPLE}

    @staticmethod
    def light(spots, heading):
        looks.Realistic.light(scene.actors, wide=True)
        morning()


night.run(sys.argv[1:], DATA, GAME, story_materials, real_materials, RealDay, StoryDay)
