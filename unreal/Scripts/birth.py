"""Builds the birth of Jesus (Luke 2:6-7, 2:15-16) in Unreal, at night, in two looks.

    UnrealEditor-Cmd unreal/HeyBibleWorld.uproject -run=pythonscript -script="<this file> [models] [cast] [materials] [levels] [real | story]"

The steps are those of shepherds.py. Run that script first: the sky, the ink and the cloth of the night are made there.
Its materials are the parents of these, so after its `materials` step runs again, run `materials levels` here again.
Then unreal/Models/birth.py, stable.py and cast_story.py (and cast_real.py). The realistic look also needs faces.py,
which needs "MetaHuman Creator Core Data"; `story` builds the storybook look without it. Makes /Game/Birth/Realistic
and /Game/Birth/Storybook.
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
from looks import linear, put  # noqa: E402
from night import MATERIALS, card, flat, glowing, lamp, real_clothes, sky_inputs, story_colours, variant  # noqa: E402

DATA = os.path.join(os.path.dirname(os.path.dirname(HERE)), 'build', 'unreal', 'birth')
GAME = '/Game/Birth'
OURS = f'{GAME}/Materials'


def story_materials(heading):
    glowing('M_Story_Night', 'story_sky_night', sky_inputs(heading, clouds=0.0), folder=OURS)
    story_colours(GAME, 'people', 'sheep', 'beasts')
    cloth = unreal.load_asset(f'{MATERIALS}/M_Story_Cast')
    for slot, role in (('Straw', 'wheat'), ('Clay', 'terracotta')):
        variant(f'M_Story_{slot}', cloth, {'Colour': linear(role)}, folder=OURS)
    glow = unreal.load_asset(f'{MATERIALS}/M_Story_CastGlow')
    for slot, role in (('Window', 'light-edge'), ('Flame', 'flame'), ('Core', 'flame-core')):
        variant(f'M_Story_{slot}', glow, {'Colour': linear(role)}, folder=OURS)


def real_materials(heading):
    glowing('M_Real_Night', 'real_sky_night', sky_inputs(heading), folder=OURS)
    solid = unreal.load_asset(f'{MATERIALS}/M_Real_Cast')
    variant('M_Real_Straw', solid, {'Tint': (0.40, 0.29, 0.13)}, {'Rough': 0.8}, folder=OURS)
    variant('M_Real_Clay', solid, {'Tint': (0.30, 0.15, 0.08)}, {'Rough': 0.75}, folder=OURS)
    flat('M_Real_Window', (1.0, 0.50, 0.17), 0.9, OURS)
    real_clothes(DATA, GAME)


def with_ours(materials, prefix, *slots):
    return materials | {slot: unreal.load_asset(f'{OURS}/M_{prefix}_{slot}') for slot in slots}


class StoryNight(night.StoryNight):
    GAME = GAME
    LAMP_SIZE = 3.0

    @staticmethod
    def model(name):
        if name in ('shelter', 'manger'):
            return f'{name}_story'
        return looks.Storybook.model(name).replace('straw_', 'straw_story_')

    @classmethod
    def surfaces(cls):
        return with_ours(super().surfaces(), 'Story', 'Straw', 'Clay', 'Window')

    @classmethod
    def cast(cls):
        return {name: cls.cloth for name in ('people', 'sheep', 'beasts')}

    @staticmethod
    def lamps(spots):
        lamp('Lamp light', spots['lamp'], 0.06, 4.8, unreal.Color(r=255, g=214, b=160), 8.5, 'Fire', falloff=1.9)
        lamp('Cave light', spots['cave'], 0.0, 1.2, unreal.Color(r=255, g=200, b=140), 5.5, 'Fire', falloff=1.6).set_editor_property('cast_shadows', False)
        for k, at in enumerate(spots['windows']):
            lamp(f'Window light {k}', at, 0.0, 1.6, unreal.Color(r=255, g=196, b=120), 4.0, 'Fire', falloff=2.0)
        card('Flame', 'card_lamp_story', {slot: unreal.load_asset(f'{OURS}/M_Story_{slot}') for slot in ('Flame', 'Core')}, spots['flame'], 0.0)


class RealNight(night.RealNight):
    GAME = GAME
    LAMP_SIZE = 1.2

    @classmethod
    def surfaces(cls):
        return with_ours(super().surfaces(), 'Real', 'Straw', 'Clay', 'Window')

    @classmethod
    def cast(cls):
        return {name: cls.cloth for name in ('mary', 'joseph', 'jesus', 'elder', 'younger', 'youth', 'sheep', 'beasts')}

    @classmethod
    def tune_part(cls, name, part):
        super().tune_part(name, part)
        if name == 'oil_lamp':  # the flame's own light, a hand away, would turn the bowl and its cords white
            put(part, lighting_channels=unreal.LightingChannels(channel0=False, channel1=True))

    @staticmethod
    def lamps(spots):
        lamp('Lamp light', spots['lamp'], 0.10, 17.0, unreal.Color(r=255, g=192, b=130), 30, 'Fire', size=7)
        for label, spot, candela, colour in (('Cave light', 'cave', 5.0, (188, 124)), ('Yard light', 'yard', 3.0, (196, 136))):
            soft = lamp(label, spots[spot], 0.0, candela, unreal.Color(r=255, g=colour[0], b=colour[1]), 9, 'Fire', size=35)
            put(soft, cast_shadows=False, lighting_channels=unreal.LightingChannels(channel0=True, channel1=True))
        for k, at in enumerate(spots['windows']):
            lamp(f'Window light {k}', at, 0.0, 1.2, unreal.Color(r=255, g=158, b=80), 12, 'Fire', size=20)
        card('Flame', 'card_lamp', {'Flame': unreal.load_asset(f'{MATERIALS}/M_Real_Flame')}, spots['flame'], 0.0)


night.run(sys.argv[1:], DATA, GAME, story_materials, real_materials, RealNight, StoryNight)
