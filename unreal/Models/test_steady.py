"""Clothes hang calmly: the shaking of the simulation goes, and what the body does stays. Run with a Python that has numpy."""
import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cast.steady import eased, edges, in_patches, outward, steadied, unrest  # noqa: E402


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
