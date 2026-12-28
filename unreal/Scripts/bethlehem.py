"""Builds the Bethlehem scene in Unreal from the models of unreal/Models/build.py, in two looks.

    UnrealEditor-Cmd unreal/HeyBibleWorld.uproject -run=pythonscript -script="<this file> [assets | models | textures] [materials | real | story] [levels]"

With no words it does everything. /Game/Bethlehem/Realistic and /Game/Bethlehem/Storybook hold the
same land, houses, trees and camera; only the surfaces, the light and the ink lines differ.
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
DATA = os.path.join(ROOT, 'build', 'unreal', 'bethlehem-judah')
SURFACES = os.path.join(ROOT, 'sources', 'cache', 'polyhaven-surfaces')
GAME = '/Game/Bethlehem'
MESHES, TEXTURES = f'{GAME}/Meshes', f'{GAME}/Textures'
LAND = ('land_near', 'land_far')

assets = unreal.EditorAssetLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
actors, levels = scene.actors, scene.levels


def import_textures():
    tasks = []
    for file in sorted(os.listdir(SURFACES)):
        if not file.endswith('.jpg'):
            continue  # an interrupted fetch leaves <file>.partial behind
        task = unreal.AssetImportTask()
        task.filename, task.destination_path = os.path.join(SURFACES, file), TEXTURES
        task.destination_name = file[:-4].replace('-', '_')
        task.automated, task.replace_existing, task.save = True, True, False
        tasks.append(task)
    tools.import_asset_tasks(tasks)
    for task in tasks:
        texture = unreal.load_asset(f'{TEXTURES}/{task.destination_name}')
        if task.destination_name.endswith('_normal'):
            texture.set_editor_property('compression_settings', unreal.TextureCompressionSettings.TC_NORMALMAP)
            texture.set_editor_property('srgb', False)
        if task.destination_name.endswith('_arm'):
            texture.set_editor_property('compression_settings', unreal.TextureCompressionSettings.TC_MASKS)
            texture.set_editor_property('srgb', False)
        assets.save_loaded_asset(texture)
    unreal.log(f'IMPORTED {len(tasks)} textures')


def build_level(look, layout):
    path = f'{GAME}/{look.NAME}'
    scene.open_empty(path)
    materials = look.surfaces()
    for name in LAND:
        scene.mesh_actor(name, materials)
    for name, items in sorted(layout['items'].items()):
        part = scene.instances(look.model(name), items[::look.every(name)], materials)
        look.tune_part(name, part)
    look.light(actors)
    with open(os.path.join(DATA, 'shots.json')) as f:
        x, y, z = json.load(f)['street']['keys'][0]['at']
    start = actors.spawn_actor_from_class(unreal.PlayerStart, unreal.Vector(x * 100, -y * 100, z * 100), unreal.Rotator(0, 0, -35))
    start.set_actor_label('Start')
    if not levels.save_current_level():
        raise RuntimeError(f'could not save {path}')
    unreal.log(f'BUILT {path}: {len(actors.get_all_level_actors())} actors')


def main(words):
    steps = words or ['assets', 'materials', 'levels']
    unknown = set(steps) - {'assets', 'models', 'textures', 'materials', 'real', 'story', 'levels'}
    if unknown:
        raise RuntimeError(f'Unknown step: {", ".join(sorted(unknown))}')
    if {'assets', 'models'} & set(steps):
        scene.import_models(os.path.join(DATA, 'models'), MESHES)
    if {'assets', 'textures'} & set(steps):
        import_textures()
    if 'materials' in steps:
        looks.build_materials(TEXTURES)
    if 'real' in steps:
        looks.build_materials(TEXTURES, 'Real')
    if 'story' in steps:
        looks.build_materials(TEXTURES, 'Story')
    if 'levels' in steps:
        with open(os.path.join(DATA, 'layout.json')) as f:
            layout = json.load(f)
        for look in (looks.Realistic, looks.Storybook):
            build_level(look, layout)


main(sys.argv[1:])
