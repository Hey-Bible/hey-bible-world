"""Imports the people of the crowd in the temple, in two looks, and makes what they wear.

    UnrealEditor-Cmd unreal/HeyBibleWorld.uproject -run=pythonscript -script="<this file> [cast] [materials] [real | story]"

Run unreal/Models/cast_crowd.py, crowd_faces.py and necks.py first, and bethlehem.py: the storybook look needs its light in bands. Makes
/Game/Crowd/Real and /Game/Crowd/Story, with a mesh and a picture for each recording. The app sets them down (HbwCrowd.cpp), so no level has them.
"""
import importlib
import json
import os
import sys

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.append(os.path.join(os.path.dirname(HERE), 'Models'))
import looks  # noqa: E402
import night  # noqa: E402
import scene  # noqa: E402
from cast.crowd import PEOPLE  # noqa: E402
from looks import F3, Graph, Property, linear, put  # noqa: E402

for module in (looks, scene, night):
    importlib.reload(module)  # a live editor keeps the old module between runs

DATA = os.path.join(os.path.dirname(os.path.dirname(HERE)), 'build', 'unreal', 'crowd')
GAME = '/Game/Crowd'
SETTINGS = 1  # raise this when the import below changes, so unchanged files are imported again
DYED = {'robe': 1, 'robe-fold': 1, 'tunic': 1, 'wrap': 2, 'mantle': 2, 'veil': 2}  # which of a person's two dyes a part takes
UNDYED = ('veil_elder', 'veil_merchant')  # their mantles have the second dye, and their head cloths stay as they are
LIGHTER = {'dyed': (1.25, 1.25, 1.25), 'skin': (1.2, 1.42, 1.5)}  # the weave under a dye is grey, and skin made for close-ups is dark and red in the sun
STAYS = ('robe', 'robe-fold', 'tunic', 'mantle', 'leather')  # what lies on the shoulders does not turn with the head,
WHOLE = ('beard', 'hair', 'grey-hair')  # and a beard turns with it down to its tip
LIFTED = {'wrap': 9.0, 'veil': 3.0}  # cm: a head cloth gives way to the shoulder that a turned head would push through it
WORN = {('merchant', 'brown'): 'hair', ('elder', 'cream'): 'wrap'}  # storybook parts are named by colour: his hair and beard, and his head cloth
THROAT = 0.35  # skin turns only over this much of the way below the chin: further down, a chest would come through its collar
VEIL_CM = 22  # a cloth down the back twists over this much more of its length, or it tears
NOWHERE = unreal.LinearColor(0, 0, 0, 0)  # the neck of whoever does not turn their head
FOLD = 0.72  # how much darker a drawn fold is than its robe

assets = unreal.EditorAssetLibrary


# ---- Importing ----

def recordings(folder):
    return sorted(f[:-4] for f in os.listdir(folder) if f.endswith('.glb'))


def import_moves(folder, target, names):
    """The pictures that move the people: half floats, read point by point."""
    tasks = []
    for name in names:
        file = os.path.join(folder, f'{name}.exr')
        path, stamp = f'{target}/T_{name}', f'{scene.digest(file)} {SETTINGS}'
        if assets.does_asset_exist(path) and assets.get_metadata_tag(unreal.load_asset(path), 'SourceStamp') == stamp:
            continue
        task = unreal.AssetImportTask()
        task.filename, task.destination_path, task.destination_name = file, target, f'T_{name}'
        task.automated, task.replace_existing, task.save = True, True, False
        tasks.append((task, path, stamp))
    looks.tools.import_asset_tasks([t for t, _, _ in tasks])
    for _, path, stamp in tasks:
        texture = unreal.load_asset(path)
        put(texture, compression_settings=unreal.TextureCompressionSettings.TC_HDR, srgb=False, filter=unreal.TextureFilter.TF_NEAREST,
            mip_gen_settings=unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS, never_stream=True, lod_group=unreal.TextureGroup.TEXTUREGROUP_16_BIT_DATA)
        assets.set_metadata_tag(texture, 'SourceStamp', stamp)
        assets.save_loaded_asset(texture)


def import_cast(look):
    folder, target = os.path.join(DATA, look), f'{GAME}/{look.capitalize()}'
    names = recordings(folder)
    scene.import_models(folder, target, nanite=False)  # it moves point by point
    import_moves(folder, target, names)


# ---- What they are made of ----

def between_frames(g, first):
    """A number that the app changes, and what it was one frame ago. The renderer has to know how each point moved, or a turning face smears."""
    out = g.node('PreviousFrameSwitch')
    for pin, number in (('Current Frame', first), ('Previous Frame', first + 1)):
        g.link(g.node('PerInstanceCustomData', data_index=number), out, pin)
    return out


