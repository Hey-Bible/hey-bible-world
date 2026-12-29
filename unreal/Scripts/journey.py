"""Builds the land from Nazareth to Bethlehem in Unreal, in two looks.

    UnrealEditor-Cmd unreal/HeyBibleWorld.uproject -run=pythonscript -script="<this file> [models] [materials] [levels]"

Run unreal/Models/journey.py and temple.py first, and bethlehem.py: its houses, trees and materials are used here
too. Makes /Game/Journey/Realistic and /Game/Journey/Storybook, and /Game/Journey/Map for the view from
far above.
"""
import importlib
import json
import os
import sys

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import looks  # noqa: E402
import scene  # noqa: E402

for module in (looks, scene):
    importlib.reload(module)  # a live editor keeps the old module between runs

ROOT = os.path.dirname(os.path.dirname(HERE))
DATA = os.path.join(ROOT, 'build', 'unreal', 'journey')
GAME = '/Game/Journey'
ROADS = {'Realistic': 'road', 'Storybook': 'road_story', 'Map': 'road_map'}


def map_surface(name, materials):
    """On the map each road has its own colour, and land we made up past the edge of the data is bare paper."""
    if name.startswith('beyond'):
        return materials['Paper']
    return materials[{'road_map_hills': 'Route_A', 'road_map_valley': 'Route_B'}.get(name, 'Land')]


def build_level(look, layout, temple):
    path = f'{GAME}/{look.NAME}'
    scene.open_empty(path)
    materials = look.surfaces() | looks.temple_materials(look.PREFIX)
    materials['Land'] = materials['Country']
    for name, (x, y) in layout['land'].items():
        if name.startswith('road_') and name.rsplit('_', 1)[0] != ROADS[look.NAME]:
            continue  # each look has its own width of road
        actor = scene.mesh_actor(name, materials | {'Land': map_surface(name, materials)} if look is looks.Map else materials)
        actor.set_actor_location(unreal.Vector(x * 100, -y * 100, 0), False, False)
        if name.startswith(('road_', 'river')):
            actor.static_mesh_component.set_cast_shadow(False)  # a strip just above the ground would throw a black edge
    everything = layout['items'] | temple['items'] if look is not looks.Map else {}
    for name, items in sorted(everything.items()):
        part = scene.instances(look.model(name), items[::look.every(name)], materials)
        look.tune_part(name, part)
        if name.startswith(('olive', 'palm', 'shrub', 'rock')):
            # Too many, and too spread out, to be worth bouncing light off.
            part.set_editor_property('affect_dynamic_indirect_lighting', False)
    look.light(scene.actors, wide=True)
    x, y, z = layout['start']
    start = scene.actors.spawn_actor_from_class(unreal.PlayerStart, unreal.Vector(x * 100, -y * 100, z * 100), unreal.Rotator(0, 0, 90))
    start.set_actor_label('Start')
    if not scene.levels.save_current_level():
        raise RuntimeError(f'could not save {path}')
    unreal.log(f'BUILT {path}: {len(scene.actors.get_all_level_actors())} actors')


def main(words):
    steps = words or ['models', 'materials', 'levels']
    unknown = set(steps) - {'models', 'materials', 'levels'}
    if unknown:
        raise RuntimeError(f'Unknown step: {", ".join(sorted(unknown))}')
    if 'models' in steps:
        scene.import_models(os.path.join(DATA, 'models'), f'{GAME}/Meshes')
    if 'materials' in steps:
        looks.build_temple()
    if 'levels' in steps:
        with open(os.path.join(DATA, 'layout.json')) as f:
            layout = json.load(f)
        with open(os.path.join(DATA, 'temple.json')) as f:
            temple = json.load(f)
        for look in (looks.Realistic, looks.Storybook, looks.Map):
            build_level(look, layout, temple)


main(sys.argv[1:])
