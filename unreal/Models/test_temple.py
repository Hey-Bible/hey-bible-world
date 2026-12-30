"""<Blender's own python3> unreal/Models/test_temple.py"""
import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import temple  # noqa: E402
from temple import AXIS, BODY_M, C, HALF  # noqa: E402


def hill(x, y):
    """Land that lies 20 m under the pavement in the east and just under it in the west."""
    return np.where(np.asarray(x, float) > 0, -20.0, -1.0) + 0 * np.asarray(y, float)


class TempleTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.built = temple.everything(hill)
        cls.room = temple.free_to_walk(cls.built)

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

    def test_the_royal_portico_has_four_rows_of_forty_columns(self):
        """Josephus counts 162. Where the other two stood he does not say, so they are not built."""
        columns = np.array(self.built.items['temple_column_royal'])
        self.assertEqual(np.unique(columns[:, 1], return_counts=True)[1].tolist(), [40] * 4)

    def test_no_pillar_stands_before_an_outer_gate(self):
        w, l = HALF
        gates = [(temple.NORTH_GATE, l + 0.2, 0, 2.5), (w + 0.2, AXIS, 1, 3.5), *((-w - 0.2, y, 1, 3.5) for y in temple.WEST_GATES)]
        for x, y, along, half in gates:
            for d in np.linspace(-half, half, 21):
                point = (x + d * (along == 0), y + d * (along == 1), 3.0)
                hit = [slot for slot, a, b in self.built.boxes if slot == 'Ashlar' and all(low < p < high for low, p, high in zip(a, point, b))]
                self.assertEqual(hit, [], point)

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

    def test_nobody_steps_off_the_side_of_an_outer_stair_where_it_is_high(self):
        x = np.arange(HALF[0] + 0.25, HALF[0] + 60, 0.25)
        for side in (-1, 1):
            on, off = (np.full(len(x), AXIS + side * d) for d in (4.25, 4.75))
            high = self.height(x, on) - self.height(x, off) > temple.DROP_M + temple.STEP
            self.assertGreater(high.sum(), 80)
            self.assertLess(self.room_at(x, np.full(len(x), AXIS + side * 4.5))[high].max(), 0)

    def test_nobody_is_shut_in_a_wall(self):
        """Where solids touch, the plain map of free room is hollow. The slope of this one leads out from everywhere."""
        shut = self.room < BODY_M - temple.FLOOR_GAP
        inner = self.room[1:-1, 1:-1]
        best = np.max([self.room[2:, 1:-1], self.room[:-2, 1:-1], self.room[1:-1, 2:], self.room[1:-1, :-2]], axis=0)
        self.assertGreater((best - inner)[shut[1:-1, 1:-1]].min(), 0)

    def test_no_two_surfaces_share_a_plane(self):
        """Else the picture flickers between them. Where a third box covers both, it does not matter."""
        slots = np.array([slot for slot, _, _ in self.built.boxes])
        low, high = (np.array([np.minimum(a, b) if k == 0 else np.maximum(a, b) for _, a, b in self.built.boxes]) for k in (0, 1))
        clashes = []
        for axis in range(3):
            flat = [k for k in range(3) if k != axis]
            for face, way in ((low, -1), (high, 1)):
                order = np.argsort(face[:, axis])
                at = face[order, axis]
                for place, i in enumerate(order):
                    others = order[place + 1:np.searchsorted(at, at[place] + 0.03, 'right')]
                    others = others[slots[others] != slots[i]]
                    a, b = np.maximum(low[others][:, flat], low[i, flat]), np.minimum(high[others][:, flat], high[i, flat])
                    for j, start, end in zip(others, a, b):
                        if (end - start).min() < 0.05:
                            continue
                        shares = np.stack(np.meshgrid([0.1, 0.5, 0.9], [0.1, 0.5, 0.9]), -1).reshape(-1, 2)
                        points = np.zeros((len(shares), 3))
                        points[:, flat] = start + (end - start) * shares
                        points[:, axis] = (max if way > 0 else min)(face[i, axis], face[j, axis]) + way * 0.01
                        covered = ((points[:, None] > low) & (points[:, None] < high)).all(-1).any(1)
                        if not covered.all():
                            clashes.append((slots[i], slots[j], 'xyz'[axis], way, points[~covered][0].round(2).tolist()))
        self.assertEqual(clashes, [])

    def test_the_visitor_arrives_in_the_open(self):
        self.assertGreater(self.room_at(*temple.ARRIVE), 1)
        self.assertAlmostEqual(float(self.height(*temple.ARRIVE)), 0)


if __name__ == '__main__':
    unittest.main()
