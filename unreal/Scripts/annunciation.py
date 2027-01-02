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
from looks import earth, put  # noqa: E402
from night import F3, Blend, cue_inputs, glowing, lamp  # noqa: E402

SLOTS = ('Straw', 'Clay', 'Plaster')
FLEECE = {'Story': 'M_Story_cream', 'Real': 'M_Real_fleece'}  # the wool in her basket is the wool in her hands
OURS = '/Game/Annunciation/Materials'
WARM = unreal.Color(r=255, g=232, b=196)


def surfaces(look):
    """What the yard is made of: the materials of the house of the wise men, and the wool."""
    return {slot: unreal.load_asset(f'/Game/Magi/Materials/M_{look}_{slot}') for slot in SLOTS} | earth(look) | {'Fleece': unreal.load_asset(f'{OURS}/{FLEECE[look]}')}


def light(look, spots):
    """The soft light that comes with Gabriel. It grows with the cue Glory, and lights him, Mary and the wall behind them."""
    if look == 'Story':
        part = lamp('Gabriel light', spots['angel'], 0.0, 1.5, WARM, 5.5, 'Glory', falloff=1.5)
    else:
        part = lamp('Gabriel light', spots['angel'], 0.0, 60.0, WARM, 9.0, 'Glory', size=40)
    put(part, cast_shadows=False)


def aura_inputs(g):
    near = g.node('DepthFade', opacity_default=1.0, fade_distance_default=110.0)  # it has no hard edge where it meets the ground
    facing, place, middle = g.node('VertexNormalWS'), g.node('WorldPosition'), g.node('VertexInterpolator')
    g.link(g.code('aura_middle', F3, {'VN': facing, 'WP': place}), middle)  # reckoned at the corners: in between, a flat face would bend the rays
    return {'VN': facing, 'WP': place, 'Middle': middle, 'Cam': g.node('CameraPositionWS'), 'Side': g.node('TwoSidedSign'), 'Near': near,
            **cue_inputs(g, 'Glory', 'Clock')}


def materials(look):
    """The light that goes with Gabriel wherever he walks."""
    blend = Blend.BLEND_TRANSLUCENT if look == 'Story' else Blend.BLEND_ADDITIVE
    glowing(f'M_{look}_Aura', f'{look.lower()}_aura', aura_inputs, cover=True, folder=OURS, blend_mode=blend, used_with_geometry_cache=True)


def more(look):
    """One recording of the hull around him serves both looks."""
    return {'Story/glow': lambda slot: unreal.load_asset(f'{OURS}/M_{look}_Aura')}


courts.run(sys.argv[1:], 'annunciation', ('mary', 'gabriel'), sun=courts.nothing, surfaces=surfaces, light=light, more=more, materials=materials)
