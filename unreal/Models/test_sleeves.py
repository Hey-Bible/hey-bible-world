"""Tests for telling sleeves from the rest of a garment. Run them like test_models.py."""
import math
import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cast.sleeves import along, in_sleeves, sunk_in  # noqa: E402

SIZE = 0.8  # the boy, as he stands before he is posed: his cuffs hang at the height of his belt
ELBOW, WRIST = (0.29, -0.02, 1.00), (0.40, -0.17, 0.89)
WAIST, HALF_WIDE, HALF_DEEP = 0.90, 0.165, 0.126
BOTH = [(ELBOW, WRIST), ((-ELBOW[0], *ELBOW[1:]), (-WRIST[0], *WRIST[1:]))]


class SleevesTest(unittest.TestCase):
    def test_a_sleeve_at_the_height_of_the_belt_is_a_sleeve(self):
        cuff = np.array([(0.33, -0.10, WAIST), (-0.33, -0.10, WAIST), (0.30, -0.08, 0.90)])
        self.assertTrue(in_sleeves(cuff, BOTH, SIZE).all())

    def test_the_cloth_around_the_waist_is_not(self):
        turn = np.linspace(0, math.tau, 60)
        waist = np.stack([HALF_WIDE * np.cos(turn), HALF_DEEP * np.sin(turn), np.full(60, WAIST)], -1)
        self.assertFalse(in_sleeves(waist, BOTH, SIZE).any())

    def test_along_measures_from_the_start_of_the_line(self):
        t, far = along(np.array([(0.5, 0.1, 0.0), (-1.0, 0.0, 0.0)]), (0, 0, 0), (1, 0, 0))
        np.testing.assert_allclose(t, [0.5, -1.0])
        np.testing.assert_allclose(far, [0.1, 1.0])

    def test_only_cloth_behind_or_too_close_has_sunk_in(self):
        gap = 0.016
        self.assertTrue(sunk_in(-0.05, 0.05, gap), 'behind the inner cloth')
        self.assertTrue(sunk_in(0.01, 0.01, gap), 'too close to it')
        self.assertFalse(sunk_in(0.05, 0.05, gap), 'well outside')
        self.assertFalse(sunk_in(0.002, 0.08, gap), 'well outside, beside the sharp edge of a fold')


if __name__ == '__main__':
    unittest.main()
