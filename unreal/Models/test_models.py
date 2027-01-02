"""Tests for the parts that need no Blender window. They need numpy, which Blender's own Python has:

    /Applications/Blender.app/Contents/Resources/*/python/bin/python3* unreal/Models/test_models.py
"""
import json
import os
import re
import struct
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import land  # noqa: E402
import shapes  # noqa: E402


def area(folder, spacing, height, samples=101, steps=128):
    """A square of land whose elevation is `height(east, north)`, written as `bun run unreal:area` does."""
    os.makedirs(folder)
    half = (samples - 1) * spacing / 2
    x, y = np.meshgrid(np.linspace(-half, half, samples), np.linspace(half, -half, samples))
    metres = np.broadcast_to(height(x, y), x.shape)
    (np.round((metres - 700) * steps) + 32768).astype('<u2').tofile(os.path.join(folder, 'heightmap.r16'))
    with open(os.path.join(folder, 'area.json'), 'w') as f:
        json.dump({'samples': samples, 'spacing_m': spacing, 'base_elevation_m': 700, 'steps_per_m': steps, 'file': 'heightmap.r16'}, f)


class LandTest(unittest.TestCase):
    def make(self, height):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        near, wide = os.path.join(root.name, 'near'), os.path.join(root.name, 'wide')
        area(near, 100, height)
        area(wide, 600, height, steps=32)
        return land.Land(near, wide)

    def test_east_and_north_point_the_right_way(self):
        ground = self.make(lambda x, y: 700 + 0.01 * x + 0.002 * y)
        self.assertAlmostEqual(float(ground.measured(1000, 0)), 10, places=1)
        self.assertAlmostEqual(float(ground.measured(0, 1000)), 2, places=1)
        self.assertAlmostEqual(float(ground.measured(20000, 0)), 200, places=1)  # from the wide map

    def test_staging_stays_far_below_the_error_of_the_heights(self):
        ground = self.make(lambda x, y: 700 + 0.2 * x)
        x, y = np.meshgrid(np.linspace(-1000, 1000, 200), np.linspace(-1000, 1000, 200))
        moved = np.abs(ground.staged(x, y)[0] - ground.measured(x, y))
        self.assertLess(moved.max(), 3.5)
        self.assertGreater(ground.staged(x, y)[1].max(), 0.9)  # there are terrace walls at all

    def test_the_earth_curves_away(self):
        ground = self.make(lambda x, y: 700 + 0 * x)
        self.assertAlmostEqual(float(ground.staged(28000, 0)[0]), -53.5, delta=0.5)


class ShapesTest(unittest.TestCase):
    def test_graded_axis_is_even_in_the_middle_and_reaches_the_edge(self):
        axis = shapes.graded_axis(10, 1, 1.5, 100)
        self.assertEqual((axis[0], axis[-1]), (-100, 100))
        self.assertTrue(np.all(np.diff(axis) > 0))
        self.assertTrue(np.allclose(np.diff(axis)[np.abs(axis[:-1] + 0.5) < 9], 1))

    def test_grid_faces_look_up(self):
        x, y = np.meshgrid([0, 1, 2], [1, 0])
        verts = np.stack([x, y, 0 * x], -1).reshape(-1, 3).astype(float)
        self.assertTrue(np.all(shapes.normals(verts, shapes.grid_faces(2, 3))[:, 2] > 0.99))

    def test_skirt_hangs_from_the_rim_and_faces_out(self):
        x, y = np.meshgrid(np.arange(4.0), np.arange(3.0, -1, -1))
        verts, faces = np.stack([x, y, 0 * x], -1).reshape(-1, 3), shapes.grid_faces(4, 4)
        hung, more, extra = shapes.with_skirt(5, verts, faces, verts.copy())
        self.assertEqual((len(hung), len(more)), (16 + 12, len(faces) + 2 * 12))
        np.testing.assert_array_equal(extra[16:], hung[16:] + [0, 0, 5])  # masks come from the edge above
        p = hung[more[len(faces):]]
        n, middle = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]), p.mean(1)
        self.assertTrue(np.all(np.sum(n[:, :2] * (middle[:, :2] - 1.5), 1) > 0))

    def test_glb_holds_the_mesh_with_y_up(self):
        verts = np.array([[0, 0, 0], [1, 0, 0], [0, 2, 3]], float)
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, 'a.glb')
            shapes.write_glb(path, 'a', [('M', verts, [[0, 1, 2]], verts)])
            with open(path, 'rb') as f:
                data = f.read()
        magic, version, size = struct.unpack('<4sII', data[:12])
        self.assertEqual((magic, version, size), (b'glTF', 2, len(data)))
        length = struct.unpack('<I', data[12:16])[0]
        doc = json.loads(data[20:20 + length])
        self.assertEqual(doc['accessors'][0]['max'], [1, 3, 0])
        self.assertEqual(doc['accessors'][0]['min'], [0, 0, -2])


class ShaderTest(unittest.TestCase):
    SCRIPTS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'Scripts')

    def read(self, *path):
        with open(os.path.join(self.SCRIPTS, *path)) as f:
            return f.read()

    def given(self):
        """Every realistic material of looks.py that has a name of its own: its shader, and the photographs it hands to it."""
        found = re.findall(r"real\('\w+', '(\w+)', \(([^)]*)\)", self.read('looks.py'))
        return {shader: set(re.findall(r'\w+', names)) for shader, names in found}

    def test_a_shader_uses_the_photographs_it_is_given_and_no_others(self):
        given = self.given()
        self.assertIn('real_earth', given)
        for shader, names in given.items():
            used = set(re.findall(r'(\w+)_(?:colour|normal|arm)Sampler', self.read('shaders', f'{shader}.hlsl')))
            self.assertLessEqual(used, names, shader)

    def test_the_floor_of_a_yard_or_a_house_is_never_one_plain_colour(self):
        self.assertEqual(self.given()['real_earth'], {'Trail', 'Sand'})
        for script in ('magi.py', 'annunciation.py', 'visitation.py', 'naming.py'):
            self.assertRegex(self.read(script), r'\bearth\(', script)
        self.assertNotIn("('Earth', (", self.read('magi.py'), 'a tint without a picture')


if __name__ == '__main__':
    unittest.main()
