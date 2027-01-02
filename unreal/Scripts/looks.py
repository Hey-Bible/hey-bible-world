"""The two looks of the Bethlehem scene: what every surface is made of, and how the scene is lit.

A look has a NAME, a `model(name)` that may swap a model for a simpler one, `every(name)` to thin it out, `surfaces()` with a
material for every slot, `tune_part(name, part)` and `light(actors)`. The shaders are the .hlsl
files next to this one.
"""
import json
import math
import os

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
SHADERS = os.path.join(HERE, 'shaders')
AREA = os.path.join(os.path.dirname(os.path.dirname(HERE)), 'build', 'unreal', 'bethlehem-judah', 'area.json')
FOLDER = '/Game/Bethlehem/Materials'
F1, F2, F3, F4 = (getattr(unreal.CustomMaterialOutputType, f'CMOT_FLOAT{n}') for n in range(1, 5))
SUN_FROM_DEG, SUN_HEIGHT_DEG = 238.0, 27.0  # compass direction and height: a winter afternoon

# The Hey Bible sticker palette ("Storybook Sticker Style"), by role.
PALETTE = {
    "cream": "#ECE3D3", "sage": "#969675", "olive": "#686A58", "sky": "#B7CFD8", "wheat": "#D1B161",
    "terracotta": "#AC6F52", "brown": "#574133", "ink": "#33241F", "stone": "#A79C8C", "house": "#E0CBA6",
    "sage-deep": "#7A7B5D", "cream-deep": "#CDBFA8", "wheat-deep": "#AD8C45", "leaf": "#A3A67F", "meadow": "#83875F", "grass": "#9BA06B",
    # Night, people and animals.
    "night": "#3B465E", "night-low": "#7F95AE", "night-mid": "#586A86", "cloud": "#8598B2", "cloud-rose": "#A897A8",
    "light-core": "#FFF8E8", "light": "#F8E2AE", "light-edge": "#E6BC72", "flame": "#E39A4F", "flame-core": "#F7DD95",
    "skin": "#CE9164", "skin-deep": "#A96E48", "blush": "#C4795F", "hair": "#453229", "grey-hair": "#B9AE9F", "white": "#FFFFFF",
    "wool": "#F1E8DA", "face-wool": "#D9B899", "terracotta-deep": "#8A5540", "meadow-deep": "#6C724F", "paper-shade": "#D6C9B3",
    "blue": "#4E6F9C", "blue-deep": "#38527A", "blue-pale": "#A3C4DC",
}

nodes = unreal.MaterialEditingLibrary
assets = unreal.EditorAssetLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
Property = unreal.MaterialProperty


def linear(role):
    """A palette colour as the linear light a material works in."""
    code = PALETTE[role]
    channels = [int(code[k:k + 2], 16) / 255 for k in (1, 3, 5)]
    return [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]


def base_elevation():
    """The height above sea level, in metres, of world z = 0: src/unreal/area.ts picks it when it cuts the land."""
    with open(AREA) as f:
        return json.load(f)['base_elevation_m']


def shader(name):
    with open(os.path.join(SHADERS, f'{name}.hlsl')) as f:
        text = f.read()
    if '$base$' in text:
        text = text.replace('$base$', '{:.2f}'.format(base_elevation()))
    for role in sorted(PALETTE, key=len, reverse=True):
        text = text.replace(f'${role}$', 'float3({:.5f}, {:.5f}, {:.5f})'.format(*linear(role)))
    if '$' in text:
        raise RuntimeError(f'{name}.hlsl names a colour that is not in the palette')
    return text


def new_asset(name, kind, factory, folder=FOLDER):
    path = f'{folder}/{name}'
    if assets.does_asset_exist(path):
        assets.delete_asset(path)
    asset = tools.create_asset(name, folder, kind, factory)
    if not asset:
        raise RuntimeError(f'could not make {path}')
    return asset


