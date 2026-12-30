"""Tests for cutting faces with many corners. Run them like test_models.py."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cast.geometry import fans  # noqa: E402


class FansTest(unittest.TestCase):
    def test_small_faces_stay_as_they_are(self):
        self.assertEqual(fans([(0, 1, 2), (3, 4, 5, 6)]), [(0, 1, 2), (3, 4, 5, 6)])

    def test_a_face_with_many_corners_becomes_triangles_that_turn_the_same_way(self):
        self.assertEqual(fans([(9, 8, 7, 6, 5)]), [(9, 8, 7), (9, 7, 6), (9, 6, 5)])

    def test_the_corners_alone_decide_the_cut(self):
        ring = tuple(range(20))
        self.assertEqual(len(fans([ring])), 18)
        self.assertEqual(fans([ring]), fans([ring]))


if __name__ == '__main__':
    unittest.main()
