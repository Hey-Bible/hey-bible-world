"""Builds Gabriel's visit to Zechariah in the temple (Luke 1:8-20) in Unreal, in two looks.

    UnrealEditor-Cmd unreal/HeyBibleWorld.uproject -run=pythonscript -script="<this file> [models] [cast] [materials] [levels] [real | story]"

Run journey.py, shepherds.py and annunciation.py first: the materials of the temple come from the first, what the cast's materials and the
flames are made from comes from the second, and the light around Gabriel from the third. Then unreal/Models/incense.py and
cast_story.py (and cast_real.py). The realistic look also needs faces.py. Makes /Game/Incense/Realistic and /Game/Incense/Storybook.
"""
import importlib
import os
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import courts  # noqa: E402

importlib.reload(courts)  # a live editor keeps the old module between runs
import looks  # noqa: E402
import night  # noqa: E402
from looks import linear, put  # noqa: E402
from night import MATERIALS, Blend, card, cue_inputs, glowing, lamp, on_card, variant  # noqa: E402

OURS = '/Game/Incense/Materials'
GLOW = '/Game/Annunciation/Materials'
FIRE, WARM, DAY = unreal.Color(r=255, g=190, b=118), unreal.Color(r=255, g=232, b=196), unreal.Color(r=216, g=230, b=255)
OWN = ('Gilt', 'Coals', 'Ash', 'Bread')
ROOM_M = 40.0  # further than any wall


def surfaces(look):
    """What the things in the room are made of. The walls, the floor and the curtains have the materials of the temple."""
    return {slot: unreal.load_asset(f'{OURS}/M_{look}_{slot}') for slot in OWN}


def materials(look):
    def inputs(g):
        return {**on_card(g), **cue_inputs(g, 'Glory', 'Host', 'Clock')}
    glowing(f'M_{look}_Smoke', f'{look.lower()}_smoke', inputs, cover=True, folder=OURS, blend_mode=Blend.BLEND_TRANSLUCENT)
    shines = Blend.BLEND_TRANSLUCENT if look == 'Story' else Blend.BLEND_ADDITIVE  # like the light around him
    glowing(f'M_{look}_Dawning', f'{look.lower()}_dawning', inputs, cover=True, folder=OURS, blend_mode=shines)
    if look == 'Real':
        looks.real('Gilt', 'real_gilt', (), '', True, metal=True, home=OURS)
        glowing('M_Real_Coals', 'real_coals', lambda g: {'WP': g.node('WorldPosition'), **cue_inputs(g, 'Host', 'Clock', 'Fire')}, folder=OURS)
        solid = unreal.load_asset(f'{MATERIALS}/M_Real_Cast')
        for slot, tint, rough in (('Ash', (0.10, 0.085, 0.07), 0.95), ('Bread', (0.47, 0.29, 0.13), 0.85)):
            variant(f'M_Real_{slot}', solid, {'Tint': tint}, {'Rough': rough}, folder=OURS)
        return
    looks.toon('Gilt', 'story_gilt', unreal.load_asset(f'{looks.FOLDER}/TP_Story'), home=OURS)
    cloth, glow = (unreal.load_asset(f'{MATERIALS}/M_Story_{kind}') for kind in ('Cast', 'CastGlow'))
    for slot, role, parent in (('Ash', 'brown', cloth), ('Bread', 'wheat-deep', cloth), ('Coals', 'terracotta', glow), ('Flame', 'flame', glow), ('Core', 'flame-core', glow)):
        variant(f'M_Story_{slot}', parent, {'Colour': linear(role)}, folder=OURS)


def light(look, spots):
    """Seven lamps, the coals, some day at the door, and the light that comes with Gabriel. The sun does not get in."""
    real = look == 'Real'

    def shine(label, at, above, strong, colour, reach, cue='Fire', size=10.0, falloff=0.0, shadows=False):
        part = lamp(label, at, above, strong, colour, reach, cue, size=size, falloff=falloff)
        put(part, cast_shadows=shadows)
        if not cue:
            part.get_owner().tags = []
    if real:
        shine('Lampstand light', spots['lamps'], 0.16, 26.0, FIRE, ROOM_M, size=26, shadows=True)
        shine('Room light', spots['room'], 0.0, 34.0, WARM, 18, size=150)
        shine('High light', spots['high'], 0.0, 60.0, FIRE, 26, size=200)
        shine('Coals light', spots['altar'], 0.22, 0.45, unreal.Color(r=255, g=150, b=80), 3, size=12)
        shine('Face light', spots['face'], 0.0, 11.0, WARM, 7, size=80)
        shine('Door light', spots['door'], 0.0, 26.0, DAY, 12, '', size=120)
        shine('Gabriel light', spots['angel'], 0.0, 17.0, WARM, 12, 'Glory', size=40)
    else:
        shine('Lampstand light', spots['lamps'], 0.16, 1.5, FIRE, 9.0, falloff=1.4, shadows=True)
        shine('Room light', spots['room'], 0.0, 1.1, WARM, 14.0, falloff=1.1)
        shine('High light', spots['high'], 0.0, 0.8, WARM, 18.0, falloff=1.0)
        shine('Coals light', spots['altar'], 0.25, 0.7, FIRE, 2.0, falloff=1.6)
        shine('Door light', spots['door'], 0.0, 0.7, DAY, 7.0, '', falloff=1.3)
        shine('Gabriel light', spots['angel'], 0.0, 1.5, WARM, 5.5, 'Glory', falloff=1.5)
    flame = {'Flame': unreal.load_asset(f'{MATERIALS}/M_Real_Flame')} if real else {slot: unreal.load_asset(f'{OURS}/M_Story_{slot}') for slot in ('Flame', 'Core')}
    for k, at in enumerate(spots['flames']):
        card(f'Flame {k}', 'card_lamp' if real else 'card_flame_drawn', flame, at, -0.012)
    card('Smoke', 'card_smoke', {'Smoke': unreal.load_asset(f'{OURS}/M_{look}_Smoke')}, spots['altar'], 0.02)
    card('Light before the angel', 'card_dawning', {'Dawning': unreal.load_asset(f'{OURS}/M_{look}_Dawning')}, spots['angel'], -0.1)


def more(look):
    """One recording of the hull around Gabriel serves both looks."""
    return {'Story/glow': lambda slot: unreal.load_asset(f'{GLOW}/M_{look}_Aura')}


courts.run(sys.argv[1:], 'incense', ('zechariah', 'gabriel'), sun=courts.nothing, surfaces=surfaces, light=light, more=more, materials=materials)