class Graph:
    """A material whose work is done by one shader file."""

    def __init__(self, name, folder=FOLDER, **properties):
        self.name = name
        self.material = new_asset(name, unreal.Material, unreal.MaterialFactoryNew(), folder)
        if properties.get('material_domain') is None:
            # Without these a command-line build shows the default material on the houses and trees.
            properties = {'used_with_nanite': True, 'used_with_instanced_static_meshes': True, **properties}
        for key, value in properties.items():
            self.material.set_editor_property(key, value)

    def node(self, kind, **properties):
        node = nodes.create_material_expression(self.material, getattr(unreal, f'MaterialExpression{kind}'), -900, 0)
        for key, value in properties.items():
            node.set_editor_property(key, value)
        return node

    def link(self, source, target, pin='', output=''):
        if not nodes.connect_material_expressions(source, output, target, pin):
            raise RuntimeError(f'{self.name}: could not connect {source.get_name()} to {pin or target.get_name()}')

    def texture(self, path):
        texture = unreal.load_asset(path)
        kind = unreal.MaterialSamplerType
        if path.endswith('_normal'):
            sampler = kind.SAMPLERTYPE_NORMAL
        elif path.endswith('_arm'):
            sampler = kind.SAMPLERTYPE_MASKS
        else:
            sampler = kind.SAMPLERTYPE_COLOR
        return self.node('TextureObject', texture=texture, sampler_type=sampler)

    def code(self, file, output, inputs, extra=()):
        """The shader. `inputs` maps names to nodes, `extra` lists (name, type) of further outputs."""
        node = self.node('Custom', code=shader(file), output_type=output, description=file)
        for name, kind in extra:
            nodes.add_custom_output(node, name, kind)
        for name, source in inputs.items():
            nodes.add_custom_input(node, name)
            self.link(source, node, name)
        return node

    def out(self, node, prop, output=''):
        if not nodes.connect_material_property(node, output, prop):
            raise RuntimeError(f'{self.name}: could not connect to {prop}')

    def done(self):
        nodes.recompile_material(self.material)
        assets.save_loaded_asset(self.material)
        unreal.log(f'BUILT {self.name}')


def common_inputs(g, masks=False):
    """Where the pixel is and which way it faces, in the world and in the space of its own copy. `masks` adds a third pair of masks."""
    space = unreal.MaterialVectorCoordTransformSource, unreal.MaterialVectorCoordTransform
    normal = g.node('VertexNormalWS')
    local = g.node('Transform', transform_source_type=space[0].TRANSFORMSOURCE_WORLD, transform_type=space[1].TRANSFORM_INSTANCE)
    g.link(normal, local)
    third = {'UV2': g.node('TextureCoordinate', coordinate_index=2)} if masks else {}
    return {**third, 'WP': g.node('WorldPosition'), 'Cam': g.node('CameraPositionWS'), 'VN': normal, 'LP': g.node('LocalPosition'), 'LN': local, 'Rnd': g.node('PerInstanceRandom'),
            'UV0': g.node('TextureCoordinate', coordinate_index=0), 'UV1': g.node('TextureCoordinate', coordinate_index=1)}


def real(name, file, textures, folder, local_normal=False, masks=False, metal=False, fixed=None, home=FOLDER, **properties):
    """`fixed` makes inputs that take the place of those that differ from copy to copy and from build to build. `home` is where the material goes."""
    g = Graph(f'M_Real_{name}', home, tangent_space_normal=False, **properties)
    inputs = common_inputs(g, masks)
    if fixed:
        inputs |= fixed(g)
    for surface in textures:
        for part in ('colour', 'normal', 'arm'):
            inputs[f'{surface}_{part}'] = g.texture(f'{folder}/{TEXTURE_NAMES[surface]}_{part}')
    code = g.code(file, F3, inputs, [('Nrm', F3), ('Rough', F1), ('Glow', F3)])
    g.out(code, Property.MP_BASE_COLOR, 'return')
    g.out(code, Property.MP_ROUGHNESS, 'Rough')
    if local_normal:
        back = g.node('Transform', transform_source_type=unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_INSTANCE,
                      transform_type=unreal.MaterialVectorCoordTransform.TRANSFORM_WORLD)
        g.link(code, back, '', 'Nrm')
        g.out(back, Property.MP_NORMAL)
    else:
        g.out(code, Property.MP_NORMAL, 'Nrm')
    if properties.get('shading_model') == unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE:
        g.out(code, Property.MP_SUBSURFACE_COLOR, 'Glow')
    g.out(g.node('Constant', r=0.25), Property.MP_SPECULAR)
    if metal:
        g.out(g.node('Constant', r=1.0), Property.MP_METALLIC)
    g.done()


TEXTURE_NAMES = {'Wall': 'stone_wall', 'Trail': 'rocky_trail', 'Sand': 'sand_01', 'Boulder': 'rock_boulder_dry'}


def toon(name, file, profile, masks=False, home=FOLDER):
    g = Graph(f'M_Story_{name}', home, tangent_space_normal=False)
    toon_surface(g, g.code(file, F3, common_inputs(g, masks)), profile)


