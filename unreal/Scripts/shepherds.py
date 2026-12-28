"""Builds the shepherds' field (Luke 2:8-14) in Unreal, at night, in two looks.

    UnrealEditor-Cmd unreal/HeyBibleWorld.uproject -run=pythonscript -script="<this file> [models] [cast] [materials] [levels] [real | story]"

With no steps it does all of them. `real` or `story` does the materials and levels of one look only.

Run the scripts of the journey first: the land, houses, trees and daytime materials are theirs. Then
unreal/Models/shepherds.py and cast_story.py (and cast_real.py). Makes /Game/Shepherds/Realistic and
/Game/Shepherds/Storybook. render.py moves what is tagged here: see play_scene there.
"""
import importlib
import json
import math
import os
import sys

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import looks  # noqa: E402
import scene  # noqa: E402

for module in (looks, scene):
    importlib.reload(module)  # a live editor keeps the old module between runs
from looks import F1, F3, Graph, Property, linear, picture, put, spawn  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(HERE))
DATA = os.path.join(ROOT, 'build', 'unreal', 'shepherds')
GAME = '/Game/Shepherds'
MATERIALS = f'{GAME}/Materials'
ROADS = {'Realistic': 'road', 'Storybook': 'road_story'}
CACHE_SETTINGS = 1  # raise this when import_cache changes, so unchanged files are imported again

assets = unreal.EditorAssetLibrary
Shading, Blend = unreal.MaterialShadingModel, unreal.BlendMode


# ---- Importing the cast ----

def import_cache(file, target):
    """One Alembic file, as a mesh that changes shape every frame. An unchanged file is skipped."""
    name = os.path.basename(file)[:-4]
    path, stamp = f'{target}/{name}', f'{scene.digest(file)} {CACHE_SETTINGS}'
    if assets.does_asset_exist(path) and assets.get_metadata_tag(unreal.load_asset(path), 'SourceStamp') == stamp:
        return
    options = unreal.AbcImportSettings()
    options.import_type = unreal.AlembicImportType.GEOMETRY_CACHE
    cache = options.geometry_cache_settings
    cache.flatten_tracks, cache.store_imported_vertex_numbers = True, False
    options.geometry_cache_settings = cache
    turn = options.conversion_settings  # from metres with y up to centimetres with y south
    turn.preset, turn.scale, turn.rotation = unreal.AbcConversionPreset.CUSTOM, unreal.Vector(100, -100, 100), unreal.Vector(90, 0, 0)
    turn.flip_u, turn.flip_v = False, True
    options.conversion_settings = turn
    slots = options.material_settings
    slots.create_materials = slots.find_materials = False
    options.material_settings = slots
    task = unreal.AssetImportTask()
    task.filename, task.destination_path, task.destination_name = file, target, name
    task.automated, task.replace_existing, task.save, task.options = True, True, True, options
    looks.tools.import_asset_tasks([task])
    asset = unreal.load_asset(path) if assets.does_asset_exist(path) else None
    if not isinstance(asset, unreal.GeometryCache):
        raise RuntimeError(f'could not import {file}; the log has a line from AssetTools')
    assets.set_metadata_tag(asset, 'SourceStamp', stamp)
    assets.save_loaded_asset(asset)
    unreal.log(f'IMPORTED {name}: {asset.get_editor_property("material_slot_names")}')


def import_cast():
    for look in ('story', 'real'):
        folder = os.path.join(DATA, look)
        if not os.path.isdir(folder):
            unreal.log_warning(f'{folder} is missing, so the {look} cast is not imported')
            continue
        for file in sorted(os.listdir(folder)):
            if file.endswith('.abc'):
                import_cache(os.path.join(folder, file), f'{GAME}/{look.capitalize()}')


# ---- Materials ----

