"""Renders shots of a scene with Unreal's movie renderer.

Run it inside an open editor (it needs a graphics card and a ticking engine):

    render.py <Realistic|Storybook|Map> <shot> [still|video|draft]

Pictures go to build/unreal/renders/<look in lower case>/<shot>-<mode>/. Both looks use the same cameras, from
shots.json (Bethlehem) and journey_shots.json (the whole land), where heights are metres above the
ground, or from the plan of the scene (shepherds.py). The model builders add the ground, so run them again after editing those files. When all
frames are written the log says RENDERED, or RENDER FAILED.
"""
import json
import os
import shutil
import sys

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
FPS = 30
SENSOR_MM = 36.0
CUES = '/Game/Shepherds/Materials/Cues'

# Where the levels of a scene are, and the folder with its layout.
SCENES = {'/Game/Bethlehem': 'bethlehem-judah', '/Game/Journey': 'journey', '/Game/Shepherds': 'shepherds', '/Game/Birth': 'birth', '/Game/Magi': 'magi', '/Game/Presentation': 'presentation', '/Game/Teachers': 'teachers', '/Game/Annunciation': 'annunciation', '/Game/Visitation': 'visitation', '/Game/Naming': 'naming', '/Game/Incense': 'incense'}
SIZES = {'still': (2560, 1440), 'video': (1920, 1080), 'draft': (1280, 720)}

# These outlive the script, or the renderer would be collected halfway through a shot.
unreal.hbw_render = getattr(unreal, 'hbw_render', None)


def camera_track(sequence, shot):
    # The camera lives in the open level only; the level is not saved with it.
    actor = unreal.get_editor_subsystem(unreal.EditorActorSubsystem).spawn_actor_from_class(unreal.CineCameraActor, unreal.Vector())
    camera = sequence.add_possessable(actor)
    part = actor.get_cine_camera_component()
    film = part.filmback
    film.sensor_width, film.sensor_height = SENSOR_MM, SENSOR_MM * 9 / 16
    part.set_editor_property('filmback', film)
    focus = part.focus_settings
    focus.focus_method = unreal.CameraFocusMethod.DISABLE
    part.set_editor_property('focus_settings', focus)
    part.set_editor_property('current_focal_length', shot['lens_mm'])

    first = shot.get('start_frame', 0)
    last = max(1, round(shot['keys'][-1]['s'] * FPS)) + first
    section = camera.add_track(unreal.MovieScene3DTransformTrack).add_section()
    section.set_range(first - FPS, last + FPS)  # the renderer looks a little before the first frame
    channels = {str(c.channel_name): c for c in section.get_all_channels()}
    turn = None
    for key in shot['keys']:
        at, to = (unreal.Vector(v[0] * 100, -v[1] * 100, v[2] * 100) for v in (key['at'], key['to']))
        look = unreal.MathLibrary.find_look_at_rotation(at, to)
        turn = look.yaw if turn is None else turn + (look.yaw - turn + 180) % 360 - 180
        values = {'Location.X': at.x, 'Location.Y': at.y, 'Location.Z': at.z, 'Rotation.X': 0.0, 'Rotation.Y': look.pitch, 'Rotation.Z': turn}
        for name, value in values.items():
            channels[name].add_key(unreal.FrameNumber(first + round(key['s'] * FPS)), value, 0.0, unreal.MovieSceneTimeUnit.DISPLAY_RATE, unreal.MovieSceneKeyInterpolation.AUTO)

    cut = sequence.add_track(unreal.MovieSceneCameraCutTrack).add_section()
    cut.set_range(first - FPS, last + FPS)
    cut.set_camera_binding_id(sequence.get_binding_id(camera))
    return first, last


