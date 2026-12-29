"""Tests for the scenes in the app. Run them like test_models.py."""
import os
import struct
import sys
import tempfile
import types
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import moments  # noqa: E402

NONE = np.zeros((0, 3))


def flat(half=5.0, gap=0.25):
    count = round(2 * half / gap) + 1
    return types.SimpleNamespace(half=half, gap=gap, h=np.zeros((count, count)))


def shot(start, cues, frames=4):
    return {'start_frame': start, 'clock_frames': frames, 'cues': cues}


class MomentsTest(unittest.TestCase):
    def room_at(self, room, right, ahead):
        return room[round((ahead + 5) / moments.CELL_M), round((right + 5) / moments.CELL_M)]

    def test_the_shots_make_one_clock_in_their_order_in_time(self):
        cues, frames = moments.one_clock({'late': shot(2, {'Fire': [3, 4], 'Clock': [0, 0]}), 'early': shot(0, {'Fire': [1, 2], 'Clock': [0, 0]})})
        self.assertEqual((cues, frames), ({'Fire': [1, 2, 3, 4]}, 4))

    def test_a_clock_with_a_gap_is_an_error(self):
        with self.assertRaisesRegex(RuntimeError, 'Fire'):
            moments.one_clock({'only': shot(0, {'Fire': [1, 2]})})

    def test_dots_leave_no_hole_to_walk_through(self):
        points = moments.dots(np.array([[[0, 0, 0], [2, 0, 0], [0, 0, 2.0]]]), 0.1)
        grid = np.array([[x, 0, z] for x in np.linspace(0, 0.95, 20) for z in np.linspace(0, 0.95, 20)])
        nearest = np.linalg.norm(grid[:, None] - points[None], axis=2).min(axis=1)
        self.assertLess(nearest.max(), 0.1)

    def test_a_wall_stops_people_and_a_beam_overhead_or_straw_does_not(self):
        at = {'wall': [0, 0, 1.0], 'beam': [2, 0, 2.2], 'straw': [-2, 0, 0.1]}
        room = moments.free_room(flat(), np.array(list(at.values())), [])
        self.assertEqual(self.room_at(room, 0, 0), 0)
        self.assertAlmostEqual(self.room_at(room, 0.3, 0), 0.3)
        self.assertEqual(self.room_at(room, 2, 0), moments.FREE_M)
        self.assertEqual(self.room_at(room, -2, 0), moments.FREE_M)

    def test_nobody_walks_off_a_ledge(self):
        floor = flat()
        floor.h[:, floor.h.shape[1] // 2:] = 2.0
        room = moments.free_room(floor, NONE, [])
        self.assertEqual(self.room_at(room, -0.1, 1), 0)
        self.assertEqual(self.room_at(room, 3, 1), moments.FREE_M)

    def pushed(self, room, right, ahead):
        """Where the app moves a visitor who lands here, by the steps of FHbwGround::PushOutOfScene, in one second."""
        def read(x, y):
            c, r = (min(max((v + 5) / moments.CELL_M, 0), len(room) - 1.001) for v in (x, y))
            i, j = int(r), int(c)
            return (room[i, j] * (1 - c + j) + room[i, j + 1] * (c - j)) * (1 - r + i) + (room[i + 1, j] * (1 - c + j) + room[i + 1, j + 1] * (c - j)) * (r - i)
        gap = moments.CELL_M
        for _ in range(60 * 4):
            short = moments.BODY_M - read(right, ahead)
            slope = np.array([read(right + gap, ahead) - read(right - gap, ahead), read(right, ahead + gap) - read(right, ahead - gap)])
            if short <= 0 or not slope.any():
                break
            right, ahead = np.array([right, ahead]) + slope / np.linalg.norm(slope) * short
        return right, ahead, read(right, ahead)

    def test_nobody_is_shut_in_a_rock(self):
        line = np.arange(-2, 2.01, 0.05)
        shell = np.array([[*p, 1.0] for v in line for p in ((v, -2), (v, 2), (-2, v), (2, v))])
        hollow = moments.free_room(flat(), shell, [])
        self.assertEqual(self.room_at(hollow, 0.5, 0.9), moments.FREE_M)
        room = moments.lead_out(hollow, 5.0, (0, -4))
        for right, ahead in ((0.5, 0.9), (-1.2, 0.3), (1.7, -1.7), (0.1, -0.4)):
            x, y, free = self.pushed(room, right, ahead)
            self.assertGreater(max(abs(x), abs(y)), 2)
            self.assertGreaterEqual(free, moments.BODY_M - 0.01)
        self.assertEqual(self.room_at(room, 0, -4), moments.FREE_M)

    def test_a_room_with_a_door_stays_open(self):
        line = np.arange(-2, 2.01, 0.05)
        walls = np.array([[*p, 1.0] for v in line for p in ((v, -2), (v, 2), (-2, v), (2, v)) if p[1] != -2 or abs(v) > 0.4])
        hollow = moments.free_room(flat(), walls, [])
        room = moments.lead_out(hollow, 5.0, (0, -4))
        self.assertEqual(self.room_at(room, 0.5, 0.9), moments.FREE_M)
        np.testing.assert_array_equal(room[hollow > moments.BODY_M], hollow[hollow > moments.BODY_M])

    def test_people_who_come_later_and_the_baby_are_not_in_the_way(self):
        scene = {'cast': [{'members': [{'at': [1, 2]}, {'at': [3, 3], 'from': [9, 9]}, {'at': [0, 0], 'pose': 'in-manger'}]}],
                 'props': [{'kind': 'ox', 'placements': [{'at': [4, 4], 'scale': 0.5}]}, {'kind': 'straw', 'placements': [{'at': [0, 1]}]}]}
        self.assertEqual(moments.circles(scene), [(1, 2, 0.3), (4, 4, 0.4)])

    def test_the_floor_file_reads_the_way_the_app_reads_it(self):
        floor, room = flat(), np.full((101, 101), 0.6)
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, 'a.floor')
            moments.write_floor(path, floor, room)
            with open(path, 'rb') as f:
                raw = f.read()
        self.assertEqual(raw[:8], moments.MAGIC)
        self.assertEqual(struct.unpack_from('<idid', raw, 8), (41, 0.25, 101, moments.CELL_M))
        self.assertEqual(len(raw), 8 + 24 + 4 * (41 ** 2 + 101 ** 2))


if __name__ == '__main__':
    unittest.main()
