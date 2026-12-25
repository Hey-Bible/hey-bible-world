"""Tests for the parts of the renderer that do not need Blender.

Run with `python3 -m unittest discover -s blender/tests`, or as part of `npm test`.
"""

import json
import math
import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import styles  # noqa: E402
from hbw import geometry as g  # noqa: E402
from hbw import ground, layout, timeline  # noqa: E402
from styles import storybook_sticker as sticker  # noqa: E402

with open(os.path.join(HERE, "..", "..", "schema", "scene.schema.json"), encoding="utf-8") as file:
    SCHEMA = json.load(file)


def volume(mesh):
    """Signed volume: positive when the mesh is closed and its faces point outwards."""
    verts, faces = mesh
    total = 0.0
    for face in faces:
        for i in range(1, len(face) - 1):
            a, b, c = verts[face[0]], verts[face[i]], verts[face[i + 1]]
            total += a[0] * (b[1] * c[2] - b[2] * c[1]) + a[1] * (b[2] * c[0] - b[0] * c[2]) + a[2] * (b[0] * c[1] - b[1] * c[0])
    return total / 6


def open_edges(mesh):
    """Edges that do not belong to exactly two faces running opposite ways."""
    seen = {}
    for face in mesh[1]:
        for a, b in zip(face, face[1:] + face[:1]):
            seen[(a, b)] = seen.get((a, b), 0) + 1
    return [edge for edge, count in seen.items() if count != 1 or seen.get(edge[::-1]) != 1]


