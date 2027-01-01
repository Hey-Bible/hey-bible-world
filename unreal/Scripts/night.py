"""What the scenes with a cast share: importing it, its materials, the light of the night, and building a level.

shepherds.py makes the shared materials in MATERIALS, so run it before any other night scene. Its `materials` step deletes
and makes them again, so after re-running it, re-run the `materials` and `levels` steps of every other night scene too.
"""
import json
import math
import os

import unreal

import heads
import looks
import scene
from looks import F1, F3, Graph, Property, linear, picture, put, spawn

MATERIALS = '/Game/Shepherds/Materials'
ROADS = {'Realistic': 'road', 'Storybook': 'road_story'}
CACHE_SETTINGS = 1  # raise this when import_cache changes, so unchanged files are imported again
GLOWS = ('flame', 'flame-core', 'wheat', 'light-core')  # storybook colours that shine by themselves: of the fire, and of an angel's robe
SHINE = 0.9  # how much light a shining cloth gives by itself

assets = unreal.EditorAssetLibrary
Shading, Blend = unreal.MaterialShadingModel, unreal.BlendMode


# ---- Importing the cast ----

def import_cache(file, target):
    """One Alembic file, as a mesh that changes shape every frame. An unchanged file is skipped."""
    name = os.path.basename(file)[:-4]
    path, stamp = f'{target}/{name}', f'{scene.digest(file)} {CACHE_SETTINGS}'
    if assets.does_asset_exist(path) and assets.get_metadata_tag(unreal.load_asset(path), 'SourceStamp') == stamp:
        return
    if assets.does_asset_exist(path) and not assets.delete_asset(path):  # over an old one, Unreal leaves out every part whose name is new, and says nothing
        raise RuntimeError(f'could not delete {path}')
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


def import_cast(data, game, wanted=('story', 'real')):
    for look in wanted:
        folder = os.path.join(data, look)
        if not os.path.isdir(folder):
            unreal.log_warning(f'{folder} is missing, so the {look} cast is not imported')
            continue
        target, files = f'{game}/{look.capitalize()}', sorted(os.listdir(folder))
        for file in files:
            if file.endswith('.abc') and not file.endswith('.part.abc'):  # half-written ones are left alone
                import_cache(os.path.join(folder, file), target)
                name = file.removesuffix('.abc')
                if f'{name}.head.json' not in files:
                    heads.drop_motion(name, target)
            if file.endswith('.head.json'):
                heads.import_motion(os.path.join(folder, file), target)


def import_shared(data, game, names):
    """Recordings that a look takes from the folder of the other one, such as 'Story/glow'. They are needed also when only one look is built."""
    for name in names:
        look, file = name.split('/')
        path = os.path.join(data, look.lower(), f'{file}.abc')
        if not os.path.exists(path):
            raise RuntimeError(f'{path} is missing, and both looks need it: run cast_story.py first')
        import_cache(path, f'{game}/{look}')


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


def glowing(name, file, inputs, cover=False, folder=MATERIALS, **properties):
    """A surface that gives light and takes none. `cover` is for one that also hides what is behind it."""
    g = Graph(name, folder, shading_model=Shading.MSM_UNLIT, two_sided=True, **properties)
    code = g.code(file, F3, inputs(g), [('Cover', F1)] if cover else ())
    g.out(code, Property.MP_EMISSIVE_COLOR, 'return' if cover else '')
    if cover and properties.get('blend_mode') == Blend.BLEND_TRANSLUCENT:
        g.out(code, Property.MP_OPACITY, 'Cover')
    g.done()


def sky_inputs(heading, clouds=1.0):
    def inputs(g):
        a = math.radians(heading)
        ahead = g.node('Constant3Vector', constant=unreal.LinearColor(math.sin(a), -math.cos(a), 0))
        return {'WP': g.node('WorldPosition'), 'Cam': g.node('CameraPositionWS'), 'Ahead': ahead, 'Clouds': g.node('Constant', r=clouds), **cue_inputs(g, 'Glory', 'Host', 'Clock')}
    return inputs


def flat(name, colour, strength, folder=MATERIALS):
    """One glowing colour."""
    g = Graph(name, folder, shading_model=Shading.MSM_UNLIT, used_with_geometry_cache=True)
    g.out(g.node('Constant3Vector', constant=unreal.LinearColor(*(c * strength for c in colour))), Property.MP_EMISSIVE_COLOR)
    g.done()


def variant(name, parent, colours, numbers=None, textures=None, folder=MATERIALS):
    """The same material with other values. Unlike a new material it needs no compiling."""
    made = looks.new_asset(name, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew(), folder)
    edit = looks.nodes
    edit.set_material_instance_parent(made, parent)
    for key, colour in colours.items():
        edit.set_material_instance_vector_parameter_value(made, key, unreal.LinearColor(*colour))
    for key, number in (numbers or {}).items():
        edit.set_material_instance_scalar_parameter_value(made, key, number)
    for key, texture in (textures or {}).items():
        edit.set_material_instance_texture_parameter_value(made, key, texture)
    assets.save_loaded_asset(made)


