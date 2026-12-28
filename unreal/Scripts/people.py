"""Who has a MetaHuman head, and what each head is made of."""
import os

ABOUT = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'build', 'unreal', 'people')
GAME = '/Game/People'
GROOMS = '/MetaHumanCharacter/Optional/Grooms'
HAIR = '/MetaHumanCharacter/Materials/MI_Hair'
COMBED_ON = f'{GROOMS}/GroomMesh/SKM_Groom_Head_Legacy02'  # the head that all beards, brows and lashes were made for

# preset: the one of Epic's people we start from. skin: another tone, where u goes from light to dark and v from pale to
# warm. hair: piece by piece. hair_colour: settings of Epic's hair material.
PEOPLE = {
    'joseph': {
        'preset': 'Mateo',
        'hair': {'Beards': 'Beard_L_Full', 'Mustaches': 'Mustache_L_Full', 'Eyebrows': 'Eyebrows_M_Wide', 'Eyelashes': 'Eyelashes_S_Sparse'},
    },
    'mary': {
        'preset': 'Sunita',
        'hair': {'Eyebrows': 'Eyebrows_M_Natural', 'Eyelashes': 'Eyelashes_L_SlightCurl'},
    },
    'elder': {
        'preset': 'Lorenzo', 'skin': {'u': 0.55, 'v': 0.60},
        'hair': {'Beards': 'Beard_L_Full', 'Mustaches': 'Mustache_L_Full', 'Eyebrows': 'Eyebrows_M_Unruly', 'Eyelashes': 'Eyelashes_S_Sparse'},
        'hair_colour': {'WhiteAmount': 0.8, 'hairMelanin': 0.5},
    },
    'younger': {
        'preset': 'Victor', 'skin': {'u': 0.60, 'v': 0.66},
        'hair': {'Beards': 'Beard_M_Curly', 'Mustaches': 'Mustache_M_Curly', 'Eyebrows': 'Eyebrows_M_Thick', 'Eyelashes': 'Eyelashes_S_Fine'},
    },
    'youth': {
        'preset': 'Trey',
        'hair': {'Hair': 'Hair_S_Messy', 'Eyebrows': 'Eyebrows_M_Natural', 'Eyelashes': 'Eyelashes_S_Fine'},
    },
}


def groom(kind, piece):
    return f'{GROOMS}/GroomAssets/{kind}/{piece}/{piece}'