def play_actor(sequence, actor, end):
    """Plays one of the cast from the scene's first frame: a moving mesh, or a head on its bones."""
    head = actor.get_component_by_class(unreal.SkeletalMeshComponent)
    if head:
        part, kind = head, unreal.MovieSceneSkeletalAnimationTrack
        name, asset = 'animation', head.get_editor_property('animation_data').get_editor_property('anim_to_play')
    else:
        part, kind = actor.get_component_by_class(unreal.GeometryCacheComponent), unreal.MovieSceneGeometryCacheTrack
        name, asset = 'geometry_cache_asset', part.get_editor_property('geometry_cache')
    section = sequence.add_possessable(part).add_track(kind).add_section()
    section.set_range(0, end)
    params = section.get_editor_property('params')
    if not asset:
        raise RuntimeError(f'{actor.get_actor_label()} has nothing to play')
    params.set_editor_property(name, asset)
    section.set_editor_property('params', params)


def play_scene(sequence, shot, first, last):
    """Runs what moves in a scene with a cast. The level says what follows the clock, by actor tags:

    clock           an animated cast, or the head of one of them, played from the scene's first frame
    cue:<name>      a light whose strength follows that cue of the shot
    faces-camera    a flat card, turned to where the shot is filmed from
    """
    collection = unreal.load_asset(CUES)
    ticks = sequence.get_tick_resolution()
    per_frame = round(ticks.numerator / ticks.denominator / FPS)
    track = sequence.add_track(unreal.MovieSceneMaterialParameterCollectionTrack)
    track.set_editor_property('mpc', collection)
    values = track.add_section()
    values.set_range(first - FPS, last + FPS)
    for name, line in shot['cues'].items():
        for k, value in enumerate(line):
            values.add_scalar_parameter_key(name, unreal.FrameNumber((first + k) * per_frame), value)

    eye = shot['keys'][0]['at']
    for actor in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors():
        tags = [str(t) for t in actor.tags]
        if 'faces-camera' in tags:
            here = actor.get_actor_location()
            to = unreal.MathLibrary.find_look_at_rotation(here, unreal.Vector(eye[0] * 100, -eye[1] * 100, here.z))
            actor.set_actor_rotation(unreal.Rotator(0, 0, to.yaw - 90), False)
        if 'clock' in tags:
            play_actor(sequence, actor, last + FPS)
        for tag in tags:
            if not tag.startswith('cue:'):
                continue
            light = actor.get_component_by_class(unreal.LightComponent)
            level = sequence.add_possessable(light).add_track(unreal.MovieSceneFloatTrack)
            level.set_property_name_and_path('Intensity', 'Intensity')
            section = level.add_section()
            section.set_range(first - FPS, last + FPS)
            channel, full = section.get_all_channels()[0], light.get_editor_property('intensity')
            for k, value in enumerate(shot['cues'][tag[4:]]):
                channel.add_key(unreal.FrameNumber(first + k), value * full, 0.0, unreal.MovieSceneTimeUnit.DISPLAY_RATE, unreal.MovieSceneKeyInterpolation.LINEAR)


def make_sequence(name, shot, mode):
    folder = '/Game/Bethlehem/Shots'
    path = f'{folder}/{name}'
    if unreal.EditorAssetLibrary.does_asset_exist(path):
        unreal.EditorAssetLibrary.delete_asset(path)
    sequence = unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, unreal.LevelSequence, unreal.LevelSequenceFactoryNew())
    sequence.set_display_rate(unreal.FrameRate(FPS, 1))
    first, last = camera_track(sequence, shot)
    if 'cues' in shot:
        play_scene(sequence, shot, first, last)
        # These shots follow each other on one clock, so each keeps its last frame. Only the end of the
        # clock is left out: there the cast starts again from its first frame.
        last = min(last + 1, shot['clock_frames'] - 1)
        first = max(first, 1)  # on the very first frame the heads do not sit in their head cloths yet
    still = first + round(shot.get('still_at_s', 0) * FPS)
    start, end = (first, last) if mode == 'video' else (still, still + 1)
    sequence.set_playback_start(start)
    sequence.set_playback_end(end)
    unreal.EditorAssetLibrary.save_loaded_asset(sequence)
    return path