def cues():
    """The numbers every material of the scene can read, and render.py moves."""
    path = f'{MATERIALS}/Cues'
    if assets.does_asset_exist(path):
        return unreal.load_asset(path)  # materials and sequences point at it, so it is never remade
    asset = looks.tools.create_asset('Cues', MATERIALS, unreal.MaterialParameterCollection, unreal.MaterialParameterCollectionFactoryNew())
    rows = []
    for name, value in (('Glory', 0.0), ('Host', 0.0), ('Clock', 0.0), ('Fire', 1.0)):
        row = unreal.CollectionScalarParameter()
        put(row, parameter_name=name, default_value=value)
        rows.append(row)
    put(asset, scalar_parameters=rows)
    assets.save_loaded_asset(asset)
    return asset


def cue_inputs(g, *names):
    collection = cues()
    return {n: g.node('CollectionParameter', collection=collection, parameter_name=n) for n in names}


def glowing(name, file, inputs, cover=False, **properties):
    """A surface that gives light and takes none. `cover` is for one that also hides what is behind it."""
    g = Graph(name, MATERIALS, shading_model=Shading.MSM_UNLIT, two_sided=True, **properties)
    code = g.code(file, F3, inputs(g), [('Cover', F1)] if cover else ())
    g.out(code, Property.MP_EMISSIVE_COLOR, 'return' if cover else '')
    if cover and properties.get('blend_mode') == Blend.BLEND_TRANSLUCENT:
        g.out(code, Property.MP_OPACITY, 'Cover')
    g.done()


def sky_inputs(heading):
    def inputs(g):
        a = math.radians(heading)
        ahead = g.node('Constant3Vector', constant=unreal.LinearColor(math.sin(a), -math.cos(a), 0))
        return {'WP': g.node('WorldPosition'), 'Cam': g.node('CameraPositionWS'), 'Ahead': ahead, **cue_inputs(g, 'Glory', 'Host', 'Clock')}
    return inputs


def flat(name, colour, strength):
    """One glowing colour."""
    g = Graph(name, MATERIALS, shading_model=Shading.MSM_UNLIT, used_with_geometry_cache=True)
    g.out(g.node('Constant3Vector', constant=unreal.LinearColor(*(c * strength for c in colour))), Property.MP_EMISSIVE_COLOR)
    g.done()


def variant(name, parent, colours, numbers=None, textures=None):
    """The same material with other values. Unlike a new material it needs no compiling."""
    made = looks.new_asset(name, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew(), MATERIALS)
    edit = looks.nodes
    edit.set_material_instance_parent(made, parent)
    for key, colour in colours.items():
        edit.set_material_instance_vector_parameter_value(made, key, unreal.LinearColor(*colour))
    for key, number in (numbers or {}).items():
        edit.set_material_instance_scalar_parameter_value(made, key, number)
    for key, texture in (textures or {}).items():
        edit.set_material_instance_texture_parameter_value(made, key, texture)
    assets.save_loaded_asset(made)


def roles_of(folder, *names):
    return sorted({str(s) for n in names for s in unreal.load_asset(f'{GAME}/{folder}/{n}').get_editor_property('material_slot_names')})


GLOWS = ('flame', 'flame-core', 'wheat')  # colours of the storybook fire that shine by themselves


def on_card(g):
    return {'UV0': g.node('TextureCoordinate', coordinate_index=0), 'Rnd': g.node('PerInstanceRandom')}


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
    for role in roles_of('Story', 'people', 'sheep', 'fire'):
        variant(f'M_Story_{role}', cloth.material, {'Colour': linear(role)})
    for role in GLOWS:
        variant(f'M_Story_{role}_glow', glow.material, {'Colour': linear(role)})


