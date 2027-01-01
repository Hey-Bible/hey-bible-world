"""Reads how a face moves, as unreal/Models/face_life.py wrote it. Plain Python, so it is tested without Unreal."""
import array
import json
import os
import zlib

NUMBERS = 7  # for each bone of a face: its shift and its turn, w first


def stamps(folder):
    """A checksum of every <name>.head.json in a folder, and of every <name>.look.json, for who keeps his own head. People look at each other, so a face depends on all the heads of its scene."""
    out = {}
    for file in sorted(os.listdir(folder)):
        if file.endswith(('.head.json', '.look.json')):
            with open(os.path.join(folder, file), 'rb') as source:
                out[file] = zlib.crc32(source.read())
    return out


def read(file, frames):
    """The bones of the face that belongs to <name>.head.json, and how they move, frame by frame. The head has this many frames."""
    about_face = file.replace('.head.json', '.face.json')
    if not os.path.exists(about_face):
        raise RuntimeError(f'{about_face} is missing: run unreal/Models/face_life.py first')
    with open(about_face) as source:
        known = json.load(source)
    if known.get('heads') != stamps(os.path.dirname(file)):
        raise RuntimeError(f'{about_face} was made for other head movements than those beside it: run face_life.py again')
    bones, count = known['bones'], known['frames']
    if count != frames:
        raise RuntimeError(f'{file}: the face has {count} frames and the head {frames}: run face_life.py again')
    numbers = array.array('f')
    with open(file.replace('.head.json', '.face.bin'), 'rb') as source:
        numbers.frombytes(source.read())
    if len(numbers) != len(bones) * frames * NUMBERS:
        raise RuntimeError(f'{file}: the face has {len(numbers)} numbers for {len(bones)} bones and {frames} frames')
    return bones, numbers
