"""Who has a MetaHuman head, and what each head is made of."""
import os

ABOUT = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'build', 'unreal', 'people')
GAME = '/Game/People'
GROOMS = '/MetaHumanCharacter/Optional/Grooms'
HAIR = '/MetaHumanCharacter/Materials/MI_Hair'
STANDARD_HEAD = f'{GROOMS}/GroomMesh/SKM_Groom_Head_Legacy02'  # headfit.AREAS are places on this one

# preset: the one of Epic's people we start from. blend: whose faces to mix, and how much of each.
# brows: how many centimetres the brows come forward. skin: changes to theirs, mostly another tone, where u goes from light to dark and v from pale to
# warm. hair: piece by piece. hair_colour: settings of Epic's hair material.
# size and chest: less than 1 where the head pushes through the head cloth, or its shoulders through the clothes.
PEOPLE = {
    'joseph': {
        'preset': 'Mateo',
        'hair': {'Beards': 'Beard_L_Full', 'Mustaches': 'Mustache_L_Full', 'Eyebrows': 'Eyebrows_M_Wide', 'Eyelashes': 'Eyelashes_S_Sparse'},
    },
    'mary': {
        'preset': 'Sunita', 'size': 0.93, 'skin': {'show_top_underwear': False},
        'hair': {'Hair': 'Hair_S_LowPonytail', 'Eyebrows': 'Eyebrows_M_Natural', 'Eyelashes': 'Eyelashes_L_SlightCurl'},
    },
    'elder': {
        'preset': 'Lorenzo', 'size': 0.94, 'chest': 0.78, 'skin': {'u': 0.55, 'v': 0.60},
        'hair': {'Beards': 'Beard_L_Full', 'Mustaches': 'Mustache_L_Full', 'Eyebrows': 'Eyebrows_M_Unruly', 'Eyelashes': 'Eyelashes_S_Sparse'},
        'hair_colour': {'WhiteAmount': 0.8, 'hairMelanin': 0.5},
    },
    'younger': {
        'preset': 'Victor', 'skin': {'u': 0.60, 'v': 0.66},
        'hair': {'Beards': 'Beard_M_Curly', 'Mustaches': 'Mustache_M_Curly', 'Eyebrows': 'Eyebrows_M_Thick', 'Eyelashes': 'Eyelashes_S_Fine'},
    },
    'youth': {
        'preset': 'Trey', 'chest': 0.78,
        'hair': {'Hair': 'Hair_S_Messy', 'Eyebrows': 'Eyebrows_M_Natural', 'Eyelashes': 'Eyelashes_S_Fine'},
    },
    'magus1': {
        'preset': 'Jorge', 'size': 0.95, 'chest': 0.85, 'skin': {'u': 0.55, 'v': 0.60},
        'hair': {'Beards': 'Beard_L_Full', 'Mustaches': 'Mustache_L_Full', 'Eyebrows': 'Eyebrows_M_Unruly', 'Eyelashes': 'Eyelashes_S_Sparse'},
        'hair_colour': {'WhiteAmount': 0.65, 'hairMelanin': 0.6},
    },
    'magus2': {
        'preset': 'Orlando', 'size': 0.97, 'skin': {'u': 0.58, 'v': 0.64},
        'hair': {'Beards': 'Beard_M_Curly', 'Mustaches': 'Mustache_M_Curly', 'Eyebrows': 'Eyebrows_M_Thick', 'Eyelashes': 'Eyelashes_S_Fine'},
    },
    'magus3': {
        'preset': 'Mikel', 'size': 0.96, 'chest': 0.85, 'skin': {'u': 0.52, 'v': 0.60},
        'hair': {'Beards': 'Beard_L_Full', 'Mustaches': 'Mustache_L_Full', 'Eyebrows': 'Eyebrows_M_Natural', 'Eyelashes': 'Eyelashes_S_Fine'},
    },
    'simeon': {
        'preset': 'Walter', 'size': 0.95, 'chest': 0.80, 'skin': {'u': 0.50, 'v': 0.60},
        'hair': {'Beards': 'Beard_L_Full', 'Mustaches': 'Mustache_L_Full', 'Eyebrows': 'Eyebrows_M_Unruly', 'Eyelashes': 'Eyelashes_S_Sparse'},
        'hair_colour': {'WhiteAmount': 0.95, 'hairMelanin': 0.25},
    },
    'teacher-old': {
        'preset': 'Bruce', 'size': 0.95, 'chest': 0.80, 'skin': {'u': 0.50, 'v': 0.60},
        'hair': {'Beards': 'Beard_L_Full', 'Mustaches': 'Mustache_L_Full', 'Eyebrows': 'Eyebrows_M_Unruly', 'Eyelashes': 'Eyelashes_S_Sparse'},
        'hair_colour': {'WhiteAmount': 0.9, 'hairMelanin': 0.3},
    },
    'teacher-grey': {
        'preset': 'Lorenzo', 'blend': {'Lorenzo': 0.5, 'Orlando': 0.5}, 'size': 0.95, 'chest': 0.80, 'skin': {'u': 0.40, 'v': 0.55}, 'brows': 0.2,
        'hair': {'Beards': 'Beard_L_Full', 'Mustaches': 'Mustache_L_Full', 'Eyebrows': 'Eyebrows_M_Thick', 'Eyelashes': 'Eyelashes_S_Sparse'},
        'hair_colour': {'WhiteAmount': 0.4, 'hairMelanin': 0.7},
    },
    'teacher-young': {
        'preset': 'Trey', 'blend': {'Victor': 0.6, 'Trey': 0.4}, 'size': 0.95, 'chest': 0.80, 'skin': {'u': 0.42, 'v': 0.55, 'face_texture_index': 85}, 'brows': 0.2,
        'hair': {'Beards': 'Beard_M_Curly', 'Mustaches': 'Mustache_M_Curly', 'Eyebrows': 'Eyebrows_M_Natural', 'Eyelashes': 'Eyelashes_S_Sparse'},
    },
    'gabriel': {
        'preset': 'Mateo', 'blend': {'Mateo': 0.6, 'Orlando': 0.4}, 'size': 0.97, 'chest': 0.80, 'skin': {'u': 0.42, 'v': 0.55, 'face_texture_index': 85}, 'brows': 0.2,
        'hair': {'Hair': 'Hair_S_BobLayered', 'Beards': 'Beard_S_Curly', 'Mustaches': 'Mustache_S_Curly', 'Eyebrows': 'Eyebrows_M_Thick', 'Eyelashes': 'Eyelashes_S_Sparse'},
        'hair_colour': {'hairMelanin': 1.0},
    },
    'anna': {
        'preset': 'Grace', 'size': 0.93, 'chest': 0.85, 'skin': {'u': 0.52, 'v': 0.60, 'show_top_underwear': False},
        'hair': {'Hair': 'Hair_S_LowPonytail', 'Eyebrows': 'Eyebrows_M_Natural', 'Eyelashes': 'Eyelashes_S_Sparse'},
        'hair_colour': {'WhiteAmount': 0.8, 'hairMelanin': 0.4},
    },
    'elizabeth': {
        'preset': 'Grace', 'blend': {'Grace': 0.5, 'Sunita': 0.5}, 'size': 0.93, 'chest': 0.85, 'skin': {'u': 0.50, 'v': 0.58, 'show_top_underwear': False},
        'hair': {'Hair': 'Hair_S_LowPonytail', 'Eyebrows': 'Eyebrows_M_Natural', 'Eyelashes': 'Eyelashes_S_Sparse'},
        'hair_colour': {'WhiteAmount': 0.7, 'hairMelanin': 0.45},
    },
    'zechariah': {
        'preset': 'Walter', 'blend': {'Walter': 0.5, 'Jorge': 0.5}, 'size': 0.95, 'chest': 0.64, 'skin': {'u': 0.48, 'v': 0.58}, 'brows': 0.1,
        'hair': {'Beards': 'Beard_L_Full', 'Mustaches': 'Mustache_L_Full', 'Eyebrows': 'Eyebrows_M_Unruly', 'Eyelashes': 'Eyelashes_S_Sparse'},
        'hair_colour': {'WhiteAmount': 0.85, 'hairMelanin': 0.35},
    },
    'kinsman': {
        'preset': 'Mateo', 'blend': {'Mateo': 0.5, 'Lorenzo': 0.5}, 'size': 0.95, 'chest': 0.80, 'skin': {'u': 0.44, 'v': 0.56, 'face_texture_index': 85}, 'brows': 0.2,
        'hair': {'Beards': 'Beard_L_Full', 'Mustaches': 'Mustache_L_Full', 'Eyebrows': 'Eyebrows_M_Thick', 'Eyelashes': 'Eyelashes_S_Sparse'},
        'hair_colour': {'hairMelanin': 0.9},
    },
    'kinswoman': {
        'preset': 'Sunita', 'blend': {'Sunita': 0.55, 'Jelena': 0.45}, 'size': 0.93, 'chest': 0.85, 'skin': {'u': 0.44, 'v': 0.56, 'show_top_underwear': False},
        'hair': {'Hair': 'Hair_S_LowPonytail', 'Eyebrows': 'Eyebrows_M_Natural', 'Eyelashes': 'Eyelashes_S_Sparse'},
    },
    'neighbor': {
        'preset': 'Grace', 'blend': {'Grace': 0.35, 'Asha': 0.30, 'Jelena': 0.35}, 'size': 0.93, 'chest': 0.85, 'skin': {'u': 0.46, 'v': 0.57, 'show_top_underwear': False},
        'hair': {'Hair': 'Hair_S_LowPonytail', 'Eyebrows': 'Eyebrows_M_Natural', 'Eyelashes': 'Eyelashes_S_Sparse'},
        'hair_colour': {'WhiteAmount': 0.15, 'hairMelanin': 0.7},
    },
}


def groom(kind, piece):
    return f'{GROOMS}/GroomAssets/{kind}/{piece}/{piece}'


def binding(kind, piece):
    """Epic's own binding of a piece of hair, which knows the head it was combed on."""
    return f'{GROOMS}/Bindings/{kind}/{piece}_Binding'
