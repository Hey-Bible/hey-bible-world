"""Builds a scene from a job file and renders it. Run by Blender, through `npm run render`:

    blender --background --python render_scene.py -- --job job.json --out out --style storybook-sticker

The job holds the checked scene spec and the terrain around its viewpoint (see src/render/job.ts).
"""

import argparse
import json
import math
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True

import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

import styles  # noqa: E402
from hbw import actors, ground, timeline  # noqa: E402


def say(text):
    print(f"[scene] {text}", flush=True)


def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("--job", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--style", required=True)
    parser.add_argument("--scale", type=int, default=100)
    parser.add_argument("--shot", action="append", default=[])
    parser.add_argument("--key-frames", action="store_true")
    return parser.parse_args(sys.argv[sys.argv.index("--") + 1 :])


def build_land(kit):
    verts, faces = ground.polar_grid(kit.ground)
    land = kit.mesh("land", (verts, faces), kit.style.ground("meadow", "meadow-deep"), line=0)
    patch = land.data.attributes.new("patch", "FLOAT", "POINT")
    # Dry and green patches: small near the stage, broad on the hills.
    sizes = (5.0, 45.0, 300.0)
    values = []
    for x, y, _ in verts:
        step = min(max(math.log(max(math.hypot(x, y), 1) / 20) / math.log(12), 0), 1.999)
        near = int(step)
        mix = timeline.smoothstep((step - near) * 2 - 0.5)
        a, b = (0.7 * ground.noise(x / s + 7, y / s) + 0.3 * ground.noise(x / s * 2.7, y / s * 2.7 + 3) for s in sizes[near : near + 2])
        values.append(a + (b - a) * mix)
    patch.data.foreach_set("value", values)


def build(job, style_name, scale):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    spec = job["scene"]
    size = spec["render"]
    # Whole, even pixel counts, because H.264 needs them. manifest.ts does the same sum.
    scene.render.resolution_x = size["width"] * scale // 200 * 2
    scene.render.resolution_y = size["height"] * scale // 200 * 2
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    # Blender writes dates, times and the machine's name into PNGs unless told not to.
    for field in scene.render.bl_rna.properties.keys():
        if field.startswith("use_stamp"):
            setattr(scene.render, field, False)

    style = styles.load(style_name).Style(scene, spec["time_of_day"])
    land = ground.Ground(job["terrain"]["patch"], spec["staging"]["viewpoint"]["heading_deg"])
    kit = actors.Kit(scene, style, land)

    camera = kit.link(bpy.data.objects.new("camera", bpy.data.cameras.new("camera")))
    camera.data.sensor_width = 36
    camera.data.clip_start, camera.data.clip_end = 0.05, 20_000
    scene.camera = camera
    style.mount(camera, size["width"] / size["height"])

    build_land(kit)
    parts = [actors.Stars(kit, camera), actors.Clouds(kit, camera)] if spec["time_of_day"] == "night" else []
    light_at = next((tuple(c["at"]) for c in spec["cast"] if c["depict"] == "light"), (0.0, 0.0))
    # Grass keeps out from under the cast and out of the lens.
    clear = [(*end["at"][:2], 1.6) for shot in spec["shots"] for end in shot["camera"].values()]
    for cast in spec["cast"]:
        if cast["depict"] == "light":
            parts.append(actors.Light(kit, cast, camera))
            clear.append((*cast["at"], 0.6))
        else:
            for member in cast["members"]:
                parts.append(actors.Figure(kit, member, light_at))
                clear.append((*member["at"], 0.75))
    for prop in spec.get("props", []):
        kind = prop["kind"]
        if kind == "village":
            parts.append(actors.Village(kit, prop, job["places"][prop["id"]]))
            continue
        maker = {"sheep": lambda: actors.Flock(kit, prop, light_at), "campfire": lambda: actors.Campfire(kit, prop, camera),
                 "olive-tree": lambda: actors.Trees(kit, prop), "rock": lambda: actors.Rocks(kit, prop)}[kind]
        parts.append(maker())
        clear += [(*p["at"], 0.8) for p in prop["placements"]]
    parts.append(actors.Grass(kit, clear))

    def above(point):
        return Vector((point[0], point[1], land(point[0], point[1]) + point[2]))

    def show(frame):
        camera.location = above(frame.camera_at)
        camera.rotation_euler = (above(frame.look_at) - camera.location).to_track_quat("-Z", "Y").to_euler()
        camera.data.lens = frame.lens_mm
        for part in parts:
            part.update(frame)
        style.update(frame)

    return scene, show


def main():
    args = parse_args()
    started = time.time()
    with open(args.job, encoding="utf-8") as file:
        job = json.load(file)
    scene, show = build(job, args.style, args.scale)
    say(f"built in {time.time() - started:.1f} s")

    out = os.path.abspath(args.out)
    work = [(os.path.join("key-frames", name), state) for name, state in timeline.key_frames(job["scene"], args.shot)]
    if not args.key_frames:
        work += [(os.path.join("frames", f"{f.number:05d}.png"), f) for f in timeline.clip_frames(job["scene"], args.shot)]
    for i, (path, state) in enumerate(work, 1):
        show(state)
        scene.render.filepath = os.path.join(out, path)
        bpy.ops.render.render(write_still=True)
        if not os.path.exists(scene.render.filepath):
            raise RuntimeError(f"Blender did not write {path}")
        if i % 24 == 0 or i == len(work):
            say(f"{i}/{len(work)} frames, {time.time() - started:.0f} s")

    import gpu

    report = {
        "blender": bpy.app.version_string,
        "engine": scene.render.engine,
        "device": f"{gpu.platform.backend_type_get()} {gpu.platform.renderer_get()}",
        "frames": len(work),
        "seconds": round(time.time() - started, 1),
    }
    with open(os.path.join(out, "report.json"), "w", encoding="utf-8") as file:
        json.dump(report, file)


main()