def roles_of(game, *names):
    """The colours that the storybook cast of a scene is made of."""
    return sorted({str(s) for n in names for s in unreal.load_asset(f'{game}/Story/{n}').get_editor_property('material_slot_names') if not str(s).endswith('_glow')})


def on_card(g):
    return {'UV0': g.node('TextureCoordinate', coordinate_index=0), 'Rnd': g.node('PerInstanceRandom')}


def story_colours(game, *names):
    """A flat cloth for every colour of the storybook cast, and a glowing one for the colours of fire."""
    folder = f'{game}/Materials'
    for role in roles_of(game, *names):
        variant(f'M_Story_{role}', unreal.load_asset(f'{MATERIALS}/M_Story_Cast'), {'Colour': linear(role)}, folder=folder)
    for role in GLOWS:
        variant(f'M_Story_{role}_glow', unreal.load_asset(f'{MATERIALS}/M_Story_CastGlow'), {'Colour': linear(role)}, folder=folder)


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


def cast_material(name, shine=0.0, **properties):
    """One material for everything the realistic cast is made of; its variants bring the pictures. With `shine` it gives light as well."""
    g = Graph(name, MATERIALS, two_sided=True, used_with_geometry_cache=True, **properties)
    kind = unreal.MaterialSamplerType
    colour = g.node('TextureSampleParameter2D', parameter_name='Colour', texture=unreal.load_asset('/Engine/EngineResources/WhiteSquareTexture'), sampler_type=kind.SAMPLERTYPE_COLOR)
    bumps = g.node('TextureSampleParameter2D', parameter_name='Normal', texture=unreal.load_asset('/Engine/EngineMaterials/DefaultNormal'), sampler_type=kind.SAMPLERTYPE_NORMAL)
    tinted = g.node('Multiply')
    g.link(colour, tinted, 'A', 'RGB')
    g.link(g.node('VectorParameter', parameter_name='Tint', default_value=unreal.LinearColor(1, 1, 1)), tinted, 'B')
    g.out(tinted, Property.MP_BASE_COLOR)
    if shine:
        lit = g.node('Multiply', const_b=shine)
        g.link(tinted, lit, 'A')
        g.out(lit, Property.MP_EMISSIVE_COLOR)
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


def real_clothes(data, game):
    """The pictures and the materials of the realistic cast, on the parents that shepherds.py made."""
    folder = f'{game}/Materials'
    solid = unreal.load_asset(f'{MATERIALS}/M_Real_Cast')
    parents = {'hair': unreal.load_asset(f'{MATERIALS}/M_Real_CastHair'), 'skin': unreal.load_asset(f'{MATERIALS}/M_Real_CastSkin')}
    with open(os.path.join(data, 'real', 'materials.json')) as f:
        parts = json.load(f)
    if any(part['kind'] == 'shining' for part in parts.values()):
        parents['shining'] = cast_material('M_Real_CastShining', shine=SHINE)
    pictures = import_pictures(f'{game}/Real/Pictures', parts)
    for name, part in parts.items():
        colour = part['colour']
        flat_tint = [1, 1, 1] if isinstance(colour, str) else srgb(colour)
        tint = [a * b for a, b in zip(flat_tint, part.get('tint') or [1, 1, 1])]
        textures = {pin: pictures[part[use]] for pin, use in (('Colour', 'colour'), ('Normal', 'normal')) if isinstance(part.get(use), str)}
        parent = parents['hair'] if part.get('alpha') else parents.get(part['kind'], solid)
        variant(f'M_Real_{name}', parent, {'Tint': tint}, {'Rough': part['rough']}, textures, folder)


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


def dome(sky_material):
    sky = spawn(scene.actors, unreal.StaticMeshActor, 'Sky')
    sky.set_actor_scale3d(unreal.Vector(800000, 800000, 800000))
    part = sky.static_mesh_component
    part.set_static_mesh(unreal.load_asset('/Engine/BasicShapes/Sphere'))
    part.set_material(0, unreal.load_asset(sky_material))
    put(part, cast_shadow=False)


def card(label, mesh, material, at, above, **properties):
    x, y, z = at
    actor = scene.mesh_actor(mesh, material)
    actor.set_actor_label(label)
    actor.set_actor_location(unreal.Vector(x * 100, -y * 100, (z + above) * 100), False, False)
    actor.tags = ['faces-camera']
    put(actor.static_mesh_component, cast_shadow=False, **properties)


