"""Makes copies of the Bethlehem levels that look through one fixed camera, for measuring speed.

    UnrealEditor-Cmd ... -run=pythonscript -script="unreal/Scripts/speed.py"

Then run a copy with `-game -csvCaptureFrames=400 -csvGpuStats -ExitAfterCsvProfiling` (docs/unreal.md).
"""
import json
import os

import unreal

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
with open(os.path.join(ROOT, 'build', 'unreal', 'bethlehem-judah', 'layout.json')) as f:
    key = json.load(f)['shots']['village']['keys'][2]
at, to = (unreal.Vector(v[0] * 100, -v[1] * 100, v[2] * 100) for v in (key['at'], key['to']))
levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
for look in ('Realistic', 'Storybook'):
    levels.load_level(f'/Game/Bethlehem/{look}')
    camera = actors.spawn_actor_from_class(unreal.CameraActor, at, unreal.MathLibrary.find_look_at_rotation(at, to))
    camera.set_editor_property('auto_activate_for_player', unreal.AutoReceiveInput.PLAYER0)
    camera.camera_component.set_field_of_view(58.7)
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    if not unreal.EditorLoadingAndSavingUtils.save_map(world, f'/Game/Speed/{look}'):
        raise RuntimeError(f'could not save /Game/Speed/{look}')
    unreal.log(f'BUILT /Game/Speed/{look}')
