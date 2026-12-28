"""Builds the Bethlehem scene in Unreal from the models of unreal/Models/build.py, in two looks.

    UnrealEditor-Cmd unreal/HeyBibleWorld.uproject -run=pythonscript -script="<this file> [assets | models | textures] [materials | real | story] [levels]"

With no words it does everything. /Game/Bethlehem/Realistic and /Game/Bethlehem/Storybook hold the
same land, houses, trees and camera; only the surfaces, the light and the ink lines differ.
"""
import hashlib
import importlib
import json
import os
import sys

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import looks  # noqa: E402

importlib.reload(looks)  # a live editor keeps the old module between runs

ROOT = os.path.dirname(os.path.dirname(HERE))
DATA = os.path.join(ROOT, 'build', 'unreal', 'bethlehem-judah')
SURFACES = os.path.join(ROOT, 'sources', 'cache', 'polyhaven-surfaces')
GAME = '/Game/Bethlehem'
MESHES, TEXTURES = f'{GAME}/Meshes', f'{GAME}/Textures'
MESH_SETTINGS = 1  # raise this when tune_mesh changes, so unchanged models are imported again
LAND = ('land_near', 'land_far')

assets = unreal.EditorAssetLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)


def digest(file):
    with open(file, 'rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def import_models():
    pipeline = unreal.InterchangeGenericAssetsPipeline()
    pipeline.material_pipeline.set_editor_property('import_materials', False)
    pipeline.material_pipeline.texture_pipeline.set_editor_property('import_textures', False)
    pipeline.mesh_pipeline.set_editor_property('build_nanite', True)
    pipeline.mesh_pipeline.set_editor_property('generate_lightmap_u_vs', False)
    pipeline.mesh_pipeline.set_editor_property('collision', False)
    pipeline.common_meshes_properties.set_editor_property('recompute_normals', False)
    pipeline.common_meshes_properties.set_editor_property('recompute_tangents', False)
    pipeline.set_editor_property('use_source_name_for_asset', True)
    manager = unreal.InterchangeManager.get_interchange_manager_scripted()
    folder = os.path.join(DATA, 'models')
    for name in sorted(f[:-4] for f in os.listdir(folder) if f.endswith('.glb')):
        path, file = f'{MESHES}/{name}', os.path.join(folder, f'{name}.glb')
        stamp = f'{digest(file)} {MESH_SETTINGS}'
        if assets.does_asset_exist(path):
            if assets.get_metadata_tag(unreal.load_asset(path), 'SourceStamp') == stamp:
                continue
            assets.delete_asset(path)
        source = unreal.InterchangeManager.create_source_data(file)
        options = unreal.ImportAssetParameters(is_automated=True, replace_existing=True, override_pipelines=[unreal.SoftObjectPath(pipeline.get_path_name())])
        if not manager.import_asset(MESHES, source, options):
            raise RuntimeError(f'could not import {name}')
        mesh = unreal.load_asset(path)
        if not isinstance(mesh, unreal.StaticMesh):
            raise RuntimeError(f'{path} is not a mesh. The folder has {assets.list_assets(MESHES)}')
        tune_mesh(mesh, name)
        assets.set_metadata_tag(mesh, 'SourceStamp', stamp)
        assets.save_loaded_asset(mesh)
        unreal.log(f'IMPORTED {name} {mesh.get_bounding_box()}')


def tune_mesh(mesh, name):
    nanite = mesh.get_editor_property('nanite_settings')
    nanite.enabled = True
    if name.startswith(('olive', 'tuft', 'shrub')):
        # Thin leaves would vanish with distance; this grows the ones that stay to cover for the rest.
        nanite.shape_preservation = unreal.NaniteShapePreservation.PRESERVE_AREA
    if name == 'land_near':
        nanite.position_precision = 0  # 1 cm
    mesh.set_editor_property('nanite_settings', nanite)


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


def place(item, base=0.0):
    """Metres east, north, up and a yaw anticlockwise from above, as an Unreal transform (y runs south)."""
    x, y, z, yaw, scale = item
    return unreal.Transform(unreal.Vector(x * 100, -y * 100, z * 100), unreal.Rotator(0, 0, -yaw), unreal.Vector(scale, scale, scale))


def mesh_actor(name, materials):
    mesh = unreal.load_asset(f'{MESHES}/{name}')
    actor = actors.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector())
    actor.set_actor_label(name)
    part = actor.static_mesh_component
    part.set_static_mesh(mesh)
    dress(part, mesh, materials)
    return actor


def dress(part, mesh, materials):
    for index, slot in enumerate(mesh.static_materials):
        part.set_material(index, materials[str(slot.material_slot_name)])


def instances(name, items, materials):
    """One actor that draws every copy of a mesh."""
    actor = actors.spawn_actor_from_class(unreal.Actor, unreal.Vector())
    actor.set_actor_label(f'{name}_all')
    system = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    root = system.k2_gather_subobject_data_for_instance(actor)[0]
    handle, reason = system.add_new_subobject(unreal.AddNewSubobjectParams(parent_handle=root, new_class=unreal.InstancedStaticMeshComponent))
    part = actor.get_component_by_class(unreal.InstancedStaticMeshComponent)
    if not part:
        raise RuntimeError(f'could not add instances of {name}: {reason}')
    mesh = unreal.load_asset(f'{MESHES}/{name}')
    part.set_static_mesh(mesh)
    dress(part, mesh, materials)
    part.add_instances([place(i) for i in items], False, True)
    return part


def open_empty(path):
    """Opens the level with nothing in it. An existing one is emptied, since a live editor cannot delete and remake it."""
    if not assets.does_asset_exist(path):
        if not levels.new_level(path):
            raise RuntimeError(f'could not make {path}')
        return
    if not levels.load_level(path):
        raise RuntimeError(f'could not open {path}')
    for actor in actors.get_all_level_actors():
        actors.destroy_actor(actor)


def build_level(look, layout):
    path = f'{GAME}/{look.NAME}'
    open_empty(path)
    materials = look.surfaces()
    for name in LAND:
        mesh_actor(name, materials)
    for name, items in sorted(layout['items'].items()):
        part = instances(look.model(name), items[::look.every(name)], materials)
        look.tune_part(name, part)
    look.light(actors)
    x, y, z = layout['shots']['street']['keys'][0]['at']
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
        import_models()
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
