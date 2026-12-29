"""Tests for the shepherds' field: its clock, its stage and what stands on it. Run them like test_models.py."""
import json
import os
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shepherds  # noqa: E402
from cast import timeline  # noqa: E402
from cast.stage import Floor, Stage  # noqa: E402


def shot(name, seconds, glory=(0, 0), host=(0, 0), awe=(0, 0)):
    view = {'at': [0, -9, 1.9], 'look_at': [0, 2, 1.7], 'lens_mm': 35}
    return {'id': name, 'seconds': seconds, 'key_frame_at': 1, 'camera': {'from': view, 'to': view}, 'cues': {'glory': glory, 'host': host, 'awe': awe}}


SCENE = {
    'staging': {'viewpoint': {'heading_deg': 214}},
    'cast': [{'depict': 'figures', 'members': [{'id': 'a', 'at': [-2, 1]}]}, {'depict': 'light', 'at': [2.6, 1.2]}],
    'props': [{'kind': 'campfire', 'placements': [{'at': [-1.4, 0.4]}]}],
    'shots': [shot('dark', 1), shot('light-comes', 2, glory=(0, 1), awe=(0, 1)), shot('after', 1, glory=(1, 1), host=(0, 1), awe=(1, 1))],
}


def make_stage():
    with tempfile.TemporaryDirectory() as folder:
        with open(os.path.join(folder, 'scene.json'), 'w') as f:
            json.dump({'viewpoint_m': {'x': 524.0, 'y': 702.0}, 'scene': SCENE}, f)
        return Stage(folder)


class Flat:
    """Level ground, 689 m up."""

    def __init__(self):
        self.stage = make_stage()

    def height(self, x, y):
        return np.zeros(np.broadcast(x, y).shape) + 689.0

    def standing(self, right, ahead):
        return self.height(*self.stage.to_map(right, ahead))


class ClockTest(unittest.TestCase):
    def test_shots_follow_each_other(self):
        first, total = timeline.starts(SCENE)
        self.assertEqual((first, total), ({'dark': 0, 'light-comes': 30, 'after': 90}, 120))

    def test_a_cue_never_jumps_between_frames(self):
        glory = [timeline.moment(SCENE, f).glory for f in range(120)]
        self.assertEqual((glory[0], glory[30], glory[-1]), (0, 0, 1))
        self.assertLess(max(np.diff(glory)), 0.1)
        self.assertGreaterEqual(min(np.diff(glory)), 0)

    def test_it_holds_before_the_start_and_after_the_end(self):
        self.assertEqual(timeline.moment(SCENE, -5), timeline.moment(SCENE, 0))
        self.assertEqual(timeline.moment(SCENE, 500), timeline.moment(SCENE, 119))

    def test_turns_go_the_short_way(self):
        self.assertAlmostEqual(timeline.turn(170, -170, 0.5), 180)


class StageTest(unittest.TestCase):
    def test_there_and_back(self):
        stage = make_stage()
        np.testing.assert_allclose(stage.to_stage(*stage.to_map(3.0, -7.0)), (3.0, -7.0), atol=1e-9)

    def test_forward_is_the_heading(self):
        stage = make_stage()
        east, north = stage.to_map(0, 100)
        self.assertAlmostEqual(np.degrees(np.arctan2(east - stage.x0, north - stage.y0)) % 360, 214)

    def test_floor_is_exact_on_a_slope(self):
        line = np.arange(-4, 4.25, 0.5)
        x, y = np.meshgrid(line, line)
        with tempfile.TemporaryDirectory() as folder:
            np.savez(os.path.join(folder, 'floor.npz'), h=0.1 * x - 0.2 * y, gap=0.5, half=4.0)
            floor = Floor(folder)
        self.assertAlmostEqual(floor(1.3, -2.2), 0.13 + 0.44)


class LayoutTest(unittest.TestCase):
    def place(self, kind, at, size=1.0, village_deg=5.0):
        field = Flat()
        x, y = field.stage.to_map(*at)
        return len(shepherds.thinned(kind, np.array([[x, y, 689.0, 0, size]]), field, village_deg))

    def test_nothing_stands_among_the_actors(self):
        self.assertEqual(self.place('rock_0', (3, 5)), 0)
        self.assertEqual(self.place('rock_0', (30, 5)), 1)

    def test_no_tree_hides_the_village(self):
        self.assertEqual(self.place('olive_0', (0, 30)), 0)
        self.assertEqual(self.place('olive_0', (60, 30)), 1, 'off to the side it may stay')
        self.assertEqual(self.place('olive_0', (0, 300)), 1, 'far off it is lower than the village')
        self.assertEqual(self.place('house_0', (0, 30)), 1, 'only plants are taken away')

    def test_the_cameras_have_a_clear_view(self):
        self.assertEqual(self.place('shrub_0', (0, -25)), 0)

    def test_every_frame_of_a_shot_has_its_cues(self):
        with tempfile.TemporaryDirectory() as folder:
            flat = Flat()
            flat.stage.folder = folder
            shepherds.shots(flat)
            with open(os.path.join(folder, 'shots.json')) as f:
                shots = json.load(f)
        self.assertEqual(list(shots), ['dark', 'light_comes', 'after'])
        self.assertEqual([len(s['cues']['Glory']) for s in shots.values()], [30, 60, 30])
        self.assertEqual((shots['after']['start_frame'], shots['after']['clock_frames']), (90, 120))
        self.assertAlmostEqual(shots['dark']['keys'][0]['at'][2], 690.9)


if __name__ == '__main__':
    unittest.main()
