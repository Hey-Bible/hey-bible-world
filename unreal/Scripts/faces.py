"""Makes the MetaHuman heads of the realistic people.

    UnrealEditor unreal/HeyBibleWorld.uproject -ExecutePythonScript="<this file> [names]" -unattended

Needs the full editor, since saving a picture opens one of its windows, and "MetaHuman Creator Core Data", which the Epic
launcher installs under Options of Unreal 5.9. Works from Epic's ready-made people and without their servers: the skin is
the 1K one that the editor paints itself.
Makes /Game/People/<name>/: the head, its materials and pictures, and build/unreal/people/<name>.json: its size, its
bones at rest and where its hair goes. heads.py puts it on the person in a scene.
"""
import importlib
import json
import os
import sys

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import headfit  # noqa: E402
import people  # noqa: E402

for module in (headfit, people):
    importlib.reload(module)  # a live editor keeps the old module between runs

BROW_CM = 6.9  # so far above the eyes, the depth of the skull is measured
OPTIONAL = '/MetaHumanCharacter/Optional'
library, editing = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary


def fresh(path):
    if library.does_asset_exist(path) and not library.delete_asset(path):
        raise RuntimeError(f'could not replace {path}')
    return path


def blended(system, shares):
    """The numbers of a face between those of several of Epic's people."""
    total = None
    for preset, share in shares.items():
        other = unreal.load_asset(f'{OPTIONAL}/Presets/{preset}')
        if not other or not system.try_add_object_to_edit(other):
            raise RuntimeError(f'{preset} cannot be read')
        try:
            own = system.get_face_model_coefficients(other)
        finally:
            system.remove_object_to_edit(other)
        total = [share * n for n in own] if total is None else [t + share * n for t, n in zip(total, own, strict=True)]
    return total


def dressed(name, look):
    """A copy of one of Epic's people, with the hair and skin of ours, open for editing."""
    path = f'{people.GAME}/{name}/{name}'
    # An open editor cannot make it twice under one name. After choosing another preset, delete the folder first.
    character = unreal.load_asset(path) if library.does_asset_exist(path) else library.duplicate_asset(f'{OPTIONAL}/Presets/{look["preset"]}', path)
    system = unreal.get_editor_subsystem(unreal.MetaHumanCharacterEditorSubsystem)
    if not system.try_add_object_to_edit(character):
        raise RuntimeError(f'{path} cannot be edited')
    if 'blend' in look:
        system.set_face_model_coefficients(character, blended(system, look['blend']))
        system.commit_face_state(character)
    if 'skin' in look:
        settings = character.skin_settings
        skin = settings.skin
        skin.set_editor_properties(look['skin'])
        settings.skin = skin
        system.commit_skin_settings(character, settings)
    return system, character


def kept_texture(texture, folder, kept):
    """The texture itself, or a saved copy when it lives only in the editor's memory. Such a one cannot be saved as
    it is, so it is drawn on a canvas and the canvas is saved."""
    if not texture or not texture.get_path_name().startswith('/Engine/Transient'):
        return texture
    if texture in kept:
        return kept[texture]
    colour = texture.get_editor_property('srgb')
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    side = texture.blueprint_get_size_x()
    kind = unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB if colour else unreal.TextureRenderTargetFormat.RTF_RGBA8
    target = unreal.RenderingLibrary.create_render_target2d(world, side, side, kind)
    target.set_editor_property('target_gamma', 1.0)  # or colours are brightened twice, and brown skin turns pale
    canvas, size, context = unreal.RenderingLibrary.begin_draw_canvas_to_render_target(world, target)
    canvas.draw_texture(texture, unreal.Vector2D(0, 0), size, unreal.Vector2D(0, 0), unreal.Vector2D(1, 1), unreal.LinearColor(1, 1, 1, 1), unreal.BlendMode.BLEND_OPAQUE)
    unreal.RenderingLibrary.end_draw_canvas_to_render_target(world, context)
    path = fresh(f'{folder}/T_{len(kept)}')
    copy = unreal.RenderingLibrary.render_target_create_static_texture2d_editor_only(target, path, texture.get_editor_property('compression_settings'), unreal.TextureMipGenSettings.TMGS_FROM_TEXTURE_GROUP)
    if not copy:
        raise RuntimeError(f'could not save {texture.get_path_name()}')
    copy.set_editor_property('srgb', colour)
    library.save_loaded_asset(copy)
    kept[texture] = copy
    return copy


