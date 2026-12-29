"""Tests for the visit of the wise men: the way through the door, the kneeling, the floor and the room. Run them like test_models.py."""
import json
import os
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import birth  # noqa: E402
import magi  # noqa: E402
import stable  # noqa: E402
from build import box, linings, plastered  # noqa: E402
from cast import timeline  # noqa: E402
from cast.stage import Stage  # noqa: E402

DOOR = [0.0, 5.0]
GUEST = {'id': 'guest', 'pose': 'bringing-gift', 'from': [4, 5], 'via': DOOR, 'at': [0, 8], 'facing_deg': 270}
CHILD = {'id': 'child', 'pose': 'on-lap', 'at': [-1, 8], 'facing_deg': 90}


def shot(name, seconds, **cues):
    return {'id': name, 'seconds': seconds, 'cues': {'glory': [0, 0], 'host': [0, 0], 'awe': [0, 0], **cues}}


SCENE = {
    'staging': {'viewpoint': {'heading_deg': 234}},
    'cast': [{'depict': 'figures', 'members': [GUEST, CHILD]}],
    'props': [],
    'shots': [shot('outside', 5, arrival=[0, 0.5]), shot('inside', 5, arrival=[0.5, 1]), shot('kneel', 5, arrival=[1, 1], worship=[0, 1]), shot('after', 2, arrival=[1, 1], worship=[1, 1])],
}


def moments():
    return [timeline.moment(SCENE, f) for f in range(510)]


class WayTest(unittest.TestCase):
    def setUp(self):
        self.walk = timeline.Walk(GUEST)
        self.at = np.array([self.walk.at(m) for m in moments()])

    def test_he_goes_through_the_door(self):
        self.assertLess(np.linalg.norm(self.at - DOOR, axis=1).min(), 0.03)
        np.testing.assert_allclose(self.at[0], GUEST['from'])
        np.testing.assert_allclose(self.at[-1], GUEST['at'])

    def test_he_does_not_stop_between_two_shots(self):
        speed = np.linalg.norm(np.diff(self.at, axis=0), axis=1) * timeline.FPS
        self.assertGreater(speed[:240].min(), 0.4)
        self.assertLess(speed.max(), 1.5, 'nobody runs')

    def test_he_turns_at_the_door_without_a_jump(self):
        turned = np.array([self.walk.turned(m) for m in moments()])
        self.assertLess(np.abs(np.diff(turned)).max(), 8)
        self.assertAlmostEqual(turned[0] % 360, 270)
        self.assertAlmostEqual(turned[-1] % 360, 270)


class KneelTest(unittest.TestCase):
    def test_nobody_kneels_before_the_shot_that_says_so(self):
        self.assertEqual({timeline.kneeling(m, 0.0) for m in moments()[:300]}, {0.0})

    def test_all_are_down_at_the_end_and_the_first_goes_first(self):
        last, middle = moments()[-1], moments()[360]
        self.assertEqual([timeline.kneeling(last, late) for late in (0.0, 0.18, 0.30)], [1, 1, 1])
        down = [timeline.kneeling(middle, late) for late in (0.0, 0.18, 0.30)]
        self.assertEqual(down, sorted(down, reverse=True))


class StageTest(unittest.TestCase):
    def test_people_turn_to_the_child(self):
        with tempfile.TemporaryDirectory() as folder:
            with open(os.path.join(folder, 'scene.json'), 'w') as f:
                json.dump({'viewpoint_m': {'x': 62.0, 'y': 22.0}, 'scene': SCENE}, f)
            self.assertEqual(Stage(folder).focus(), (-1, 8))


class Flat(magi.Terrace):
    """The terrace on level ground, without the land around it."""

    def __init__(self):
        self.stage = self

    def to_map(self, right, ahead):
        return right, ahead

    def height(self, x, y):
        return np.full(np.shape(x), 700.0)


class PlaceTest(unittest.TestCase):
    def test_people_stand_on_the_floor_of_the_house_and_on_the_ground_of_the_yard(self):
        door, room, yard = (float(Flat().standing(*at)) for at in ((0.0, 5.0), (-2.0, 8.0), (0.0, -9.0)))
        self.assertEqual((door, room, yard), (700 + magi.FLOOR_M, 700 + magi.FLOOR_M, 700))

    def test_a_house_that_was_moved_in_the_plan_is_refused(self):
        magi.check_house([{'at': [0, 0]}])
        for moved in ([{'at': [1, 0]}], [{'at': [0, 0], 'facing_deg': 90}], [{'at': [0, 0]}, {'at': [9, 0]}]):
            with self.assertRaises(SystemExit):
                magi.check_house(moved)

    def test_the_lamps_stand_in_the_walls_of_the_room(self):
        left, front, right, back = magi.ROOM
        for x, y, _, (dx, dy) in magi.NICHES:
            self.assertIn((x, dx) if dx else (y, dy), [(left, -1), (right, 1), (front, -1), (back, 1)])

    def test_a_house_with_a_room_has_plaster_and_a_floor_of_earth(self):
        room, floor = box(-1, -1, 0, 1, 1, 2), box(-1, -1, -1, 1, 1, 0)
        verts, faces = np.concatenate([floor[0], floor[0] + [5, 0, 0], room[0]]), np.concatenate([floor[1], floor[1] + 8, room[1] + 16])
        slots = linings(verts, faces, [room])
        self.assertTrue(all(slots['Earth'][k] for k in (2, 3)), 'the top of the floor')
        self.assertTrue(slots['Stone'][12:24].all(), 'the block outside')
        self.assertTrue(slots['Plaster'][24 + 4:].all(), 'the walls')
        self.assertTrue((sum(s.astype(int) for s in slots.values()) == 1).all(), 'each triangle is one thing')

    def test_no_niche_breaks_through_into_a_window(self):
        for x, _, _, way in magi.NICHES:
            if way != (0, -1):
                continue
            for right, _, _ in stable.HOUSE['lit']:
                self.assertGreater(abs(x - birth.HOUSE_AT[0] - right), 0.18 + 0.30)

    def test_the_walls_are_laid_flat_and_a_niche_stays(self):
        rng = np.random.default_rng(1)
        wall = np.stack([1 + rng.uniform(-0.1, 0.1, 200), rng.uniform(-0.8, 0.8, 200), rng.uniform(0.2, 1.8, 200)], -1)
        niche, window = [1.25, 0.0, 1.0], [1.1, 0.0, 1.0]  # the window is cut into the other side of the wall
        verts, n = np.concatenate([wall, [niche, window]]), np.array([[-1.0, 0, 0]] * 201 + [[1.0, 0, 0]])
        done, facing = plastered(verts, n, box(-1, -1, 0, 1, 1, 2)[0])
        self.assertLess(np.abs(done[:200, 0] - 1).max(), 0.03)
        np.testing.assert_allclose(done[:200, 1:], wall[:, 1:])
        np.testing.assert_allclose(done[200:], [niche, window])
        np.testing.assert_array_equal(facing, [[-1, 0, 0]] * 200 + [[0, 0, 0]] * 2)


if __name__ == '__main__':
    unittest.main()
