"""Tests for the birth scene: the yard cut into the hill, who walks in, and what stands there. Run them like test_models.py."""
import json
import os
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import birth  # noqa: E402
from cast import timeline  # noqa: E402
from cast.stage import Stage  # noqa: E402

GUEST = {'id': 'guest', 'from': [0, -8], 'at': [0, -2], 'facing_deg': 90}
HOST = {'id': 'host', 'at': [1, 1], 'facing_deg': 200}


def shot(name, seconds, **cues):
    view = {'at': [0, -9, 1.9], 'look_at': [0, 2, 1.7], 'lens_mm': 35}
    return {'id': name, 'seconds': seconds, 'key_frame_at': 1, 'camera': {'from': view, 'to': view}, 'cues': {'glory': [0, 0], 'host': [0, 0], 'awe': [0, 0], **cues}}


SCENE = {
    'staging': {'viewpoint': {'heading_deg': 234}},
    'cast': [{'depict': 'figures', 'members': [GUEST, HOST]}],
    'props': [{'kind': 'manger', 'placements': [{'at': [0.0, 0.4]}]}],
    'shots': [shot('before', 2), shot('comes', 6, arrival=[0, 1]), shot('after', 2, arrival=[1, 1])],
}


def moments():
    return [timeline.moment(SCENE, f) for f in range(300)]


class WalkTest(unittest.TestCase):
    def test_nobody_is_seen_before_he_comes(self):
        walk = timeline.Walk(GUEST)
        seen = [walk.seen(m) for m in moments()]
        self.assertEqual((any(seen[:60]), all(seen[60:])), (False, True))

    def test_he_walks_at_an_even_pace_and_stops_on_his_mark(self):
        walk = timeline.Walk(GUEST)
        at = np.array([walk.at(m) for m in moments()])
        speed = np.linalg.norm(np.diff(at[60:], axis=0), axis=1) * timeline.FPS
        self.assertLess(speed.max(), 1.5, 'nobody runs')
        self.assertGreaterEqual(speed.min(), 0)
        np.testing.assert_allclose(at[60], (0, -8), atol=0.05)
        np.testing.assert_allclose(at[-1], (0, -2))

    def test_his_steps_end_when_he_stands(self):
        walk = timeline.Walk(GUEST)
        paces = [walk.step(m)[1] for m in moments()[60:]]
        self.assertEqual((paces[30], paces[-1]), (1, 0))

    def test_he_faces_his_way_and_then_what_he_came_for(self):
        walk, all_ = timeline.Walk(GUEST), moments()
        self.assertAlmostEqual(walk.turned(all_[90]), 0)
        self.assertAlmostEqual(walk.turned(all_[-1]), 90)

    def test_who_has_no_way_to_go_is_always_there(self):
        walk = timeline.Walk(HOST)
        self.assertTrue(all(walk.seen(m) and walk.at(m) == (1, 1) and walk.step(m)[1] == 0 for m in moments()))


class HillTest(unittest.TestCase):
    def height(self, side, ahead):
        side, ahead = np.array([float(side)]), np.array([float(ahead)])
        return float(birth.carved(side, ahead, 0.36 * ahead)[0][0])

    def test_the_yard_is_level(self):
        self.assertEqual([self.height(0, a) for a in (-8, -4, 0)], [0, 0, 0])

    def test_the_floor_of_the_cave_is_level_with_the_yard(self):
        self.assertEqual([self.height(0, a) for a in (2, 5, 8)], [0, 0, 0])

    def test_the_ground_stays_under_the_rock_that_hides_its_edge(self):
        for side in (7, 8, 9):
            self.assertLessEqual(self.height(side, 6), birth.LEDGE_M)

    def test_far_off_nothing_changes(self):
        self.assertAlmostEqual(self.height(0, -40), 0.36 * -40)
        self.assertAlmostEqual(self.height(60, 10), 3.6)


class StageTest(unittest.TestCase):
    def test_people_turn_to_the_manger_when_there_is_no_light(self):
        with tempfile.TemporaryDirectory() as folder:
            with open(os.path.join(folder, 'scene.json'), 'w') as f:
                json.dump({'viewpoint_m': {'x': 62.0, 'y': 22.0}, 'scene': SCENE}, f)
            stage = Stage(folder)
        self.assertEqual(stage.focus(), (0.0, 0.4))
        self.assertEqual([m['id'] for m in stage.figures()], ['guest', 'host'])


if __name__ == '__main__':
    unittest.main()
