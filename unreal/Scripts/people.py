"""Who has a MetaHuman head, and what each head is made of."""
import os

ABOUT = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'build', 'unreal', 'people')
GAME = '/Game/People'
GROOMS = '/MetaHumanCharacter/Optional/Grooms'
COMBED_ON = f'{GROOMS}/GroomMesh/SKM_Groom_Head_Legacy02'  # the head that all beards, brows and lashes were made for

# preset: the one of Epic's people we start from. hair: piece by piece.
PEOPLE = {
    'joseph': {
        'preset': 'Mateo',
        'hair': {'Beards': 'Beard_M_Curly', 'Mustaches': 'Mustache_M_Curly', 'Eyebrows': 'Eyebrows_M_Wide', 'Eyelashes': 'Eyelashes_S_Sparse'},
    },
}


def groom(kind, piece):
    return f'{GROOMS}/GroomAssets/{kind}/{piece}/{piece}'
