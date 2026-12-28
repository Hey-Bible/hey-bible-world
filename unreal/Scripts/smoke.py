"""Checks that Python can drive the editor: makes a level, puts a cube in it, saves it and reads it back."""
import json
import os

import unreal

LEVEL = "/Game/Smoke/Smoke"
OUT = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()), "smoke.json")

levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
if unreal.EditorAssetLibrary.does_asset_exist(LEVEL):
    levels.load_level("/Engine/Maps/Entry")
    unreal.EditorAssetLibrary.delete_asset(LEVEL)
if not levels.new_level(LEVEL):
    raise RuntimeError(f"could not make {LEVEL}")
cube = actors.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0, 0, 100))
cube.set_actor_label("SmokeCube")
cube.static_mesh_component.set_static_mesh(unreal.load_asset("/Engine/BasicShapes/Cube"))
saved = levels.save_current_level()
levels.load_level(LEVEL)
found = [a.get_actor_label() for a in actors.get_all_level_actors() if a.get_actor_label() == "SmokeCube"]
result = {"engine": unreal.SystemLibrary.get_engine_version(), "saved": saved, "found": found}
with open(OUT, "w") as f:
    json.dump(result, f)
unreal.log(f"SMOKE {json.dumps(result)}")
