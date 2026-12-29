"""Tests for the ground of the app. Run them like test_models.py."""
import os
import struct
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import explore  # noqa: E402
import journey  # noqa: E402
from test_country import make  # noqa: E402

STOP = {'place': 'place.a', 'x': 40.0, 'y': -20.0, 'size_m': [90, 60]}
NONE = np.zeros((0, 3))
HOUSES = np.array([[40 + a, -20 + b, 3.0] for a in (-30, 0, 30) for b in (-20, 0, 20)])
ROAD = np.stack([np.full(401, 100.0), np.linspace(4000, -4000, 401)], 1)


class ExploreTest(unittest.TestCase):
    def test_people_wade_through_the_river(self):
        with tempfile.TemporaryDirectory() as folder:
            country = make(folder, lambda x, y: 50 + 0 * x)
            country.h[:] = 0  # a deep bed, and water at 50 m
            country.river_h = np.full(len(country.river), 50.0)
            ground = explore.walkable(country)
        self.assertAlmostEqual(ground.max(), 50 - explore.WADE_M)
        self.assertEqual(ground.min(), 0)

    def test_houses_and_walls_are_in_the_way_and_trees_are_not(self):
        solid = explore.blocks({'items': {'house_1': [[10, 20, 0, 0, 2.0]], 'wall': [[0, 0, 0, 90, 1]], 'olive_1': [[5, 5, 0, 0, 1]]}})
        self.assertEqual(len(solid), 5)
        np.testing.assert_allclose(solid[0], [10, 20, journey.HOUSE_RADIUS[1] * 0.85 * 2])
        np.testing.assert_allclose(solid[1:, 0], 0, atol=1e-9)  # a wall turned by 90 degrees runs north
        self.assertGreater(np.ptp(solid[1:, 1]), 8)

    def test_the_temple_has_no_gap_to_walk_through(self):
        solid = explore.blocks({'items': {'temple': [[0, 0, 0, 0, 1]]}})
        steps = np.hypot(*np.diff(solid[:, :2], axis=0).T)
        self.assertLess(steps.max(), 2 * solid[0, 2])

    def test_you_can_stand_on_the_temple_platform_but_not_in_its_buildings(self):
        layout = {'items': {'temple': [[1000, 2000, 740, 0, 1]]}}
        w, l = journey.TEMPLE_HALF
        np.testing.assert_allclose(explore.platforms(layout), [[1000 - w, 2000 - l, 1000 + w, 2000 + l, 740]])
        boxes = explore.buildings(layout)
        inside = lambda x, y: bool(((boxes[:, 0] < x) & (x < boxes[:, 2]) & (boxes[:, 1] < y) & (y < boxes[:, 3])).any())  # noqa: E731
        self.assertTrue(inside(1000, 2000))
        self.assertTrue(inside(1000 + w - 1, 2000))
        self.assertFalse(inside(1000 + 90, 2000))  # the open yard between the court and the wall
        self.assertEqual((boxes[:, :2].min(0).tolist(), boxes[:, 2:].max(0).tolist()), ([1000 - w, 2000 - l], [1000 + w, 2000 + l]))
        self.assertEqual(len(explore.platforms({'items': {}})) + len(explore.buildings({'items': {}})), 0)

    def arrive(self, solid=NONE, trees=NONE, height=lambda x, y: 0 * np.asarray(x, float), roads=(ROAD,)):
        at, to = explore.arrival(STOP, roads, solid, HOUSES, height, trees)
        return np.array(at), np.array(to)

    def test_you_arrive_on_the_road_outside_the_village(self):
        at, to = self.arrive()
        self.assertEqual(at[0], 100)
        self.assertGreater(np.hypot(*(at - [40, -20])), 80)
        np.testing.assert_allclose(to, [40, -20], atol=1)

    def test_you_never_arrive_inside_a_house(self):
        at, _ = self.arrive()
        solid = np.array([[*at, 8.0]])
        again, _ = self.arrive(solid=solid)
        self.assertTrue(explore.clear(*again, solid, 3.0))

    def test_without_a_road_you_arrive_anyway(self):
        at, _ = self.arrive(roads=())
        self.assertGreater(np.hypot(*(at - [40, -20])), 80)

    def test_you_do_not_arrive_behind_a_ridge(self):
        ridge = lambda x, y: np.where((np.asarray(y) > 60) & (np.asarray(y) < 70), 40.0, 0.0)  # noqa: E731
        at, _ = self.arrive(height=ridge)
        self.assertLess(at[1], 60)

    def test_a_tree_hides_what_is_behind_it(self):
        tops, flat = np.array([[0, 100.0, 3], [80, 100.0, 3]]), lambda x, y: 0 * np.asarray(x, float)
        view = explore.seen(np.zeros(2), tops, flat, np.array([[0, 20.0, 3.5]]))
        self.assertEqual(view.tolist(), [False, True])

    def test_the_file_starts_as_the_app_reads_it(self):
        with tempfile.TemporaryDirectory() as folder:
            country = make(folder, lambda x, y: 50 + 0 * x)
            path = os.path.join(folder, 'ground.bin')
            explore.write(path, country, country.h, [], NONE, np.zeros((1, 5)), np.zeros((5, 4)), [ROAD])
            with open(path, 'rb') as f:
                raw = f.read()
        self.assertEqual(raw[:8], explore.MAGIC)
        cols, rows, step, west, north = struct.unpack_from('<iiddd', raw, 8)
        self.assertEqual((cols, rows, step, west, north), (301, 301, 30, -4500, 4500))
        self.assertEqual(len(raw), 8 + 32 + 301 * 301 * 4 + 4 + 4 + (4 + 5 * 8) + (4 + 5 * 4 * 8) + 4 + 4 + 401 * 16)


if __name__ == '__main__':
    unittest.main()
