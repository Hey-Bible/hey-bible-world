"""Builds the shepherds' field (Luke 2:8-14) in Unreal, at night, in two looks.

    UnrealEditor-Cmd unreal/HeyBibleWorld.uproject -run=pythonscript -script="<this file> [models] [cast] [materials] [levels] [real | story]"

With no steps it does all of them. `real` or `story` does the materials and levels of one look only.

Run the scripts of the journey first: the land, houses, trees and daytime materials are theirs. Then
unreal/Models/shepherds.py and cast_story.py (and cast_real.py). The realistic look also needs faces.py, which needs
"MetaHuman Creator Core Data"; `story` builds the storybook look without it. Makes /Game/Shepherds/Realistic and
/Game/Shepherds/Storybook. render.py moves what is tagged here: see play_scene there.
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
from looks import Graph, Property, linear  # noqa: E402
from night import GLOWS, MATERIALS, Blend, Shading, card, cast_material, cue_inputs, flat, glowing, lamp, on_card, real_clothes, sky_inputs, story_colours, variant, village  # noqa: E402

DATA = os.path.join(os.path.dirname(os.path.dirname(HERE)), 'build', 'unreal', 'shepherds')
GAME = '/Game/Shepherds'


# ---- Materials ----

def real_cast():
    solid = cast_material('M_Real_Cast')
    parents = {'hair': cast_material('M_Real_CastHair', blend_mode=Blend.BLEND_MASKED, opacity_mask_clip_value=0.4, dithered_lod_transition=False),
               'skin': cast_material('M_Real_CastSkin', shading_model=Shading.MSM_SUBSURFACE_PROFILE)}
    nothing = Graph('M_Real_none', MATERIALS, blend_mode=Blend.BLEND_MASKED, used_with_geometry_cache=True)
    nothing.out(nothing.node('Constant', r=0.0), Property.MP_OPACITY_MASK)
    nothing.done()
    variant('M_Real_fire_stone', solid, {'Tint': (0.20, 0.17, 0.14)}, {'Rough': 0.9})
    variant('M_Real_fire_brown', solid, {'Tint': (0.035, 0.024, 0.017)}, {'Rough': 0.95})


def story_materials(heading):
    glowing('M_Story_Night', 'story_sky_night', sky_inputs(heading))
    glowing('M_Story_Glory', 'story_glory', lambda g: {**on_card(g), **cue_inputs(g, 'Glory', 'Clock')}, cover=True, blend_mode=Blend.BLEND_TRANSLUCENT,
            allow_translucent_custom_depth_writes=True, opacity_mask_clip_value=0.62)
    flat('M_Story_Lamp', linear('light'), 1.0)
    looks.ink('story_ink_night', 'M_Story_InkNight', MATERIALS)
    cloth = Graph('M_Story_Cast', MATERIALS, tangent_space_normal=False, used_with_geometry_cache=True)
    looks.toon_surface(cloth, cloth.node('VectorParameter', parameter_name='Colour'), unreal.load_asset(f'{looks.FOLDER}/TP_Story'))
    glow = Graph('M_Story_CastGlow', MATERIALS, shading_model=Shading.MSM_UNLIT, used_with_geometry_cache=True)
    glow.out(glow.node('VectorParameter', parameter_name='Colour'), Property.MP_EMISSIVE_COLOR)
    glow.done()
    story_colours(GAME, 'people', 'sheep', 'fire')


def real_materials(heading):
    glowing('M_Real_Night', 'real_sky_night', sky_inputs(heading))
    glowing('M_Real_Glory', 'real_glory', lambda g: {**on_card(g), **cue_inputs(g, 'Glory', 'Clock')}, cover=True, blend_mode=Blend.BLEND_ADDITIVE)
    glowing('M_Real_Flame', 'real_fire', lambda g: {**on_card(g), **cue_inputs(g, 'Clock')}, blend_mode=Blend.BLEND_ADDITIVE)
    flat('M_Real_Lamp', (1.0, 0.52, 0.18), 6.0)
    real_cast()
    real_clothes(DATA, GAME)


# ---- The fire, the angel and the village ----

class StoryNight(night.StoryNight):
    GAME = GAME

    @classmethod
    def cast(cls):
        def fire(role):
            return cls.cloth(f'{role}_glow' if role in GLOWS else role)

        return {'people': cls.cloth, 'sheep': cls.cloth, 'fire': fire}

    @staticmethod
    def lamps(spots):
        lamp('Fire light', spots['fire'], 0.75, 5.0, unreal.Color(r=255, g=176, b=96), 9, 'Fire', falloff=2.2)
        lamp('Glory light', spots['angel'], 2.3, 3.9, unreal.Color(r=255, g=234, b=196), 70, 'Glory', falloff=2.6)
        village(spots['village'], 2.4, unreal.Color(r=255, g=200, b=136))
        card('Angel', 'card_glory', {'Glory': unreal.load_asset(f'{MATERIALS}/M_Story_Glory')}, spots['angel'], 2.5, render_custom_depth=True)


class RealNight(night.RealNight):
    GAME = GAME

    @classmethod
    def cast(cls):
        def fire(role):
            return cls.cloth('none' if role in GLOWS else f'fire_{role}')

        return {**{n: cls.cloth for n in ('elder', 'younger', 'youth', 'sheep')}, 'Story/fire': fire}

    @staticmethod
    def lamps(spots):
        lamp('Fire light', spots['fire'], 0.55, 10.0, unreal.Color(r=255, g=164, b=86), 30, 'Fire', size=14)
        lamp('Glory light', spots['angel'], 2.2, 330.0, unreal.Color(r=255, g=222, b=178), 400, 'Glory', size=45)
        village(spots['village'], 1.5, unreal.Color(r=255, g=184, b=116))
        card('Angel', 'card_glory', {'Glory': unreal.load_asset(f'{MATERIALS}/M_Real_Glory')}, spots['angel'], 2.1)
        card('Flames', 'card_flame', {'Flame': unreal.load_asset(f'{MATERIALS}/M_Real_Flame')}, spots['fire'], 0.02)


night.run(sys.argv[1:], DATA, GAME, story_materials, real_materials, RealNight, StoryNight)
