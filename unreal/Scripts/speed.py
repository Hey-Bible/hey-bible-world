"""Makes copies of the levels that look through one fixed camera, for measuring speed.

    UnrealEditor-Cmd ... -run=pythonscript -script="unreal/Scripts/speed.py [view ...]"

Then run a copy as in "Measure speed" in docs/unreal.md.
"""
import json
import os
import sys

import unreal

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
# name: the scene, its data folder, the shot and which of its keys to stand at
VIEWS = {
    '': ('/Game/Bethlehem', 'bethlehem-judah', 'village', 2),
    'Nazareth': ('/Game/Journey', 'journey', 'nazareth', 0),
    'Jerusalem': ('/Game/Journey', 'journey', 'jerusalem', 0),
}
levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
for view in sys.argv[1:] or VIEWS:
    game, data, shot, number = VIEWS[view]
    with open(os.path.join(ROOT, 'build', 'unreal', data, 'shots.json')) as f:
        key = json.load(f)[shot]['keys'][number]
    at, to = (unreal.Vector(v[0] * 100, -v[1] * 100, v[2] * 100) for v in (key['at'], key['to']))
    for look in ('Realistic', 'Storybook'):
        level = f'{game}/{look}'
        if not unreal.EditorAssetLibrary.does_asset_exist(level) or not levels.load_level(level):
            raise RuntimeError(f'There is no level {level}. Run the model builder of its scene first.')
        camera = actors.spawn_actor_from_class(unreal.CameraActor, at, unreal.MathLibrary.find_look_at_rotation(at, to))
        camera.set_editor_property('auto_activate_for_player', unreal.AutoReceiveInput.PLAYER0)
        camera.camera_component.set_field_of_view(58.7)
        world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
        if not unreal.EditorLoadingAndSavingUtils.save_map(world, f'/Game/Speed/{look}{view}'):
            raise RuntimeError(f'could not save /Game/Speed/{look}{view}')
        unreal.log(f'BUILT /Game/Speed/{look}{view}')