def toon_surface(g, code, profile, facing=None):
    """Finishes a storybook material whose colour comes from the node `code`. `facing` is where the surface looks, if the mesh does not say."""
    bsdf = g.node('SubstrateToonBSDF')
    g.link(code, bsdf, 'BaseColor')
    g.link(g.node('Constant', r=1.0), bsdf, 'Roughness')
    g.link(g.node('Constant', r=0.0), bsdf, 'Specular')
    g.link(facing or g.node('VertexNormalWS'), bsdf, 'Normal')
    g.link(g.node('SubstrateToonProfileParameter', toon_profile=profile, parameter_name='Profile'), bsdf, 'ToonProfile')
    g.out(bsdf, Property.MP_FRONT_MATERIAL)
    g.done()


def toon_profile():
    """Light in three flat bands. The darkest leans to violet, as in the sticker art."""
    bands = [(0.0, (0.40, 0.37, 0.47)), (0.17, (0.40, 0.37, 0.47)), (0.19, (0.74, 0.70, 0.72)), (0.42, (0.74, 0.70, 0.72)), (0.44, (1, 1, 1)), (1.0, (1, 1, 1))]
    curves = ','.join(
        'ColorCurves[{}]=(Keys=({}))'.format(c, ','.join(f'(InterpMode=RCIM_Linear,Time={t},Value={rgb[c]})' for t, rgb in bands)) for c in range(3))
    black = ','.join('ColorCurves[{}]=(Keys=((Time=0,Value=0),(Time=1,Value=0)))'.format(c) for c in range(3))
    profile = new_asset('TP_Story', unreal.ToonProfile, unreal.ToonProfileFactory())
    settings = profile.get_editor_property('settings')
    for key, text in (('diffuse_ramp', curves), ('specular_ramp', black)):
        ramp = unreal.RuntimeCurveLinearColor()
        ramp.import_text(f'({text})')
        settings.set_editor_property(key, ramp)
    settings.set_editor_property('diffuse_ramp_include_shadow', True)
    settings.set_editor_property('diffuse_indirect_scale', 0.25)
    settings.set_editor_property('specular_indirect_scale', 0.0)
    profile.set_editor_property('settings', settings)
    assets.save_loaded_asset(profile)
    return profile


def ink(file='story_ink', name='M_Story_Ink', folder=FOLDER):
    """Ink lines and paper grain over the finished picture."""
    g = Graph(name, folder, material_domain=unreal.MaterialDomain.MD_POST_PROCESS, blendable_location=unreal.BlendableLocation.BL_SCENE_COLOR_AFTER_DOF)
    ids = unreal.SceneTextureId
    inputs = {n: g.node('SceneTexture', scene_texture_id=i) for n, i in (('Pic', ids.PPI_POST_PROCESS_INPUT0), ('Depth', ids.PPI_SCENE_DEPTH), ('Facing', ids.PPI_WORLD_NORMAL), ('Light', ids.PPI_CUSTOM_DEPTH))}
    inputs['Cam'] = g.node('CameraPositionWS')
    g.out(g.code(file, F3, inputs), Property.MP_EMISSIVE_COLOR)
    g.done()


def sky_dome():
    g = Graph('M_Story_Sky', shading_model=unreal.MaterialShadingModel.MSM_UNLIT, two_sided=True)
    g.out(g.code('story_sky', F3, {'WP': g.node('WorldPosition'), 'Cam': g.node('CameraPositionWS')}), Property.MP_EMISSIVE_COLOR)
    g.done()


def build_materials(textures, only=''):
    """Makes every material, or just those of one look ('Real' or 'Story')."""
    if only != 'Story':
        build_real(textures)
    if only != 'Real':
        build_story()


def build_real(textures):
    leafy = {'shading_model': unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE, 'two_sided': True}
    real('Land', 'real_land', ('Trail', 'Sand', 'Wall', 'Boulder'), textures)
    real('Country', 'real_country', ('Trail', 'Sand', 'Wall', 'Boulder'), textures, masks=True)
    real('Ashlar', 'real_ashlar', (), textures, True)
    real('Stone', 'real_house', ('Wall', 'Sand'), textures, True)
    real('Rock', 'real_rock', ('Boulder',), textures, True)
    real_earth(textures)
    real_home(textures)
    real('Wood', 'real_wood', (), textures)
    real('Bark', 'real_bark', (), textures)
    real('Leaf', 'real_leaf', (), textures, **leafy)
    real('Shrub', 'real_shrub', (), textures, **leafy)
    real('Grass', 'real_grass', (), textures, **leafy)


