"""Tests for Jesus at twelve among the teachers: who speaks when, and who stands where. Run them like test_models.py."""
import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import crowd  # noqa: E402
import face_life  # noqa: E402
from cast import timeline  # noqa: E402
from cast.stage import Stage  # noqa: E402
from cast.story_face import wide_open  # noqa: E402

MIDDLE = (2641.0, 8169.7)


@unittest.skipUnless(os.path.exists(os.path.join(crowd.moments.BUILD, 'teachers', 'scene.json')), 'needs bun run unreal:scene childhood/teachers')
class TeachersTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stage = Stage('teachers')
        cls.who = {m['id']: m for m in cls.stage.figures()}
        cls.all = [timeline.moment(cls.stage.scene, k) for k in range(timeline.starts(cls.stage.scene)[1])]
        cls.speaks = {who: np.array([bool(face_life.ring_feelings(who, m)[2]) for m in cls.all]) for who in cls.who}

    def test_only_those_speak_whom_the_text_lets_speak_and_one_at_a_time(self):
        self.assertEqual({who for who, loud in self.speaks.items() if loud.any()}, {'jesus', 'mary', 'teacher-old'})
        self.assertLessEqual(sum(loud.astype(int) for loud in self.speaks.values()).max(), 1)

    def test_he_asks_then_she_speaks_and_then_he_answers(self):
        his, hers = np.flatnonzero(self.speaks['jesus']), np.flatnonzero(self.speaks['mary'])
        self.assertLess(his[0], hers[0])
        self.assertGreater(his[-1], hers[-1])
        self.assertFalse(((his > hers[0]) & (his < hers[-1])).any())

    def test_nothing_jumps_between_two_shots(self):
        for cue in ('asking', 'amazed', 'turning', 'pleading', 'answer', 'joining'):
            line = np.array([getattr(m, cue) for m in self.all])
            self.assertLess(np.abs(np.diff(line)).max(), 0.06, cue)

    def test_his_parents_walk_free_of_everybody(self):
        others = [m['at'] for who, m in self.who.items() if who not in ('mary', 'joseph')] + [(right, ahead) for _, right, ahead, *_ in crowd.HEARERS]
        for who in ('mary', 'joseph'):
            way = np.array([timeline.Walk(self.who[who]).at(m) for m in self.all])
            for spot in others:
                self.assertGreater(np.linalg.norm(way - spot, axis=1).min(), 0.85, (who, spot))
            self.assertLess(np.linalg.norm(np.diff(way, axis=0), axis=1).max() * timeline.FPS, 1.35)

    def test_everybody_around_the_ring_looks_at_him(self):
        found = crowd.around(self.stage, MIDDLE)
        self.assertEqual(len(found), len(crowd.HEARERS))
        x, y = np.array(self.stage.to_map(*self.who['jesus']['at'])) - MIDDLE
        for _, px, py, looks, robe, wrap in found:
            self.assertFalse({robe, wrap} & {'blue', 'pale'}, 'a visitor takes them for Mary')
            ahead = np.array([np.sin(np.radians(looks)), np.cos(np.radians(looks))])
            self.assertGreater(ahead @ (np.array([x - px, y - py]) / np.hypot(x - px, y - py)), 0.999)
            self.assertLess(np.hypot(px - crowd.RING[0], py - crowd.RING[1]), 7)

    def test_they_turn_to_him_to_her_and_to_him_again(self):
        his, hers, answer = crowd.spoken(self.stage, MIDDLE)
        self.assertEqual(his['at'], answer['at'])
        self.assertNotEqual(his['at'], hers['at'])
        self.assertLess(his['to'], hers['from'])
        self.assertLessEqual(hers['to'], answer['from'] + 1)

    def test_eyes_open_as_they_marvel(self):
        self.assertFalse(wide_open('teachers', 'teacher-old', self.all[0]))
        self.assertTrue(wide_open('teachers', 'teacher-old', self.all[-1]))
        self.assertTrue(all(wide_open('teachers', 'jesus', m) for m in self.all))


if __name__ == '__main__':
    unittest.main()
