"""Tests for cutting faces with many corners. Run them like test_models.py."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cast.geometry import fans, lathe  # noqa: E402


class FansTest(unittest.TestCase):
    def test_small_faces_stay_as_they_are(self):
        self.assertEqual(fans([(0, 1, 2), (3, 4, 5, 6)]), [(0, 1, 2), (3, 4, 5, 6)])

    def test_a_face_with_many_corners_becomes_triangles_that_turn_the_same_way(self):
        self.assertEqual(fans([(9, 8, 7, 6, 5)]), [(9, 8, 7), (9, 7, 6), (9, 6, 5)])

    def test_the_corners_alone_decide_the_cut(self):
        ring = tuple(range(20))
        self.assertEqual(len(fans([ring])), 18)
        self.assertEqual(fans([ring]), fans([ring]))

    def test_a_rippled_hem_is_closed_without_a_triangle_outside_it(self):
        for segments, folds, ripple in ((72, 9, 0.085), (48, 7, 0.05), (40, 7, 0.04)):  # the storybook robes
            verts, faces = lathe([(0.29, 0.1), (0.2, 0.9)], segments, 0.82, folds, ripple)

            def area(face):
                """Seen from below, so that a face that looks down counts as positive."""
                ring = [verts[i] for i in face]
                return sum(b[0] * a[1] - a[0] * b[1] for a, b in zip(ring, ring[1:] + ring[:1])) / 2

            caps = [area(f) for f in fans(faces) if all(verts[i][2] == 0.1 for i in f)]
            self.assertGreater(min(caps), 0)
            self.assertAlmostEqual(sum(caps), area(reversed(range(segments))))


if __name__ == '__main__':
    unittest.main()