def find_shot(name):
    for game, data in SCENES.items():
        layout = os.path.join(ROOT, 'build', 'unreal', data, 'shots.json')
        if not os.path.exists(layout):
            continue
        with open(layout) as f:
            shots = json.load(f)
        if name in shots:
            return game, shots[name]
    raise RuntimeError(f'No shot called {name}. Run the model builder of its scene first.')


def render(look, shot_name, mode):
    system = unreal.get_editor_subsystem(unreal.MoviePipelineQueueSubsystem)
    if system.is_rendering() or unreal.hbw_render:
        raise RuntimeError('Another render is still running. Wait for its RENDERED line.')
    game, shot = find_shot(shot_name)
    out = os.path.join(ROOT, 'build', 'unreal', 'renders', look.lower(), f'{shot_name}-{mode}')
    if os.path.isdir(out):
        shutil.rmtree(out)
    level = f'{game}/{look}'
    if not unreal.EditorAssetLibrary.does_asset_exist(level) or not unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level(level):
        raise RuntimeError(f'There is no level {level}. Run the model builder of its scene first, or pick a look it has.')
    sequence = make_sequence(f'{shot_name}_{mode}', shot, mode)

    queue = system.get_queue()
    for job in list(queue.get_jobs()):
        queue.delete_job(job)
    job = queue.allocate_new_job(unreal.MoviePipelineExecutorJob)
    job.map, job.sequence = unreal.SoftObjectPath(level), unreal.SoftObjectPath(sequence)
    config = job.get_configuration()
    config.find_or_add_setting_by_class(unreal.MoviePipelineDeferredPassBase)
    config.find_or_add_setting_by_class(unreal.MoviePipelineImageSequenceOutput_PNG)
    output = config.find_or_add_setting_by_class(unreal.MoviePipelineOutputSetting)
    output.output_directory = unreal.DirectoryPath(out)
    output.file_name_format = '{frame_number_rel}'
    output.output_resolution = unreal.IntPoint(*SIZES[mode])
    output.zero_pad_frame_numbers = 4
    smooth = config.find_or_add_setting_by_class(unreal.MoviePipelineAntiAliasingSetting)
    smooth.engine_warm_up_count, smooth.render_warm_up_count = 90, 300  # the land loads only while it is being drawn; with too few, far pieces and roads are missing
    # Ink lines are drawn last, so only averaging whole pictures smooths them.
    smooth.spatial_sample_count = {'still': 16, 'video': 6, 'draft': 4}[mode] if look != 'Realistic' else {'still': 8, 'video': 1, 'draft': 1}[mode]
    smooth.override_anti_aliasing = True
    smooth.anti_aliasing_method = unreal.AntiAliasingMethod.AAM_NONE if look != 'Realistic' else unreal.AntiAliasingMethod.AAM_TSR
    # People are not still, but the engine keeps their shadows for later frames, and old ones stay on a wall as stains.
    config.find_or_add_setting_by_class(unreal.MoviePipelineConsoleVariableSetting).add_or_update_console_variable('r.Shadow.Virtual.Cache', 0.0)

    def finished(executor, success):
        unreal.log(f'{"RENDERED" if success else "RENDER FAILED"} {out}')
        unreal.hbw_render = None

    executor = unreal.MoviePipelinePIEExecutor()
    executor.on_executor_finished_delegate.add_callable_unique(finished)
    unreal.hbw_render = (executor, finished)
    try:
        system.render_queue_with_executor_instance(executor)
    except Exception:
        unreal.hbw_render = None
        raise


if len(sys.argv) not in (3, 4) or sys.argv[1] not in ('Realistic', 'Storybook', 'Map') or (sys.argv[3:] or ['draft'])[0] not in SIZES:
    raise RuntimeError('Usage: render.py <Realistic|Storybook|Map> <shot> [still|video|draft]')
render(sys.argv[1], sys.argv[2], (sys.argv[3:] or ['draft'])[0])
