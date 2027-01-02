"""What the scenes by day share in Unreal: they play on the land of the journey.

presentation.py, teachers.py and annunciation.py call `run`. In the courts of the temple the sun stands where the app puts it there, and
elsewhere where it stands for the whole land.
"""
import importlib
import os

import unreal

import heads
import looks
import night
import scene

for module in (looks, scene, heads, night):
    importlib.reload(module)  # a live editor keeps the old module between runs

BUILD = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'build', 'unreal')
MORNING = unreal.Rotator(0, -26, 106 + 90)  # as MorningSun in HbwTraveller.cpp, so the light stays when the scene begins


def morning():
    """Turns the sun of the land to where it stands in the app when somebody is near the temple."""
    for actor in scene.actors.get_all_level_actors():
        if isinstance(actor, unreal.DirectionalLight):
            actor.set_actor_rotation(MORNING, False)


def nothing(*_):
    """No further surfaces, and no further light."""
    return {}


def run(words, name, people, sun=morning, surfaces=nothing, light=nothing, more=nothing, materials=nothing):
    """Makes /Game/<Name>/Realistic and /Game/<Name>/Storybook from build/unreal/<name>. `people` have a recording each in the realistic look.
    `surfaces` gives the materials of a scene's own models by look, `light` adds to the daylight, `more`
    gives further recordings with what finds their materials, and `materials` makes what these need: all get 'Story' or 'Real' first."""
    data, game = os.path.join(BUILD, name), f'/Game/{name.capitalize()}'

    class StoryDay(night.StoryNight):
        GAME = game

        @classmethod
        def surfaces(cls):
            return super().surfaces() | looks.temple_materials('Story') | surfaces('Story')

        @classmethod
        def cast(cls):
            return {'people': cls.cloth} | more('Story')

        @staticmethod
        def light(spots, heading):
            looks.Storybook.light(scene.actors, wide=True)
            sun()
            light('Story', spots)

    class RealDay(night.RealNight):
        GAME = game

        @classmethod
        def surfaces(cls):
            return super().surfaces() | looks.temple_materials('Real') | surfaces('Real')

        @classmethod
        def cast(cls):
            return {name: cls.cloth for name in people} | more('Real')

        @classmethod
        def tune_part(cls, name, part):
            super().tune_part(name, part)
            if name in ('terrace', 'house_3'):  # the yard, and the village house that it belongs to
                looks.at_home(part)

        @staticmethod
        def light(spots, heading):
            looks.Realistic.light(scene.actors, wide=True)
            sun()
            light('Real', spots)

    def story_materials(heading):
        night.story_colours(game, 'people')
        materials('Story')

    def real_materials(heading):
        night.real_clothes(data, game)
        materials('Real')

    night.run(words, data, game, story_materials, real_materials, RealDay, StoryDay)
