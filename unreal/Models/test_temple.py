"""<Blender's own python3> unreal/Models/test_temple.py"""
import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import temple  # noqa: E402
from temple import AXIS, C, HALF  # noqa: E402

BODY_M = 0.45  # as in HbwTraveller.cpp


def hill(x, y):
    """Land that lies 20 m under the pavement in the east and just under it in the west."""
    return np.where(np.asarray(x, float) > 0, -20.0, -1.0) + 0 * np.asarray(y, float)


class TempleTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.built = temple.everything(hill)
        cls.room = temple.free_room(cls.built.solids, cls.built.rounds)

    def room_at(self, x, y):
        i, j = (np.round((np.asarray(v, float) + temple.FLOOR_HALF) / temple.FLOOR_GAP).astype(int) for v in (y, x))
        return self.room[i, j]

    def height(self, x, y):
        return temple.heights(x, y, hill)

    def bounds(self, name):
        verts = np.concatenate([v for some in self.built.models[name].values() for v, _ in some])
        return verts.min(0), verts.max(0)

    def test_the_sizes_are_those_of_the_claims(self):
        self.assertAlmostEqual(2 * HALF[1], 457.2, delta=0.5)
        self.assertAlmostEqual(2 * HALF[0], 297.2, delta=0.5)
        self.assertAlmostEqual((temple.EAST - temple.WOMEN) / C, 135)
        self.assertAlmostEqual((temple.NICANOR - temple.WEST) / C, 187)
        low, high = self.bounds('temple_house')
        self.assertAlmostEqual((high[1] - low[1]) / C, 100, delta=4)  # with the cornice

    def test_the_royal_portico_has_162_columns_with_the_two_at_its_ends(self):
        self.assertAlmostEqual(4 * temple.ROYAL_ROW, 162, delta=2)

    def test_people_climb_from_the_outer_court_to_the_house(self):
        x = [(temple.EAST + 40), (temple.WOMEN + temple.EAST) / 2, temple.ISRAEL_X + 1, temple.ALTAR - 1, temple.HOUSE_FRONT]
        y = [AXIS, AXIS, AXIS, AXIS + 25, AXIS]
        steps = np.diff(self.height(x, y)) / temple.STEP
        np.testing.assert_allclose(steps, [12, 15, 5, 12], atol=1.5)

    def test_the_way_through_the_east_gates_is_open(self):
        x = np.arange(temple.ISRAEL_X + 1, HALF[0] + 20, 0.25)
        self.assertGreater(self.room_at(x, np.full(len(x), AXIS)).min(), BODY_M)

    def test_there_is_no_way_through_a_wall(self):
        x = np.arange(temple.EAST - 10, temple.EAST + 10, 0.25)
        self.assertLess(self.room_at(x, np.full(len(x), AXIS + 14)).min(), 0)
        x = np.arange(HALF[0] - 5, HALF[0] + 5, 0.25)
        self.assertLess(self.room_at(x, np.full(len(x), AXIS + 60)).min(), 0)

    def test_the_outer_stairs_lead_down_to_the_land(self):
        x = np.arange(HALF[0], HALF[0] + 60, 0.25)
        h = self.height(x, np.full(len(x), AXIS))
        self.assertAlmostEqual(h[0], 0, delta=0.2)
        self.assertAlmostEqual(h[-1], -20)
        self.assertLess(np.abs(np.diff(h)).max(), 0.25)

    def test_the_visitor_arrives_in_the_open(self):
        self.assertGreater(self.room_at(*temple.ARRIVE), 1)
        self.assertAlmostEqual(float(self.height(*temple.ARRIVE)), 0)


if __name__ == '__main__':
    unittest.main()