class Geometry(unittest.TestCase):
    def test_solids_are_closed_and_face_outwards(self):
        # The ink outline is an inside-out copy, so a solid with a hole or a flipped face would show.
        solids = {
            "lathe": g.lathe([(0.3, 0), (0.2, 0.5), (0.1, 1)], folds=7, fold_depth=0.06),
            "ellipsoid": g.ellipsoid((1, 2, 3), (0.2, 0.3, 0.4)),
            "puff": g.puff((0, 0, 0), (0.3, 0.4, 0.3)),
            "tube": g.tube([(0, 0, 0, 0.1), (0.2, 0, 0.5, 0.08), (0, 0.4, 0.9, 0.05)]),
            "upright tube": g.tube([(0, 0, 0, 0.1), (0, 0, 1, 0.1)]),
            "box": g.box((1, 2, 3)),
            "rock": g.rock(3),
            "beard": g.beard((0, 0, 0), (0.16, 0.16, 0.19)),
        }
        for name, mesh in solids.items():
            with self.subTest(name):
                self.assertEqual(open_edges(mesh), [])
                self.assertGreater(volume(mesh), 0)

    def test_ellipsoid_fills_its_radii(self):
        low, high = g.bounds(g.ellipsoid((1, 0, 0), (0.5, 0.25, 0.125), 64, 32))
        for got, want in zip((*low, *high), (0.5, -0.25, -0.125, 1.5, 0.25, 0.125)):
            self.assertAlmostEqual(got, want, places=2)

    def test_two_poses_of_a_sleeve_can_be_blended(self):
        a = g.tube([(0, 0, 0, 0.1), (0.1, 0, 0.5, 0.1), (0, 0.4, 0.9, 0.1)])
        b = g.tube([(0, 0, 0, 0.1), (0.4, 0, 0.1, 0.1), (0.4, 0.4, -0.2, 0.1)])
        self.assertEqual(len(a[0]), len(b[0]))
        self.assertEqual(a[1], b[1])

    def test_headcloth_rows_with_no_opening_leave_no_seam(self):
        verts, _ = g.arc_sheet([(0.1, 0.1, 0, 0.2, 0), (0.15, 0.15, 0, 0.1, 0), (0.15, 0.15, 0, 0, 40)], columns=8)
        # Closed rows share their first and last vertex: 8 + 8, and 9 for the open row.
        self.assertEqual(len(verts), 25)

    def test_flat_shapes_face_the_viewer(self):
        for mesh in (g.disc(1), g.flame(0.4, 0.6), g.column(1, 0.5, 20), g.sparkle(1), g.star_light(2, 4), g.cloud(3), g.sprig()[0], g.sprig()[1]):
            verts, faces = mesh
            outline = [verts[i] for i in faces[0]]
            area = sum(a[0] * b[2] - b[0] * a[2] for a, b in zip(outline, outline[1:] + outline[:1])) / 2
            self.assertGreater(area, 0)

    def test_sticker_edge_stays_inside_the_picture_and_outside_the_window(self):
        window, edge = g.cloud_outline(1.9, 1.0), g.cloud_outline(1.9, 1.0, grow=0.02)
        self.assertEqual(len(window), len(edge))
        self.assertLessEqual(max(abs(x) for x, _ in window), 0.95 + 1e-9)
        self.assertLessEqual(max(abs(z) for _, z in window), 0.5 + 1e-9)
        for (x0, z0), (x1, z1) in zip(window, edge):
            self.assertAlmostEqual(math.hypot(x1 - x0, z1 - z0), 0.02, places=6)

    def test_star_light_fills_its_size_and_curves_inwards(self):
        verts, _ = g.star_light(2, 4, center=1)
        self.assertAlmostEqual(max(x for x, _, _ in verts), 1)
        self.assertAlmostEqual(min(z for _, _, z in verts), -1)
        self.assertAlmostEqual(max(z for _, _, z in verts), 3)
        for x, _, z in verts:  # never outside the straight-sided diamond
            self.assertLessEqual(abs(x) + abs(z - 1) / 2, 1 + 1e-9)

    def test_clouds_stand_on_their_base(self):
        low, high = g.bounds(g.cloud(4, width=2))
        self.assertAlmostEqual(low[2], 0)
        self.assertLess(high[0] - low[0], 2.3)

    def test_foliage_has_a_normal_for_every_vertex_and_stays_near_its_crowns(self):
        crowns = [(0, 0, 2, 0.8), (0.7, 0, 2.2, 0.7)]
        (verts, faces), normals = g.foliage(crowns, 60, 0.2, 1)
        self.assertEqual(len(verts), len(normals))
        self.assertGreater(len(faces), 40)
        for v in verts:
            self.assertLess(min(math.dist(v, c[:3]) - c[3] for c in crowns), 0.3)
        for n in normals:
            self.assertAlmostEqual(math.hypot(*n), 1)

    def test_soft_normals_are_unit_and_point_outwards(self):
        wool = g.puff((0, 0, 0), (0.3, 0.4, 0.28), 30, 0.2, 3, 40, 24)
        normals = g.soft_normals(wool, (0, 0, 0), (0.3, 0.4, 0.28))
        self.assertEqual(len(normals), len(wool[0]))
        for p, n in zip(wool[0], normals):
            self.assertAlmostEqual(math.hypot(*n), 1)
            self.assertGreater(sum(a * b for a, b in zip(p, n)), 0)

    def test_left_and_right_hands_mirror_each_other(self):
        right, left = g.bounds(g.hand(1)), g.bounds(g.hand(-1))
        self.assertAlmostEqual(right[0][0], -left[1][0], places=3)
        self.assertLess(right[0][0], -right[1][0])  # the thumb of the +x hand points to the body

    def test_drawn_folds_lie_on_the_robe(self):
        profile = [(0.3, 0.0), (0.2, 1.0)]
        x, y, z = g.lathe_point(profile, math.pi / 2, 0.5, depth=0.8)
        self.assertAlmostEqual(x, 0)
        self.assertAlmostEqual(y, 0.25 * 0.8)
        self.assertEqual(z, 0.5)
        with self.assertRaises(ValueError):
            g.lathe_point(profile, 0, 1.5)

    def test_shapes_are_the_same_every_time(self):
        self.assertEqual(g.foliage([(0, 0, 0, 1)], 20, 0.2, 5), g.foliage([(0, 0, 0, 1)], 20, 0.2, 5))
        self.assertEqual(g.rock(4), g.rock(4))
        self.assertEqual(g.grass_tuft(2), g.grass_tuft(2))
        self.assertNotEqual(g.rock(4), g.rock(5))


def slope_patch():
    """11 x 11 cells of 50 m that rise 1 m for every cell east and 2 m for every cell north."""
    return {
        "width": 11, "height": 11, "cell_m": {"x": 50, "y": 50}, "origin": {"x": 5, "y": 5},
        "elevation_m": [100 + i + 2 * (10 - j) for j in range(11) for i in range(11)],
    }