def import_pictures(folder, looks_of):
    """The pictures of the realistic cast. Returns them by file name."""
    tasks, names = [], {}
    for part in looks_of.values():
        for use in ('colour', 'normal'):
            file = part.get(use)
            if not isinstance(file, str) or file in names:
                continue
            name = os.path.basename(file).rsplit('.', 1)[0]
            names[file], stamp = name, scene.digest(file)
            path = f'{folder}/{name}'
            if assets.does_asset_exist(path) and assets.get_metadata_tag(unreal.load_asset(path), 'SourceStamp') == stamp:
                continue
            task = unreal.AssetImportTask()
            task.filename, task.destination_path, task.destination_name = file, folder, name
            task.automated, task.replace_existing, task.save = True, True, False
            tasks.append((task, use, stamp))
    looks.tools.import_asset_tasks([t for t, _, _ in tasks])
    for task, use, stamp in tasks:
        texture = unreal.load_asset(f'{folder}/{task.destination_name}')
        if use == 'normal':  # painted with green up, and Unreal wants it down
            put(texture, compression_settings=unreal.TextureCompressionSettings.TC_NORMALMAP, srgb=False, flip_green_channel=True)
        assets.set_metadata_tag(texture, 'SourceStamp', stamp)
        assets.save_loaded_asset(texture)
    return {file: unreal.load_asset(f'{folder}/{name}') for file, name in names.items()}


def cast_material(name, **properties):
    """One material for everything the realistic cast is made of; its variants bring the pictures."""
    g = Graph(name, MATERIALS, two_sided=True, used_with_geometry_cache=True, **properties)
    kind = unreal.MaterialSamplerType
    colour = g.node('TextureSampleParameter2D', parameter_name='Colour', texture=unreal.load_asset('/Engine/EngineResources/WhiteSquareTexture'), sampler_type=kind.SAMPLERTYPE_COLOR)
    bumps = g.node('TextureSampleParameter2D', parameter_name='Normal', texture=unreal.load_asset('/Engine/EngineMaterials/DefaultNormal'), sampler_type=kind.SAMPLERTYPE_NORMAL)
    tinted = g.node('Multiply')
    g.link(colour, tinted, 'A', 'RGB')
    g.link(g.node('VectorParameter', parameter_name='Tint', default_value=unreal.LinearColor(1, 1, 1)), tinted, 'B')
    g.out(tinted, Property.MP_BASE_COLOR)
    g.out(bumps, Property.MP_NORMAL, 'RGB')
    g.out(g.node('ScalarParameter', parameter_name='Rough', default_value=0.8), Property.MP_ROUGHNESS)
    g.out(g.node('Constant', r=0.3), Property.MP_SPECULAR)
    if properties.get('blend_mode') == Blend.BLEND_MASKED:
        g.out(colour, Property.MP_OPACITY_MASK, 'A')
    if properties.get('shading_model') == Shading.MSM_SUBSURFACE_PROFILE:
        g.out(g.node('Constant', r=0.8), Property.MP_OPACITY)
    g.done()
    return g.material


def srgb(channels):
    return [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]


def real_cast():
    solid = cast_material('M_Real_Cast')
    parents = {'hair': cast_material('M_Real_CastHair', blend_mode=Blend.BLEND_MASKED, opacity_mask_clip_value=0.4, dithered_lod_transition=False),
               'skin': cast_material('M_Real_CastSkin', shading_model=Shading.MSM_SUBSURFACE_PROFILE)}
    nothing = Graph('M_Real_none', MATERIALS, blend_mode=Blend.BLEND_MASKED, used_with_geometry_cache=True)
    nothing.out(nothing.node('Constant', r=0.0), Property.MP_OPACITY_MASK)
    nothing.done()
    variant('M_Real_fire_stone', solid, {'Tint': (0.20, 0.17, 0.14)}, {'Rough': 0.9})
    variant('M_Real_fire_brown', solid, {'Tint': (0.035, 0.024, 0.017)}, {'Rough': 0.95})
    with open(os.path.join(DATA, 'real', 'materials.json')) as f:
        parts = json.load(f)
    pictures = import_pictures(f'{GAME}/Real/Pictures', parts)
    for name, part in parts.items():
        colour = part['colour']
        flat_tint = [1, 1, 1] if isinstance(colour, str) else srgb(colour)
        tint = [a * b for a, b in zip(flat_tint, part.get('tint') or [1, 1, 1])]
        textures = {pin: pictures[part[use]] for pin, use in (('Colour', 'colour'), ('Normal', 'normal')) if isinstance(part.get(use), str)}
        parent = parents['hair'] if part.get('alpha') else parents.get(part['kind'], solid)
        variant(f'M_Real_{name}', parent, {'Tint': tint}, {'Rough': part['rough']}, textures)