def moving(g, look):
    """The nodes that move a point, the same in both looks. Returns where the surface faces."""
    space = unreal.MaterialVectorCoordTransformSource, unreal.MaterialVectorCoordTransform
    first = unreal.load_asset(f'{GAME}/{look}/T_man_walk')
    picture = g.node('TextureObjectParameter', parameter_name='Moves', texture=first, sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    look, warm, gaze = (between_frames(g, first) for first in (8, 10, 12))
    code = g.code('crowd_moves', F3, {
        'Moves': picture, 'Number': g.node('TextureCoordinate', coordinate_index=1), 'Now': g.node('Time'),
        'Rest': g.node('LocalPosition', included_offsets=unreal.PositionIncludedOffsets.EXCLUDE_OFFSETS), 'Look': look, 'Warm': warm, 'Gaze': gaze,
        'Faces': g.node('ScalarParameter', parameter_name='Faces', default_value=0), 'Speaks': g.node('ScalarParameter', parameter_name='Speaks', default_value=0),
        'Neck': g.node('VectorParameter', parameter_name='Neck', default_value=NOWHERE), 'Bend': g.node('VectorParameter', parameter_name='Bend', default_value=NOWHERE),
        'Phase': g.node('PerInstanceCustomData', data_index=0), 'Rate': g.node('PerInstanceCustomData', data_index=1),
        'Frames': g.node('ScalarParameter', parameter_name='Frames', default_value=1), 'Rows': g.node('ScalarParameter', parameter_name='Rows', default_value=1)}, [('Facing', F3)])
    out = []
    for source in ('return', 'Facing'):
        turned = g.node('Transform', transform_source_type=space[0].TRANSFORMSOURCE_INSTANCE, transform_type=space[1].TRANSFORM_WORLD)
        g.link(code, turned, '', source)
        out.append(turned)
    g.out(out[0], Property.MP_WORLD_POSITION_OFFSET)
    facing = g.node('VertexInterpolator')
    g.link(out[1], facing)
    return facing


def dyed(g, colour, output=''):
    """The colour of a part, times one of the two dyes of this person, or neither."""
    which = g.node('ScalarParameter', parameter_name='Dye', default_value=0)
    dyes = [g.node('PerInstanceCustomData3Vector', data_index=k) for k in (2, 5)]
    code = g.node('Custom', code='return Colour.rgb * (Which < 0.5 ? 1 : Which < 1.5 ? First : Second);', output_type=F3, description='dye')
    for name, source, pin in (('Colour', colour, output), ('Which', which, ''), ('First', dyes[0], ''), ('Second', dyes[1], '')):
        looks.nodes.add_custom_input(code, name)
        g.link(source, code, name, pin)
    return code


def real_parent(name, **properties):
    g = Graph(name, f'{GAME}/Materials', two_sided=True, tangent_space_normal=False, **properties)
    kind = unreal.MaterialSamplerType
    colour = g.node('TextureSampleParameter2D', parameter_name='Colour', texture=unreal.load_asset('/Engine/EngineResources/WhiteSquareTexture'), sampler_type=kind.SAMPLERTYPE_COLOR)
    bumps = g.node('TextureSampleParameter2D', parameter_name='Normal', texture=unreal.load_asset('/Engine/EngineMaterials/DefaultNormal'), sampler_type=kind.SAMPLERTYPE_NORMAL)
    inputs = {'Facing': moving(g, 'Real'), 'WP': g.node('WorldPosition'), 'UV': g.node('TextureCoordinate', coordinate_index=0), 'Side': g.node('TwoSidedSign'), 'Bump': bumps}
    g.out(g.code('crowd_weave', F3, inputs), Property.MP_NORMAL)
    tint = g.node('Multiply')
    g.link(colour, tint, 'A', 'RGB')
    g.link(g.node('VectorParameter', parameter_name='Tint', default_value=unreal.LinearColor(1, 1, 1)), tint, 'B')
    g.out(dyed(g, tint), Property.MP_BASE_COLOR)
    g.out(g.node('ScalarParameter', parameter_name='Rough', default_value=0.8), Property.MP_ROUGHNESS)
    g.out(g.node('Constant', r=0.3), Property.MP_SPECULAR)
    if properties.get('blend_mode') == unreal.BlendMode.BLEND_MASKED:
        g.out(colour, Property.MP_OPACITY_MASK, 'A')
    g.done()
    return g.material


def story_parent():
    g = Graph('M_Story_Crowd', f'{GAME}/Materials', two_sided=True, tangent_space_normal=False)
    facing = moving(g, 'Story')
    colour = dyed(g, g.node('VectorParameter', parameter_name='Colour'))
    looks.toon_surface(g, colour, unreal.load_asset(f'{looks.FOLDER}/TP_Story'), facing)
    return g.material


def necks_of(look):
    """What necks.py found for everybody in one look."""
    path = os.path.join(DATA, 'necks.json')
    found = {}
    if os.path.exists(path):
        with open(path) as f:
            found = json.load(f)
    if look not in found:
        raise RuntimeError(f'{path} has no necks for the look {look!r}. Run unreal/Models/necks.py after cast_crowd.py.')
    return found[look]


def face_of(look, name, info):
    """The parts that move with the face in one recording, as crowd_faces.py left them in its numbers. Animals and things have none."""
    if name.split('_')[0] in PEOPLE and not info.get('face'):
        raise RuntimeError(f'{name} has no face in the look {look!r}. Run unreal/Models/crowd_faces.py after cast_crowd.py.')
    return info.get('face', ())


def turning(neck, who, slot):
    """Where a part turns with the head, for crowd_moves.hlsl. `neck` is what necks.py found, or None."""
    part = WORN.get((who, slot), slot.split('_')[0])
    if not neck or part in STAYS:
        return {'Neck': (0, 0, 0), 'Bend': (0, 0, 0)}
    low, high = (-2, -1) if part in WHOLE else (neck['low'], neck['high'])
    if part == 'skin':
        low = high - THROAT * (high - low)  # the chest and the shoulders are skin too, under the clothes
    if part == 'veil':
        low -= VEIL_CM
    return {'Neck': (neck['x'], neck['y'], LIFTED.get(part, 0)), 'Bend': (low, high, neck['reach'])}


def dress(look, name, slots, make):
    """A material for every slot of one mesh, on the mesh itself. `make(slot)` gives parent, colours, numbers and pictures."""
    with open(os.path.join(DATA, look, f'{name}.json')) as f:
        info = json.load(f)
    neck, who, face = necks_of(look).get(name), name.split('_')[0], face_of(look, name, info)
    target = f'{GAME}/{look.capitalize()}'
    mesh, moves = unreal.load_asset(f'{target}/{name}'), unreal.load_asset(f'{target}/T_{name}')
    for index, slot in enumerate(slots):
        parent, colours, numbers, pictures = make(slot)
        made = f'M_{look.capitalize()}_{name}_{slot}'
        night.variant(made, parent, {**colours, **turning(neck, who, slot)}, {**numbers, 'Frames': info['frames'], 'Rows': info['rows'], 'Faces': float(slot in face), 'Speaks': float(name.endswith('_talk'))}, {**pictures, 'Moves': moves}, f'{GAME}/Materials')
        mesh.set_material(index, unreal.load_asset(f'{GAME}/Materials/{made}'))
    box = mesh.get_bounding_box()
    grow = unreal.Vector(30, 30, 15)  # a step reaches further than the rest shape
    put(mesh, positive_bounds_extension=grow, negative_bounds_extension=grow)
    assets.save_loaded_asset(mesh)
    unreal.log(f'DRESSED {look} {name}: {len(slots)} parts, {box}')


def slots_of(look, name):
    return [str(s.material_slot_name) for s in unreal.load_asset(f'{GAME}/{look.capitalize()}/{name}').static_materials]


def story_materials():
    parent = story_parent()

    def make(slot):
        if slot in DYED:
            shade = FOLD if slot == 'robe-fold' else 1.0
            return parent, {'Colour': (shade, shade, shade)}, {'Dye': DYED[slot]}, {}
        return parent, {'Colour': linear(slot)}, {'Dye': 0}, {}
    for name in recordings(os.path.join(DATA, 'story')):
        dress('story', name, slots_of('story', name), make)


def real_materials():
    solid = real_parent('M_Real_Crowd')
    hair = real_parent('M_Real_CrowdHair', blend_mode=unreal.BlendMode.BLEND_MASKED, opacity_mask_clip_value=0.4)
    names, parts = recordings(os.path.join(DATA, 'real')), {}
    for name in names:
        with open(os.path.join(DATA, 'real', f'{name}.materials.json')) as f:
            parts |= json.load(f)
    pictures = night.import_pictures(f'{GAME}/Real/Pictures', parts)

    def make(slot):
        part = parts[slot]
        colour = part['colour']
        found = {pin: pictures[part[use]] for pin, use in (('Colour', 'colour'), ('Normal', 'normal')) if isinstance(part.get(use), str)}
        dye = 0 if slot in UNDYED else DYED.get(slot.split('_')[0], 0)
        lighter = LIGHTER['dyed'] if dye else LIGHTER.get(part.get('kind'), (1, 1, 1))
        tint = lighter if isinstance(colour, str) else tuple(a * b for a, b in zip(lighter, night.srgb(colour)))
        return hair if part.get('alpha') else solid, {'Tint': tint}, {'Rough': part['rough'], 'Dye': dye}, found
    for name in names:
        dress('real', name, slots_of('real', name), make)


def main(words):
    steps = words if set(words) - {'real', 'story'} else [*words, 'cast', 'materials']
    unknown = set(steps) - {'cast', 'materials', 'real', 'story'}
    if unknown:
        raise RuntimeError(f'Unknown step: {", ".join(sorted(unknown))}')
    wanted = [w for w in ('story', 'real') if w in steps] or ['story', 'real']
    if 'cast' in steps:
        for look in wanted:
            import_cast(look)
    if 'materials' in steps:
        for look, build in (('story', story_materials), ('real', real_materials)):
            if look in wanted:
                build()
    unreal.log('BUILT /Game/Crowd')


main(sys.argv[1:])