class GroundTest(unittest.TestCase):
    def test_viewpoint_is_zero_and_slopes_follow_the_compass(self):
        north = ground.Ground(slope_patch(), 0, bumps=False)
        self.assertAlmostEqual(north(0, 0), 0)
        self.assertAlmostEqual(north(0, 50), 2)  # forward is north
        self.assertAlmostEqual(north(50, 0), 1)  # right is east
        west = ground.Ground(slope_patch(), 270, bumps=False)
        self.assertAlmostEqual(west(0, 50), -1)  # forward is west
        self.assertAlmostEqual(west(50, 0), 2)  # right is north

    def test_stage_and_map_directions_undo_each_other(self):
        land = ground.Ground(slope_patch(), 262)
        x, y = land.to_stage(*land.to_map(12, -7))
        self.assertAlmostEqual(x, 12)
        self.assertAlmostEqual(y, -7)
        # A place due west lies almost straight ahead when the stage faces 262 degrees.
        x, y = land.to_stage(-1000, 0)
        self.assertGreater(y, 980)
        self.assertAlmostEqual(timeline.bearing((0, 0), (x, y)), 8, places=6)

    def test_bumps_are_small_and_fade_out(self):
        flat = {**slope_patch(), "elevation_m": [100.0] * 121}
        land = ground.Ground(flat, 0)
        self.assertAlmostEqual(land(0, 0), 0)
        self.assertLess(max(abs(land(x * 0.7, x * 0.3)) for x in range(40)), 0.3)
        self.assertAlmostEqual(land(230, 0), land(0, 240))

    def test_rejects_a_patch_of_the_wrong_size(self):
        with self.assertRaises(ValueError):
            ground.Ground({**slope_patch(), "elevation_m": [1, 2]}, 0)

    def test_ground_mesh_faces_up(self):
        verts, faces = ground.polar_grid(ground.Ground(slope_patch(), 0), rings=6, spokes=12, outer=200)
        self.assertEqual(len(verts), 1 + 6 * 12)
        for face in faces:
            p = [verts[i] for i in face]
            area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(p, p[1:] + p[:1]))
            self.assertGreater(area, 0)
        self.assertAlmostEqual(max(math.hypot(v[0], v[1]) for v in verts), 200)


SCENE = {
    "render": {"fps": 10},
    "shots": [
        {"id": "one", "seconds": 2, "key_frame_at": 1, "shows": ["a"],
         "camera": {"from": {"at": [0, 0, 1], "look_at": [0, 5, 1], "lens_mm": 30}, "to": {"at": [2, 0, 1], "look_at": [0, 5, 1], "lens_mm": 50}},
         "cues": {"glory": [0, 1], "host": [0, 0], "awe": [0, 1]}},
        {"id": "two", "seconds": 1, "key_frame_at": 0.5, "shows": ["b"],
         "camera": {"from": {"at": [9, 0, 1], "look_at": [0, 5, 1], "lens_mm": 35}},
         "cues": {"glory": [1, 1], "host": [0, 1], "awe": [1, 1]}},
    ],
}


class Timeline(unittest.TestCase):
    def test_clip_has_every_frame_of_every_shot_in_order(self):
        frames = timeline.clip_frames(SCENE)
        self.assertEqual([f.number for f in frames], list(range(1, 31)))
        self.assertEqual([f.shot for f in frames], ["one"] * 20 + ["two"] * 10)
        self.assertAlmostEqual(frames[20].time, 2.0)

    def test_cameras_and_cues_start_and_end_where_the_spec_says(self):
        shot = SCENE["shots"][0]
        start, end = timeline.state(shot, 0, 0), timeline.state(shot, 2, 2)
        self.assertEqual((start.camera_at, start.lens_mm, start.glory, start.awe), ((0, 0, 1), 30, 0, 0))
        self.assertEqual((end.camera_at, end.lens_mm, end.glory, end.awe), ((2, 0, 1), 50, 1, 1))
        still = timeline.state(SCENE["shots"][1], 1, 3)
        self.assertEqual((still.camera_at, still.shows), ((9, 0, 1), ("b",)))

    def test_people_react_after_the_light_arrives(self):
        shot = SCENE["shots"][0]
        for i in range(21):
            f = timeline.state(shot, i / 10, 0)
            self.assertGreaterEqual(f.glory, f.awe)

    def test_key_frame_names_keep_their_place_when_one_shot_is_rendered(self):
        self.assertEqual([name for name, _ in timeline.key_frames(SCENE)], ["1-one.png", "2-two.png"])
        (name, state), = timeline.key_frames(SCENE, ["two"])
        self.assertEqual((name, state.time), ("2-two.png", 2.5))

    def test_turning_takes_the_short_way(self):
        self.assertAlmostEqual(timeline.turn(170, -170, 0.5), 180)
        self.assertAlmostEqual(timeline.turn(-60, 30, 1), 30)
        self.assertAlmostEqual(timeline.bearing((0, 0), (1, 0)), 90)