def real_earth(textures):
    real('Earth', 'real_earth', ('Trail', 'Sand'), textures, True)


HOME = unreal.Vector(-458004, -663000, 67095), 30.0  # where the house of Zechariah and Elizabeth stands, in centimetres, and how far it is turned


def real_home(textures):
    """The walls of a house in which more than one scene plays. Unreal draws a new number for each copy whenever a level is
    built, so the same house would have its plaster in other spots. These have one number, and are measured from a place in
    the world, so that other copies of the house still differ."""
    def fixed(g):
        spot, turned = HOME
        away = g.node('Subtract')
        g.link(g.node('WorldPosition'), away, 'A')
        g.link(g.node('Constant3Vector', constant=unreal.LinearColor(spot.x, spot.y, spot.z)), away, 'B')
        place = g.node('Custom', code=f'float2 s; sincos(radians({turned}), s.x, s.y); return float3(P.x * s.y + P.y * s.x, P.y * s.y - P.x * s.x, P.z);', output_type=F3)
        nodes.add_custom_input(place, 'P')
        g.link(away, place, 'P')
        return {'Rnd': g.node('Constant', r=0.75), 'LP': place}

    real('Home', 'real_house', ('Wall', 'Sand'), textures, True, fixed=fixed)


def at_home(part):
    """Gives a house its own walls."""
    walls = unreal.load_asset(f'{FOLDER}/M_Real_Home')
    if not walls:
        raise RuntimeError('there is no M_Real_Home: run bethlehem.py real')
    for index, slot in enumerate(part.static_mesh.static_materials):
        if str(slot.material_slot_name) == 'Stone':
            part.set_material(index, walls)


def earth(look):
    """The trodden floor of a yard or a house. The storybook look has one plain colour for it, which magi.py makes."""
    return {'Earth': unreal.load_asset(f'{FOLDER}/M_Real_Earth' if look == 'Real' else '/Game/Magi/Materials/M_Story_Earth')}


def build_story():
    profile = toon_profile()
    toon('Country', 'story_country', profile, masks=True)
    for name in ('Land', 'Stone', 'Ashlar', 'Rock', 'Wood', 'Bark', 'Leaf', 'Shrub', 'Grass', 'Route_A', 'Route_B', 'Paper'):
        toon(name, f'story_{name.lower()}', profile)
    ink()
    sky_dome()


TEMPLE = ('Marble', 'Paving', 'Gold', 'Bronze', 'Veil')


def build_temple():
    """What only the temple in Jerusalem is made of. Run build_materials first."""
    profile = unreal.load_asset(f'{FOLDER}/TP_Story')
    for name in TEMPLE:
        real(name, f'real_{name.lower()}', (), '', True, metal=name in ('Gold', 'Bronze'), two_sided=name == 'Veil')
        toon(name, f'story_{name.lower()}', profile)


def temple_materials(prefix):
    return {slot: unreal.load_asset(f'{FOLDER}/M_{prefix}_{slot}') for slot in TEMPLE}


def spawn(actors, kind, label, z=0.0):
    actor = actors.spawn_actor_from_class(kind, unreal.Vector(0, 0, z * 100))
    actor.set_actor_label(label)
    return actor


def put(thing, **properties):
    for key, value in properties.items():
        thing.set_editor_property(key, value)


def sun(actors, lux, colour, width):
    light = spawn(actors, unreal.DirectionalLight, 'Sun', 200)
    light.set_actor_rotation(unreal.Rotator(0, -SUN_HEIGHT_DEG, SUN_FROM_DEG + 180 - 90), False)
    part = light.light_component
    part.set_mobility(unreal.ComponentMobility.MOVABLE)
    put(part, intensity=lux, light_source_angle=width, light_color=colour)
    return part


def sky_light(actors, **properties):
    part = spawn(actors, unreal.SkyLight, 'SkyLight', 200).light_component
    part.set_mobility(unreal.ComponentMobility.MOVABLE)
    # Real-time capture comes out thousands of times too bright on this Mac (Unreal 5.9.0, M6).
    put(part, real_time_capture=False, **properties)
    part.recapture_sky()


def picture(actors, **settings):
    """Camera settings for the whole level. Every setting named here is also switched on."""
    volume = spawn(actors, unreal.PostProcessVolume, 'Picture')
    volume.unbound = True
    values = volume.settings
    for key, value in settings.items():
        values.set_editor_property(f'override_{key}', True)
        values.set_editor_property(key, value)
    volume.settings = values
    return volume


