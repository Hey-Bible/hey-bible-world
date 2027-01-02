"""What the scene scripts share: importing models, and putting them into a level."""
import hashlib
import os
import zlib

import unreal

MESH_SETTINGS = 1  # raise this when tune_mesh changes, so unchanged models are imported again
MESHES = ('/Game/Bethlehem/Meshes', '/Game/Journey/Meshes', '/Game/Shepherds/Meshes', '/Game/Birth/Meshes', '/Game/Magi/Meshes', '/Game/Annunciation/Meshes', '/Game/Visitation/Meshes')

assets = unreal.EditorAssetLibrary
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)


# Nanite draws a simpler mesh until the fine one is loaded: after a cut, a lamp niche in a flat wall was a triangle for two
# frames. These are imported without it. Turning it off after the import keeps the simple mesh.
EXACT = ('magi_house',)

# The house of Zechariah and Elizabeth has most of its plaster left. Two scenes play there, and it is the same house.
SEEDS = {'terrace': 719041380}


def digest(file):
    with open(file, 'rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def import_models(folder, target, nanite=True):
    """Imports every .glb of a folder. A model that has not changed since the last time is skipped."""
    pipeline = unreal.InterchangeGenericAssetsPipeline()
    pipeline.material_pipeline.set_editor_property('import_materials', False)
    pipeline.material_pipeline.texture_pipeline.set_editor_property('import_textures', False)
    pipeline.mesh_pipeline.set_editor_property('generate_lightmap_u_vs', False)
    pipeline.mesh_pipeline.set_editor_property('collision', False)
    pipeline.common_meshes_properties.set_editor_property('recompute_normals', False)
    pipeline.common_meshes_properties.set_editor_property('recompute_tangents', False)
    pipeline.set_editor_property('use_source_name_for_asset', True)
    manager = unreal.InterchangeManager.get_interchange_manager_scripted()
    for name in sorted(f[:-4] for f in os.listdir(folder) if f.endswith('.glb')):
        plain = name in EXACT or not nanite
        path, file = f'{target}/{name}', os.path.join(folder, f'{name}.glb')
        stamp = f'{digest(file)} {MESH_SETTINGS}' + (' without nanite' if plain else '')
        if assets.does_asset_exist(path):
            if assets.get_metadata_tag(unreal.load_asset(path), 'SourceStamp') == stamp:
                continue
            assets.delete_asset(path)
        pipeline.mesh_pipeline.set_editor_property('build_nanite', not plain)
        source = unreal.InterchangeManager.create_source_data(file)
        options = unreal.ImportAssetParameters(is_automated=True, replace_existing=True, override_pipelines=[unreal.SoftObjectPath(pipeline.get_path_name())])
        if not manager.import_asset(target, source, options):
            raise RuntimeError(f'could not import {name}')
        mesh = unreal.load_asset(path)
        if not isinstance(mesh, unreal.StaticMesh):
            raise RuntimeError(f'{path} is not a mesh. The folder has {assets.list_assets(target)}')
        tune_mesh(mesh, name)
        assets.set_metadata_tag(mesh, 'SourceStamp', stamp)
        assets.save_loaded_asset(mesh)
        unreal.log(f'IMPORTED {name} {mesh.get_bounding_box()}')


def tune_mesh(mesh, name):
    if name.startswith(('card_', 'lamp')):
        plain = mesh.get_editor_property('nanite_settings')
        plain.enabled = False  # Nanite cannot draw see-through surfaces
        mesh.set_editor_property('nanite_settings', plain)
        return
    leafy = name.startswith(('olive', 'palm', 'tuft', 'shrub'))
    close = name == 'land_near' or name.startswith('ground_')
    if not leafy and not close:
        return  # the import has already built it for Nanite, and any change here builds it again
    nanite = mesh.get_editor_property('nanite_settings')
    nanite.enabled = True
    if leafy:
        # Thin leaves would vanish with distance; this grows the ones that stay to cover for the rest.
        nanite.shape_preservation = unreal.NaniteShapePreservation.PRESERVE_AREA
    if close:
        nanite.position_precision = 0  # 1 cm
    mesh.set_editor_property('nanite_settings', nanite)


def place(item):
    """Metres east, north, up and a yaw anticlockwise from above, as an Unreal transform (y runs south)."""
    x, y, z, yaw, scale = item
    return unreal.Transform(unreal.Vector(x * 100, -y * 100, z * 100), unreal.Rotator(0, 0, -yaw), unreal.Vector(scale, scale, scale))


def find_mesh(name):
    for folder in MESHES:
        if assets.does_asset_exist(f'{folder}/{name}'):
            return unreal.load_asset(f'{folder}/{name}')
    raise RuntimeError(f'No mesh called {name} in {", ".join(MESHES)}')


def mesh_actor(name, materials):
    mesh = find_mesh(name)
    actor = actors.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector())
    actor.set_actor_label(name)
    part = actor.static_mesh_component
    part.set_static_mesh(mesh)
    dress(part, mesh, materials)
    return actor


def dress(part, mesh, materials):
    for index, slot in enumerate(mesh.static_materials):
        part.set_material(index, materials[str(slot.material_slot_name)])


def seed(name):
    """What the copies of a mesh draw their differences from, such as how much plaster is left on a wall. Without one, Unreal
    takes another number each time a level is built, and a house looks different in every scene and after every build."""
    return SEEDS.get(name) or zlib.crc32(name.encode()) % 2 ** 31 or 1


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
    mesh = find_mesh(name)
    part.set_static_mesh(mesh)
    part.set_editor_property('instancing_random_seed', seed(name))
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