class Layout(unittest.TestCase):
    def test_scatter_is_repeatable_and_keeps_clear(self):
        points = layout.scatter(50, 10, [(0, 0, 3)], 1)
        self.assertEqual(points, layout.scatter(50, 10, [(0, 0, 3)], 1))
        self.assertEqual(len(points), 50)
        self.assertTrue(all(3 <= math.hypot(x, y) <= 10 for x, y in points))

    def test_counts(self):
        self.assertEqual(len(layout.village(16, 2)), 16)
        self.assertEqual(len(layout.host_lights(84, 6)), 84)
        self.assertTrue(all(height > 0 for _, height, _, _ in layout.host_lights(84, 6)))
        self.assertTrue(all(abs(x * x + y * y + z * z - 1) < 1e-9 for x, y, z, _, _ in layout.star_field(100, 9)))


class StyleTest(unittest.TestCase):
    def test_style_names(self):
        self.assertIs(styles.load("storybook-sticker"), sticker)
        for bad in ("../secret", "os.path", "Storybook"):
            with self.assertRaises(ValueError):
                styles.load(bad)

    def test_palette_holds_the_hey_bible_colours(self):
        for role, value in {"cream": "#ECE3D3", "sage": "#969675", "olive": "#686A58", "sky": "#B7CFD8", "wheat": "#D1B161",
                            "terracotta": "#AC6F52", "brown": "#574133", "skin": "#CE9164"}.items():
            self.assertEqual(sticker.PALETTE[role], value)

    def test_colour_conversion(self):
        self.assertEqual(sticker.hex_to_linear("#FFFFFF"), (1, 1, 1))
        self.assertAlmostEqual(sticker.hex_to_linear("#808080")[0], 0.2159, places=4)

    def test_actors_use_only_colour_roles_the_style_has_and_no_colours_of_their_own(self):
        with open(os.path.join(HERE, "..", "hbw", "actors.py"), encoding="utf-8") as file:
            text = file.read()
        self.assertIsNone(re.search(r"#[0-9A-Fa-f]{6}\b", text))
        roles = set(re.findall(r'\bs\("([a-z-]+)"\)|(?:surface|emissive|glow)\("([a-z-]+)"', text))
        roles = {a or b for a, b in roles}
        self.assertGreater(len(roles), 8)
        self.assertLessEqual(roles, set(sticker.PALETTE))

    def test_light_bands_get_brighter(self):
        for bands in (sticker.NIGHT_BANDS, sticker.DAY_BANDS):
            self.assertEqual(bands[0][0], 0)
            self.assertEqual([at for at, _ in bands], sorted(at for at, _ in bands))
            self.assertLess(bands[-1][0] * 1.06, sticker.BAND_RANGE)
            self.assertEqual([sum(c) for _, c in bands], sorted(sum(c) for _, c in bands))


class SchemaAgreement(unittest.TestCase):
    """The schema's lists of looks, poses and props must be the ones the renderer can draw."""

    def setUp(self):
        with open(os.path.join(HERE, "..", "hbw", "actors.py"), encoding="utf-8") as file:
            self.actors = file.read()
        with open(os.path.join(HERE, "..", "render_scene.py"), encoding="utf-8") as file:
            self.main = file.read()

    def test_looks_and_poses(self):
        member = SCHEMA["properties"]["cast"]["items"]["oneOf"][0]["properties"]["members"]["items"]["properties"]
        for field, table in (("look", "LOOKS"), ("pose", "POSES")):
            block = re.search(rf"^{table} = \{{\n(.*?)^\}}", self.actors, re.S | re.M).group(1)
            self.assertEqual(sorted(re.findall(r'^    "([a-z-]+)": \{', block, re.M)), sorted(member[field]["enum"]))

    def test_props(self):
        props = SCHEMA["properties"]["props"]["items"]["oneOf"]
        for kind in [*props[0]["properties"]["kind"]["enum"], props[1]["properties"]["kind"]["const"]]:
            self.assertIn(f'"{kind}"', self.main)


if __name__ == "__main__":
    unittest.main()