def look_materials(prefix):
    return {slot: unreal.load_asset(f'{FOLDER}/M_{prefix}_{slot}') for slot in ('Land', 'Country', 'Stone', 'Ashlar', 'Rock', 'Wood', 'Bark', 'Leaf', 'Shrub', 'Grass')}


class Realistic:
    NAME = 'Realistic'
    PREFIX = 'Real'

    @staticmethod
    def model(name):
        return name

    @staticmethod
    def every(name):
        return 1

    @staticmethod
    def surfaces():
        return look_materials('Real')

    @staticmethod
    def tune_part(name, part):
        if name.startswith('tuft'):
            put(part, cast_shadow=False)

    @staticmethod
    def light(actors, wide=False):
        """`wide` is for the whole land, where the view reaches ten times as far and needs thinner haze."""
        part = sun(actors, 8.0, unreal.Color(r=255, g=252, b=248), 0.54)
        put(part, atmosphere_sun_light=True, cast_cloud_shadows=False)
        spawn(actors, unreal.SkyAtmosphere, 'Atmosphere')
        sky_light(actors)
        spawn(actors, unreal.VolumetricCloud, 'Clouds')
        fog = spawn(actors, unreal.ExponentialHeightFog, 'Haze', -300).component
        put(fog, fog_density=0.0007 if wide else 0.0016, fog_height_falloff=0.015, start_distance=30000.0,
            fog_inscattering_luminance=unreal.LinearColor(0.55, 0.72, 1.0), directional_inscattering_luminance=unreal.LinearColor(0.08, 0.06, 0.04) if wide else unreal.LinearColor(0.25, 0.20, 0.12))
        picture(actors, auto_exposure_method=unreal.AutoExposureMethod.AEM_MANUAL, auto_exposure_apply_physical_camera_exposure=False, auto_exposure_bias=-0.35 if wide else -0.15,
                bloom_intensity=0.4, vignette_intensity=0.25, motion_blur_amount=0.0,
                lumen_scene_view_distance=60000.0, lumen_max_trace_distance=60000.0)


class Storybook:
    NAME = 'Storybook'
    PREFIX = 'Story'

    @staticmethod
    def model(name):
        return name.replace('olive_', 'olive_story_').replace('palm_', 'palm_story_').replace('tuft_', 'tuft_story_').replace('shrub_', 'shrub_story_')

    @staticmethod
    def every(name):
        """Only one tuft or stone in so many is drawn: an illustrator leaves most of them out."""
        if name.startswith('tuft'):
            return 5
        return 3 if name.startswith('rock') else 1

    @staticmethod
    def surfaces():
        return look_materials('Story')

    @staticmethod
    def tune_part(name, part):
        if name.startswith('tuft'):
            put(part, cast_shadow=False)

    @staticmethod
    def light(actors, wide=False):
        sun(actors, math.pi, unreal.Color(r=255, g=250, b=238), 0.2)
        dome = spawn(actors, unreal.StaticMeshActor, 'Sky')
        dome.set_actor_scale3d(unreal.Vector(800000, 800000, 800000))  # 400 km to each side
        part = dome.static_mesh_component
        part.set_static_mesh(unreal.load_asset('/Engine/BasicShapes/Sphere'))
        part.set_material(0, unreal.load_asset(f'{FOLDER}/M_Story_Sky'))
        put(part, cast_shadow=False)
        sky_light(actors, intensity=0.6)
        volume = picture(actors, auto_exposure_method=unreal.AutoExposureMethod.AEM_MANUAL, auto_exposure_apply_physical_camera_exposure=False, auto_exposure_bias=0.0,
                         tone_curve_amount=0.0, expand_gamut=0.0, blue_correction=0.0, bloom_intensity=0.0, vignette_intensity=0.0, motion_blur_amount=0.0,
                         ambient_occlusion_intensity=0.0)
        settings = volume.settings
        blend = unreal.WeightedBlendables([unreal.WeightedBlendable(1.0, unreal.load_asset(f'{FOLDER}/M_Story_Ink'))])
        settings.set_editor_property('weighted_blendables', blend)
        volume.settings = settings


class Map(Storybook):
    """The whole land from far above, with the two roads drawn wide. Used by journey.py only."""
    NAME = 'Map'

    @staticmethod
    def surfaces():
        extra = {slot: unreal.load_asset(f'{FOLDER}/M_Story_{slot}') for slot in ('Route_A', 'Route_B', 'Paper')}
        return look_materials('Story') | extra