def real_materials(heading):
    glowing('M_Real_Night', 'real_sky_night', sky_inputs(heading))
    glowing('M_Real_Glory', 'real_glory', lambda g: {**on_card(g), **cue_inputs(g, 'Glory', 'Clock')}, cover=True, blend_mode=Blend.BLEND_ADDITIVE)
    glowing('M_Real_Flame', 'real_fire', lambda g: {**on_card(g), **cue_inputs(g, 'Clock')}, blend_mode=Blend.BLEND_ADDITIVE)
    flat('M_Real_Lamp', (1.0, 0.52, 0.18), 6.0)


# ---- Night in both looks ----

def direction(label, heading, height, lux, colour, width):
    """Light from far away. `heading` is the compass direction it comes from."""
    light = spawn(scene.actors, unreal.DirectionalLight, label, 900)
    light.set_actor_rotation(unreal.Rotator(0, -height, heading + 180 - 90), False)
    part = light.light_component
    part.set_mobility(unreal.ComponentMobility.MOVABLE)
    put(part, intensity=lux, light_source_angle=width, light_color=colour)
    return part


def lamp(label, at, above, candela, colour, reach, cue, size=10.0, falloff=0.0):
    """A light on the stage. With a `falloff` it fades by that power over its reach, not as real light does."""
    x, y, z = at
    actor = scene.actors.spawn_actor_from_class(unreal.PointLight, unreal.Vector(x * 100, -y * 100, (z + above) * 100))
    actor.set_actor_label(label)
    actor.tags = [f'cue:{cue}']
    part = actor.point_light_component
    part.set_mobility(unreal.ComponentMobility.MOVABLE)
    if falloff:
        put(part, use_inverse_squared_falloff=False, light_falloff_exponent=falloff)
    else:
        put(part, intensity_units=unreal.LightUnits.CANDELAS)
    put(part, intensity=candela, light_color=colour, attenuation_radius=reach * 100, source_radius=size, soft_source_radius=size)
    return part


def village(at, strength, colour):
    """The shine of the lamps on the houses, so that Bethlehem stands out from the dark ridge."""
    part = lamp('Village light', at, 45, strength, colour, 330, '', size=0, falloff=1.2)
    part.get_owner().tags = []
    put(part, cast_shadows=False)


def dome(material):
    sky = spawn(scene.actors, unreal.StaticMeshActor, 'Sky')
    sky.set_actor_scale3d(unreal.Vector(800000, 800000, 800000))
    part = sky.static_mesh_component
    part.set_static_mesh(unreal.load_asset('/Engine/BasicShapes/Sphere'))
    part.set_material(0, unreal.load_asset(f'{MATERIALS}/{material}'))
    put(part, cast_shadow=False)


def card(label, mesh, material, at, above, **properties):
    x, y, z = at
    actor = scene.mesh_actor(mesh, material)
    actor.set_actor_label(label)
    actor.set_actor_location(unreal.Vector(x * 100, -y * 100, (z + above) * 100), False, False)
    actor.tags = ['faces-camera']
    put(actor.static_mesh_component, cast_shadow=False, **properties)


