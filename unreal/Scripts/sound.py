"""Imports the sounds of the app.

    UnrealEditor-Cmd unreal/HeyBibleWorld.uproject -run=pythonscript -script="<this file>"

Run unreal/Models/sounds.py first. Makes /Game/Sound, with one sound for each file in build/unreal/sound, and takes away those that have no file any more. HbwSound.cpp plays them.
"""
import json
import os
import sys

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import looks  # noqa: E402
import scene  # noqa: E402

UNREAL = os.path.dirname(HERE)
DATA, GAME = os.path.join(os.path.dirname(UNREAL), 'build', 'unreal', 'sound'), '/Game/Sound'
MADE = os.path.join(UNREAL, 'Content', 'Sound')
SETTINGS = 1  # raise this when the import below changes, so unchanged files are imported again

assets = unreal.EditorAssetLibrary


def loops():
    """The sounds that go on without an end."""
    with open(os.path.join(UNREAL, 'Content', 'Explore', 'sounds.json')) as f:
        said = json.load(f)
    return {bed['sound'] for bed in said['beds']} | {name for spot in said['spots'] if 'pause' not in spot for name in spot['sounds']}


def main():
    endless, tasks = loops(), []
    files = sorted(f for f in os.listdir(DATA) if f.endswith('.wav'))
    for old in sorted(os.listdir(MADE)) if os.path.isdir(MADE) else []:
        if old.endswith('.uasset') and f'{old[:-7]}.wav' not in files:
            os.remove(os.path.join(MADE, old))  # delete_asset() does nothing without an editor window
            unreal.log(f'GONE {old}')
    for file in files:
        name = file[:-4]
        path, stamp = f'{GAME}/{name}', f'{scene.digest(os.path.join(DATA, file))} {SETTINGS} {name in endless}'
        if assets.does_asset_exist(path) and assets.get_metadata_tag(unreal.load_asset(path), 'SourceStamp') == stamp:
            continue
        task = unreal.AssetImportTask()
        task.filename, task.destination_path, task.destination_name = os.path.join(DATA, file), GAME, name
        task.automated, task.replace_existing, task.save = True, True, False
        tasks.append((task, path, stamp, name))
    looks.tools.import_asset_tasks([task for task, *_ in tasks])
    for _, path, stamp, name in tasks:
        sound = unreal.load_asset(path)
        looks.put(sound, looping=name in endless)
        assets.set_metadata_tag(sound, 'SourceStamp', stamp)
        assets.save_loaded_asset(sound)
    unreal.log(f'BUILT {GAME}, {len(tasks)} new')


main()