def kept_material(live, path, folder, kept):
    """A saved copy of a material that the editor made on the fly."""
    if not isinstance(live, unreal.MaterialInstanceDynamic):
        return live
    parent = live.get_editor_property('parent')
    tools = unreal.AssetToolsHelpers.get_asset_tools()
    copy = tools.create_asset(os.path.basename(fresh(path)), os.path.dirname(path), unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    editing.set_material_instance_parent(copy, parent)
    for name in editing.get_scalar_parameter_names(parent):
        editing.set_material_instance_scalar_parameter_value(copy, name, live.get_scalar_parameter_value(name))
    for name in editing.get_vector_parameter_names(parent):
        editing.set_material_instance_vector_parameter_value(copy, name, live.get_vector_parameter_value(name))
    for name in editing.get_texture_parameter_names(parent):
        if 'Animated Delta' in str(name):
            continue  # wrinkles of a moving face; they do not survive as 8-bit pictures, and nobody here frowns
        texture = kept_texture(live.get_texture_parameter_value(name), folder, kept)
        if texture:
            editing.set_material_instance_texture_parameter_value(copy, name, texture)
    editing.update_material_instance(copy)
    library.save_loaded_asset(copy)
    return copy


def hair_material(look, folder):
    """Epic's hair in another colour, or None where theirs is right."""
    if 'hair_colour' not in look:
        return None
    path = fresh(f'{folder}/M_Hair')
    copy = unreal.AssetToolsHelpers.get_asset_tools().create_asset('M_Hair', folder, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    editing.set_material_instance_parent(copy, unreal.load_asset(people.HAIR))
    known = {str(name) for name in editing.get_scalar_parameter_names(copy)}
    if set(look['hair_colour']) - known:
        raise RuntimeError(f'the hair material has no {set(look["hair_colour"]) - known}')
    for name, value in look['hair_colour'].items():
        editing.set_material_instance_scalar_parameter_value(copy, name, value)
    editing.update_material_instance(copy)
    library.save_loaded_asset(copy)
    return path


def saved_head(character, folder):
    wanted = unreal.MetaHumanGeometryExportParams()
    wanted.set_editor_properties({'project_path': folder, 'head_skeletal_mesh': True, 'body_skeletal_mesh': False, 'full_body_skeletal_mesh': False, 'overwrite_existing_assets': True})
    unreal.MetaHumanCharacterExportBlueprintLibrary.export_geometry(character, wanted)
    path = f'{folder}/{character.get_name()}_Head'
    head = unreal.load_asset(path)
    if not head:
        raise RuntimeError(f'could not save {path}')
    return head


def points(mesh):
    """Where the points of a head are, in the order that all MetaHuman heads share."""
    vertices = unreal.MetaHumanCharacterEditorSubsystem.get_mesh_data_for_conforming(mesh)[-2]
    return [(v.x, v.y, v.z) for v in vertices]


def bones_at_rest(head):
    """Turn, shift and scale of the bones that move, seen from the feet. Read from the head itself: its skeleton is shared
    by all MetaHumans, and has the size of none of them."""
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    actor = actors.spawn_actor_from_object(head, unreal.Vector())
    try:
        rest = {}
        for bone in ('root', 'spine_04', 'spine_05', 'neck_01', 'neck_02', 'head', 'FACIAL_L_Eye'):
            at = actor.skeletal_mesh_component.get_socket_transform(bone, unreal.RelativeTransformSpace.RTS_COMPONENT)
            q, shift = at.rotation, at.translation
            rest[bone] = (q.w, q.x, q.y, q.z), (shift.x, shift.y, shift.z), 1.0
        return rest
    finally:
        actors.destroy_actor(actor)


def measured(head, look):
    """All that heads.py needs to know about a head."""
    ours, rest = points(head), bones_at_rest(head)
    eyes = rest['FACIAL_L_Eye'][1][2]
    brow = [y for _, y, z in ours if abs(z - eyes - BROW_CM) < 1.3]
    return {'eyes': eyes, 'front': max(brow), 'back': min(brow), 'bones': rest, 'hair': fit_hair(ours, look['hair'], look.get('brows', 0.0))}


def fit_hair(ours, pieces, brows):
    """What to place on the head, and with which scale and shift. `brows` is how far the brows lie in front of where they fit, in centimetres."""
    standard = points(unreal.load_asset(people.STANDARD_HEAD))
    fitted = []
    for kind, piece in pieces.items():
        binding = unreal.load_asset(people.binding(kind, piece))
        if not binding or not library.does_asset_exist(people.groom(kind, piece)):
            raise RuntimeError(f'There is no {kind} called {piece}')
        combed_on = points(binding.get_editor_property('source_skeletal_mesh'))
        scale, shift = headfit.fit(kind, standard, combed_on, ours)
        if kind == 'Eyebrows':
            shift = shift[0], shift[1] + brows, shift[2]
        fitted.append({'groom': people.groom(kind, piece), 'scale': scale, 'shift': shift})
    return fitted


def make(name, look):
    folder = f'{people.GAME}/{name}'
    system, character = dressed(name, look)
    actor = None
    try:
        system.assemble_for_preview(character)
        actor = system.spawn_meta_human_actor(character)
        face = next(p for p in actor.get_components_by_class(unreal.SkeletalMeshComponent) if p.get_name() == 'Face')
        head = saved_head(character, folder)
        kept, slots = {}, [slot.copy() for slot in head.get_editor_property('materials')]
        for index, live in enumerate(face.get_materials()):
            slots[index].material_interface = kept_material(live, f'{folder}/M_{index}', folder, kept)
        head.set_editor_property('materials', slots)
        library.save_loaded_asset(head)
        about = {**measured(head, look), 'hair_material': hair_material(look, folder)}
        os.makedirs(people.ABOUT, exist_ok=True)
        with open(os.path.join(people.ABOUT, f'{name}.json'), 'w') as file:
            json.dump(about, file, indent=1)
        unreal.log(f'MADE {folder}: {len(slots)} materials, {len(kept)} pictures')
    finally:
        if actor:
            unreal.get_editor_subsystem(unreal.EditorActorSubsystem).destroy_actor(actor)
        system.remove_object_to_edit(character)


def main(names):
    # A script can start before Unreal has listed all of Epic's assets, and then it does not find them.
    unreal.AssetRegistryHelpers.get_asset_registry().scan_paths_synchronous([OPTIONAL], True)
    unknown = set(names) - set(people.PEOPLE)
    if unknown:
        raise RuntimeError(f'Nobody is called {", ".join(sorted(unknown))}')
    for person in names or people.PEOPLE:
        make(person, people.PEOPLE[person])


if __name__ == '__main__':
    main(sys.argv[1:])