class StoryNight(looks.Storybook):
    CAST = 'Story'
    LAMP, LAMP_SIZE = 'M_Story_Lamp', 5.5

    @staticmethod
    def cast():
        def cloth(role):
            return unreal.load_asset(f'{MATERIALS}/M_Story_{role}')

        def fire(role):
            return unreal.load_asset(f'{MATERIALS}/M_Story_{role}_glow') if role in GLOWS else cloth(role)

        return {'people': cloth, 'sheep': cloth, 'fire': fire}

    @staticmethod
    def light(spots, heading):
        actors = scene.actors
        dome('M_Story_Night')
        direction('Night light', heading + 125, 48, 1.15, unreal.Color(r=150, g=176, b=226), 0.5)
        looks.sky_light(actors, intensity=0.9)
        lamp('Fire light', spots['fire'], 0.75, 5.0, unreal.Color(r=255, g=176, b=96), 9, 'Fire', falloff=2.2)
        lamp('Glory light', spots['angel'], 2.3, 3.9, unreal.Color(r=255, g=234, b=196), 70, 'Glory', falloff=2.6)
        village(spots['village'], 2.4, unreal.Color(r=255, g=200, b=136))
        card('Angel', 'card_glory', {'Glory': unreal.load_asset(f'{MATERIALS}/M_Story_Glory')}, spots['angel'], 2.5, render_custom_depth=True)
        volume = picture(actors, auto_exposure_method=unreal.AutoExposureMethod.AEM_MANUAL, auto_exposure_apply_physical_camera_exposure=False, auto_exposure_bias=0.0,
                         tone_curve_amount=0.0, expand_gamut=0.0, blue_correction=0.0, bloom_intensity=0.0, vignette_intensity=0.0, motion_blur_amount=0.0,
                         ambient_occlusion_intensity=0.0)
        settings = volume.settings
        settings.set_editor_property('weighted_blendables', unreal.WeightedBlendables([unreal.WeightedBlendable(1.0, unreal.load_asset(f'{MATERIALS}/M_Story_InkNight'))]))
        volume.settings = settings


class RealNight(looks.Realistic):
    CAST = 'Real'
    LAMP, LAMP_SIZE = 'M_Real_Lamp', 1.8

    @staticmethod
    def cast():
        def dress(name):
            return unreal.load_asset(f'{MATERIALS}/M_Real_{name}')

        def fire(role):
            return unreal.load_asset(f'{MATERIALS}/M_Real_{"none" if role in GLOWS else "fire_" + role}')

        return {**{n: dress for n in ('elder', 'younger', 'youth', 'sheep')}, 'Story/fire': fire}

    @staticmethod
    def light(spots, heading):
        actors = scene.actors
        dome('M_Real_Night')
        direction('Night light', heading + 125, 42, 0.42, unreal.Color(r=158, g=188, b=255), 6.0)
        looks.sky_light(actors, intensity=2.6)
        fog = spawn(actors, unreal.ExponentialHeightFog, 'Haze', 550).component
        put(fog, fog_density=0.006, fog_height_falloff=0.02, start_distance=6000.0, sky_atmosphere_ambient_contribution_color_scale=unreal.LinearColor(0, 0, 0),
            fog_inscattering_luminance=unreal.LinearColor(0.022, 0.034, 0.056), directional_inscattering_luminance=unreal.LinearColor(0, 0, 0))
        lamp('Fire light', spots['fire'], 0.55, 10.0, unreal.Color(r=255, g=164, b=86), 30, 'Fire', size=14)
        lamp('Glory light', spots['angel'], 2.2, 330.0, unreal.Color(r=255, g=222, b=178), 400, 'Glory', size=45)
        village(spots['village'], 1.5, unreal.Color(r=255, g=184, b=116))
        card('Angel', 'card_glory', {'Glory': unreal.load_asset(f'{MATERIALS}/M_Real_Glory')}, spots['angel'], 2.1)
        card('Flames', 'card_flame', {'Flame': unreal.load_asset(f'{MATERIALS}/M_Real_Flame')}, spots['fire'], 0.02)
        picture(actors, auto_exposure_method=unreal.AutoExposureMethod.AEM_MANUAL, auto_exposure_apply_physical_camera_exposure=False, auto_exposure_bias=0.0,
                bloom_intensity=0.7, vignette_intensity=0.35, motion_blur_amount=0.0)


