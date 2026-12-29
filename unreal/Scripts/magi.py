"""Builds the visit of the wise men (Matthew 2:9-11) in Unreal, at night, in two looks.

    UnrealEditor-Cmd unreal/HeyBibleWorld.uproject -run=pythonscript -script="<this file> [models] [cast] [materials] [levels] [real | story]"

The steps are those of shepherds.py. Run that script and birth.py first: the night comes from the field, and the rock, the
shelter and the hanging lamp from the birth. Then unreal/Models/magi.py, room.py and cast_story.py (and cast_real.py). The
realistic look also needs faces.py, which needs "MetaHuman Creator Core Data"; `story` builds the storybook look without
it. Makes /Game/Magi/Realistic and /Game/Magi/Storybook.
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
from night import MATERIALS, Blend, card, cue_inputs, flat, glowing, lamp, on_card, real_clothes, sky_inputs, story_colours, variant  # noqa: E402

DATA = os.path.join(os.path.dirname(os.path.dirname(HERE)), 'build', 'unreal', 'magi')
GAME = '/Game/Magi'
OURS = f'{GAME}/Materials'
SLOTS = ('Straw', 'Clay', 'Window', 'Plaster', 'Earth', 'Wool')
PEOPLE = ('mary', 'jesus', 'magus1', 'magus2', 'magus3')


def story_materials(heading):
    glowing('M_Story_Night', 'story_sky_night', sky_inputs(heading, clouds=0.0), folder=OURS)
    story_colours(GAME, 'people')
    cloth = unreal.load_asset(f'{MATERIALS}/M_Story_Cast')
    for slot, role in (('Straw', 'wheat'), ('Clay', 'terracotta'), ('Plaster', 'cream-deep'), ('Earth', 'wheat-deep'), ('Wool', 'sage')):
        variant(f'M_Story_{slot}', cloth, {'Colour': linear(role)}, folder=OURS)
    glow = unreal.load_asset(f'{MATERIALS}/M_Story_CastGlow')
    for slot, role in (('Window', 'light-edge'), ('Flame', 'flame'), ('Core', 'flame-core'), ('Rays', 'light-edge'), ('Edge', 'light'), ('StarCore', 'light-core')):
        variant(f'M_Story_{slot}', glow, {'Colour': linear(role)}, folder=OURS)


def real_materials(heading):
    glowing('M_Real_Night', 'real_sky_night', sky_inputs(heading), folder=OURS)
    glowing('M_Real_Star', 'real_star', lambda g: {**on_card(g), **cue_inputs(g, 'Clock')}, folder=OURS, blend_mode=Blend.BLEND_ADDITIVE)
    solid = unreal.load_asset(f'{MATERIALS}/M_Real_Cast')
    for slot, tint, rough in (('Straw', (0.36, 0.27, 0.14), 0.8), ('Clay', (0.30, 0.15, 0.08), 0.75), ('Plaster', (0.46, 0.41, 0.33), 0.95),
                              ('Earth', (0.25, 0.18, 0.12), 0.95), ('Wool', (0.24, 0.20, 0.15), 0.95)):
        variant(f'M_Real_{slot}', solid, {'Tint': tint}, {'Rough': rough}, folder=OURS)
    flat('M_Real_Window', (1.0, 0.50, 0.17), 0.9, OURS)
    real_clothes(DATA, GAME)


def ours(prefix, *slots):
    return {slot: unreal.load_asset(f'{OURS}/M_{prefix}_{slot}') for slot in slots}


class StoryNight(night.StoryNight):
    GAME = GAME
    LAMP_SIZE = 3.0

    @staticmethod
    def model(name):
        return 'shelter_story' if name == 'shelter' else looks.Storybook.model(name)

    @classmethod
    def surfaces(cls):
        return super().surfaces() | ours('Story', *SLOTS)

    @classmethod
    def cast(cls):
        return {'people': cls.cloth}

    @staticmethod
    def lamps(spots):
        lamp('Lamp light', spots['lamp'], 0.06, 2.1, unreal.Color(r=255, g=214, b=160), 8.5, 'Fire', falloff=1.6)
        soft = lamp('Room light', spots['room'], 0.0, 0.55, unreal.Color(r=255, g=206, b=150), 7.0, 'Fire', falloff=1.4)
        put(soft, cast_shadows=False)
        lamp('Door light', spots['door'], 0.0, 2.2, unreal.Color(r=255, g=200, b=130), 6.0, 'Fire', falloff=1.8).set_editor_property('cast_shadows', False)
        lamp('Star light', spots['star'], -1.0, 1.4, unreal.Color(r=236, g=236, b=255), 22.0, 'Fire', falloff=1.2)
        for k, at in enumerate(spots['windows']):
            lamp(f'Window light {k}', at, 0.0, 1.6, unreal.Color(r=255, g=196, b=120), 4.0, 'Fire', falloff=2.0)
        for k, at in enumerate([spots['flame'], *spots['niches']]):
            card(f'Flame {k}', 'card_lamp_story', ours('Story', 'Flame', 'Core'), at, 0.0)
        card('Star', 'card_star_story', ours('Story', 'Rays', 'Edge') | {'Core': unreal.load_asset(f'{OURS}/M_Story_StarCore')}, spots['star'], 0.0)


class RealNight(night.RealNight):
    GAME = GAME
    LAMP_SIZE = 1.2

    @classmethod
    def surfaces(cls):
        return super().surfaces() | ours('Real', *SLOTS)

    @classmethod
    def cast(cls):
        return {name: cls.cloth for name in PEOPLE}

    @classmethod
    def tune_part(cls, name, part):
        super().tune_part(name, part)
        if name in ('oil_lamp', 'wall_lamp'):  # the flame's own light, a hand away, would turn the clay white, and throw its cords across a whole wall
            put(part, lighting_channels=unreal.LightingChannels(channel0=False, channel1=True), cast_shadow=False)

    @staticmethod
    def lamps(spots):
        both = unreal.LightingChannels(channel0=True, channel1=True)
        lamp('Lamp light', spots['lamp'], 0.10, 10.0, unreal.Color(r=255, g=218, b=180), 30, 'Fire', size=7)
        put(lamp('Room light', spots['room'], 0.0, 5.0, unreal.Color(r=255, g=222, b=188), 9, 'Fire', size=45), cast_shadows=False, lighting_channels=both)
        lamp('Door light', spots['door'], 0.0, 7.0, unreal.Color(r=255, g=186, b=120), 9, 'Fire', size=30).set_editor_property('cast_shadows', False)
        lamp('Star light', spots['star'], -0.5, 170.0, unreal.Color(r=206, g=222, b=255), 60, 'Fire', size=30)
        for k, at in enumerate(spots['niches']):
            lamp(f'Niche light {k}', at, 0.10, 0.22, unreal.Color(r=255, g=186, b=120), 6, 'Fire', size=3)
        for k, at in enumerate(spots['windows']):
            lamp(f'Window light {k}', at, 0.0, 1.2, unreal.Color(r=255, g=158, b=80), 12, 'Fire', size=20)
        for k, at in enumerate([spots['flame'], *spots['niches']]):
            card(f'Flame {k}', 'card_lamp', {'Flame': unreal.load_asset(f'{MATERIALS}/M_Real_Flame')}, at, 0.0)
        card('Star', 'card_star', {'Star': unreal.load_asset(f'{OURS}/M_Real_Star')}, spots['star'], 0.0)


night.run(sys.argv[1:], DATA, GAME, story_materials, real_materials, RealNight, StoryNight)