class StoryNight(looks.Storybook):
    """Night in the storybook look. A scene adds its GAME folder, its `cast()` and its `lamps(spots)`."""
    GAME = ''
    CAST = 'Story'
    LAMP, LAMP_SIZE = 'M_Story_Lamp', 5.5

    @classmethod
    def cloth(cls, role):
        return unreal.load_asset(f'{cls.GAME}/Materials/M_Story_{role}')

    @classmethod
    def light(cls, spots, heading):
        actors = scene.actors
        dome(f'{cls.GAME}/Materials/M_Story_Night')
        direction('Night light', heading + 125, 48, 1.15, unreal.Color(r=150, g=176, b=226), 0.5)
        looks.sky_light(actors, intensity=0.9)
        cls.lamps(spots)
        volume = picture(actors, auto_exposure_method=unreal.AutoExposureMethod.AEM_MANUAL, auto_exposure_apply_physical_camera_exposure=False, auto_exposure_bias=0.0,
                         tone_curve_amount=0.0, expand_gamut=0.0, blue_correction=0.0, bloom_intensity=0.0, vignette_intensity=0.0, motion_blur_amount=0.0,
                         ambient_occlusion_intensity=0.0)
        settings = volume.settings
        settings.set_editor_property('weighted_blendables', unreal.WeightedBlendables([unreal.WeightedBlendable(1.0, unreal.load_asset(f'{MATERIALS}/M_Story_InkNight'))]))
        volume.settings = settings


class RealNight(looks.Realistic):
    """The same night in the realistic look."""
    GAME = ''
    CAST = 'Real'
    LAMP, LAMP_SIZE = 'M_Real_Lamp', 1.8

    @classmethod
    def cloth(cls, name):
        return unreal.load_asset(f'{cls.GAME}/Materials/M_Real_{name}')

    @classmethod
    def light(cls, spots, heading):
        actors = scene.actors
        dome(f'{cls.GAME}/Materials/M_Real_Night')
        direction('Night light', heading + 125, 42, 0.42, unreal.Color(r=158, g=188, b=255), 6.0)
        looks.sky_light(actors, intensity=2.6)
        fog = spawn(actors, unreal.ExponentialHeightFog, 'Haze', 550).component
        put(fog, fog_density=0.006, fog_height_falloff=0.02, start_distance=6000.0, sky_atmosphere_ambient_contribution_color_scale=unreal.LinearColor(0, 0, 0),
            fog_inscattering_luminance=unreal.LinearColor(0.022, 0.034, 0.056), directional_inscattering_luminance=unreal.LinearColor(0, 0, 0))
        cls.lamps(spots)
        picture(actors, auto_exposure_method=unreal.AutoExposureMethod.AEM_MANUAL, auto_exposure_apply_physical_camera_exposure=False, auto_exposure_bias=0.0,
                bloom_intensity=0.7, vignette_intensity=0.35, motion_blur_amount=0.0)


# ---- Levels ----

def put_cast(look, stage, heading):
    """The cast is animated in stage metres, so one actor at the viewpoint, turned to the heading, sets it all down."""
    x, y, z = stage
    for name, material_of in look.cast().items():
        path = f'{look.GAME}/{name}' if '/' in name else f'{look.GAME}/{look.CAST}/{name}'
        if not assets.does_asset_exist(path):
            raise RuntimeError(f'{path} is missing: run the cast step first')
        asset = unreal.load_asset(path)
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
    path = f'{look.GAME}/{look.NAME}'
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
        if name == 'oil_lamp':
            part.set_editor_property('cast_shadow', False)  # its own light is right over the bowl
        look.tune_part(name, part)
        if name.startswith(('olive', 'palm', 'shrub', 'rock', 'lamp', 'straw')):
            part.set_editor_property('affect_dynamic_indirect_lighting', False)
    put_cast(look, layout['stage'], layout['heading_deg'])
    heads.put_heads(f'{look.GAME}/{look.CAST}', layout['stage'], layout['heading_deg'])
    look.light(layout['spots'], layout['heading_deg'])
    if not scene.levels.save_current_level():
        raise RuntimeError(f'could not save {path}')
    unreal.log(f'BUILT {path}: {len(scene.actors.get_all_level_actors())} actors')


def run(words, data, game, story_materials, real_materials, *levels):
    """The steps of a scene script: models, cast, materials and levels. No step means all of them."""
    own = ['models'] if os.path.isdir(os.path.join(data, 'models')) else []  # a scene may use only models of others
    steps = words if set(words) - {'real', 'story'} else [*words, *own, 'cast', 'materials', 'levels']
    unknown = set(steps) - {'models', 'cast', 'materials', 'levels', 'real', 'story'}
    if unknown:
        raise RuntimeError(f'Unknown step: {", ".join(sorted(unknown))}')
    with open(os.path.join(data, 'layout.json')) as f:
        layout = json.load(f)
    if 'models' in steps:
        scene.import_models(os.path.join(data, 'models'), f'{game}/Meshes')
    skipped = {'real': 'Storybook', 'story': 'Realistic'}
    wanted = [look for look in levels if look.NAME not in [skipped[w] for w in steps if w in skipped]]
    if 'cast' in steps:
        import_cast(data, game, [w for w in ('story', 'real') if w in steps] or ('story', 'real'))
        import_shared(data, game, sorted({name for look in wanted for name in look.cast() if '/' in name}))
    if 'materials' in steps:
        if 'real' not in steps:
            story_materials(layout['heading_deg'])
        if 'story' not in steps:
            real_materials(layout['heading_deg'])
    if 'levels' in steps:
        for look in wanted:
            build_level(look, layout)