# ---- Levels ----

def put_cast(look, stage, heading):
    """The cast is animated in stage metres, so one actor at the viewpoint, turned to the heading, sets it all down."""
    x, y, z = stage
    for name, material_of in look.cast().items():
        asset = unreal.load_asset(f'{GAME}/{name}' if '/' in name else f'{GAME}/{look.CAST}/{name}')
        actor = scene.actors.spawn_actor_from_class(unreal.GeometryCacheActor, unreal.Vector(x * 100, -y * 100, z * 100), unreal.Rotator(0, 0, heading))
        actor.set_actor_label(f'cast_{name}')
        actor.tags = ['clock']
        part = actor.get_component_by_class(unreal.GeometryCacheComponent)
        part.set_geometry_cache(asset)
        put(part, manual_tick=True)
        for index, slot in enumerate(asset.get_editor_property('material_slot_names')):
            material = material_of(str(slot))
            if not material:
                raise RuntimeError(f'{name} has a part called {slot}, and there is no material for it')
            part.set_material(index, material)


def build_level(look, layout):
    path = f'{GAME}/{look.NAME}'
    scene.open_empty(path)
    materials = look.surfaces()
    materials['Land'] = materials['Country']
    materials['Lamp'] = unreal.load_asset(f'{MATERIALS}/{look.LAMP}')
    for name, (x, y) in layout['land'].items():
        if name.startswith('road_') and name.rsplit('_', 1)[0] != ROADS[look.NAME]:
            continue
        actor = scene.mesh_actor(name, materials)
        actor.set_actor_location(unreal.Vector(x * 100, -y * 100, 0), False, False)
        if name.startswith(('road_', 'river')):
            actor.static_mesh_component.set_cast_shadow(False)
    for name, items in sorted(layout['items'].items()):
        if name == 'lamp':
            items = [[*i[:4], i[4] * look.LAMP_SIZE] for i in items]
        part = scene.instances(look.model(name), items[::look.every(name)], materials)
        look.tune_part(name, part)
        if name.startswith(('olive', 'palm', 'shrub', 'rock', 'lamp')):
            part.set_editor_property('affect_dynamic_indirect_lighting', False)
    put_cast(look, layout['stage'], layout['heading_deg'])
    look.light(layout['spots'], layout['heading_deg'])
    if not scene.levels.save_current_level():
        raise RuntimeError(f'could not save {path}')
    unreal.log(f'BUILT {path}: {len(scene.actors.get_all_level_actors())} actors')


def main(words):
    steps = words if set(words) - {'real', 'story'} else [*words, 'models', 'cast', 'materials', 'levels']
    unknown = set(steps) - {'models', 'cast', 'materials', 'levels', 'real', 'story'}
    if unknown:
        raise RuntimeError(f'Unknown step: {", ".join(sorted(unknown))}')
    with open(os.path.join(DATA, 'layout.json')) as f:
        layout = json.load(f)
    if 'models' in steps:
        scene.import_models(os.path.join(DATA, 'models'), f'{GAME}/Meshes')
    if 'cast' in steps:
        import_cast()
    if 'materials' in steps:
        if 'real' not in steps:
            story_materials(layout['heading_deg'])
        if 'story' not in steps:
            real_materials(layout['heading_deg'])
            real_cast()
    if 'levels' in steps:
        for look in (RealNight, StoryNight):
            if ('real' in steps and look is StoryNight) or ('story' in steps and look is RealNight):
                continue
            build_level(look, layout)


main(sys.argv[1:])
