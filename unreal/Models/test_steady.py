"""Clothes hang calmly: the shaking of the simulation goes, and what the body does stays. Run with a Python that has numpy."""
import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cast.steady import eased, edges, even_rims, in_patches, outward, rims, steadied, unrest  # noqa: E402


def shaking(a):
    return np.linalg.norm(a[2:] - 2 * a[1:-1] + a[:-2], axis=2)


class Steady(unittest.TestCase):
    def setUp(self):
        chance, t = np.random.default_rng(3), np.arange(240) / 30
        self.bones = np.zeros((240, 50, 3))
        self.noise = chance.normal(0, 0.002, self.bones.shape)
        self.arm = 0.10 * np.sin(2 * np.pi * t)[:, None]  # an arm that swings once a second

    def test_cloth_on_somebody_who_stands_comes_to_rest(self):
        calm = steadied(self.bones + 0.02 + self.noise, self.bones)
        self.assertLess(shaking(calm).mean(), 0.03 * shaking(self.noise).mean())
        self.assertAlmostEqual(calm.mean(), 0.02, places=3)

    def test_a_sleeve_keeps_up_with_the_arm(self):
        self.bones[..., 1] = self.arm
        calm = steadied(self.bones + 0.02 + self.noise, self.bones)
        self.assertLess(np.abs(calm - self.bones - 0.02).max(), 0.004)

    def test_a_jump_of_one_frame_leaves_no_trace(self):
        cloth = self.bones.copy()
        cloth[100, 7] = 0.4
        self.assertEqual(np.abs(steadied(cloth, self.bones)).max(), 0)


def tube(around=24, rings=5):
    """An open sleeve out of squares: its points, and the corners and sizes of its faces."""
    turn = np.arange(around) * 2 * np.pi / around
    at = np.array([(0.1 * np.cos(t), 0.1 * np.sin(t), 0.02 * r) for r in range(rings) for t in turn])
    faces = [(r * around + k, r * around + (k + 1) % around, (r + 1) * around + (k + 1) % around, (r + 1) * around + k)
             for r in range(rings - 1) for k in range(around)]
    return at, np.array(faces).ravel(), np.full(len(faces), 4)


class Rims(unittest.TestCase):
    def setUp(self):
        self.at, self.loops, self.sizes = tube()

    def test_only_the_two_ends_of_a_sleeve_are_open(self):
        rim, left, right = rims(self.loops, self.sizes)
        self.assertEqual(rim.tolist(), [*range(24), *range(96, 120)])
        self.assertEqual({left[0], right[0]}, {1, 23})

    def test_a_torn_cuff_becomes_even_and_the_rest_stays(self):
        torn = self.at.copy()
        torn[:24:2, 2] -= 0.008
        out = even_rims(np.array([torn, torn]), self.loops, self.sizes)
        self.assertLess(np.ptp(out[1, :24, 2]), 0.0005)
        self.assertEqual(np.abs(out[:, 24:96] - torn[24:96]).max(), 0)
        self.assertGreater(np.hypot(*out[0, :24, :2].T).min(), 0.085)  # and it does not draw together


class Lifts(unittest.TestCase):
    def test_a_lift_comes_softly_and_reaches_what_was_asked(self):
        lift = np.zeros((120, 4, 3))
        lift[40:80, 2, 1] = 0.03
        soft = eased(lift)
        self.assertLess(shaking(soft).max(), 0.2 * shaking(lift).max())
        self.assertGreater(soft[40:80, 2, 1].min(), 0.028)
        self.assertEqual(np.abs(soft[:, [0, 1, 3]]).max(), 0)

    def test_lifts_that_point_to_and_fro_do_not_make_a_point_jump(self):
        lift = np.zeros((120, 1, 3))
        lift[::2, 0, 0], lift[1::2, 0, 0] = 0.05, -0.05
        self.assertLess(np.abs(eased(lift)[20:100]).max(), 0.01)

    def test_no_lift_at_all(self):
        self.assertEqual(np.abs(eased(np.zeros((10, 3, 3)))).max(), 0)

    def test_a_single_point_is_not_torn_out(self):
        side = 9
        faces = [(j * side + i, j * side + i + 1, (j + 1) * side + i + 1, (j + 1) * side + i) for j in range(side - 1) for i in range(side - 1)]
        pairs = edges(np.array(faces).ravel(), np.full(len(faces), 4))
        alone, patch = np.zeros((side * side, 3)), np.full((side * side, 3), 0.03)
        alone[40, 1] = 0.05
        self.assertLess(in_patches(alone, pairs).max(), 0.02)
        np.testing.assert_allclose(in_patches(patch, pairs), 0.03)

    def test_a_garment_faces_away_from_the_body_however_its_faces_are_wound(self):
        ring = [(np.cos(a), np.sin(a), z) for z in (0, 1) for a in np.arange(8) * np.pi / 4]
        faces = [(k, (k + 1) % 8, 8 + (k + 1) % 8, 8 + k) for k in range(8)]
        for order in (faces, [f[::-1] for f in faces]):
            out = outward(np.array(ring), np.array(order).ravel(), np.full(8, 4))
            np.testing.assert_allclose(out[:, :2], np.array(ring)[:, :2], atol=1e-6)

    def test_unrest_is_seen_on_who_stands_still_and_not_on_who_walks(self):
        calm = np.zeros((60, 20, 3))
        twitching = calm.copy()
        twitching[::7, :4, 0] = 0.01  # a few points jump, now and then
        walking = calm + np.arange(60)[:, None, None] * 0.02
        self.assertEqual(unrest(calm, calm), 0)
        self.assertGreater(unrest(twitching, calm), 0.0005)
        self.assertIsNone(unrest(walking, walking))

    def test_unrest_is_seen_when_a_whole_garment_shakes(self):
        still = np.zeros((60, 20, 3))
        shaken = still + np.random.default_rng(5).normal(0, 0.002, still.shape)
        self.assertGreater(unrest(shaken, still), 0.002)


if __name__ == '__main__':
    unittest.main()
