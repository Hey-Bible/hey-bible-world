"""Tests for Gabriel's visit to Mary: who speaks when, where they stand, and the yard. Run them like test_models.py."""
import json
import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import annunciation  # noqa: E402
import face_life  # noqa: E402
import moments  # noqa: E402
from cast import timeline  # noqa: E402
from cast.stage import Stage  # noqa: E402
from cast.story_face import grave, wide_open  # noqa: E402

FOLDER = os.path.join(moments.BUILD, 'annunciation')


@unittest.skipUnless(os.path.exists(os.path.join(FOLDER, 'scene.json')), 'needs bun run unreal:scene nativity/annunciation')
class MessageTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stage = Stage('annunciation')
        cls.who = {m['id']: m for m in cls.stage.figures()}
        cls.first, total = timeline.starts(cls.stage.scene)
        cls.all = [timeline.moment(cls.stage.scene, k) for k in range(total)]
        cls.speaks = {who: np.array([bool(face_life.message_feelings(who, m)[2]) for m in cls.all]) for who in cls.who}

    def during(self, shot):
        start = self.first[shot]
        return slice(start, start + next(timeline.frames_of(s) for s in self.stage.scene['shots'] if s['id'] == shot))

    def test_one_speaks_at_a_time(self):
        self.assertFalse((self.speaks['mary'] & self.speaks['gabriel']).any())

    def test_each_speaks_where_luke_has_them_speak(self):
        says = {shot: {who for who, loud in self.speaks.items() if loud[self.during(shot)][20:].any()} for shot in self.first}
        self.assertEqual(says, {'nazareth': set(), 'greeting': {'gabriel'}, 'do-not-be-afraid': {'gabriel'}, 'how-will-this-be': {'mary'},
                                'the-power-of-the-most-high': {'gabriel'}, 'let-it-be': {'mary'}})

    def test_nothing_jumps_between_two_shots(self):
        for cue in ('glory', 'arrival', 'turning', 'amazed', 'telling', 'asking', 'answer'):
            line = np.array([getattr(m, cue) for m in self.all])
            self.assertLess(np.abs(np.diff(line)).max(), 0.065, cue)

    def test_nobody_smiles_until_she_has_said_yes(self):
        for who in self.who:
            self.assertTrue(all(grave('annunciation', who, m, 0.0) for m in self.all if m.time < face_life.CONSENTED_S))
            self.assertFalse(grave('annunciation', who, self.all[-1], 0.0))

    def test_she_looks_up_from_her_wool(self):
        self.assertEqual(face_life.interest('annunciation', 'mary', self.all[0]), {'wool': 1})
        self.assertEqual(face_life.interest('annunciation', 'mary', self.all[-1]), {'gabriel': 1})
        self.assertFalse(wide_open('annunciation', 'mary', self.all[0]))
        self.assertTrue(wide_open('annunciation', 'mary', self.all[-1]))

    def test_gabriel_shines_brightest_when_he_speaks_of_the_spirit(self):
        glory = [m.glory for m in self.all]
        self.assertEqual(max(glory[:self.during('the-power-of-the-most-high').start]), 0.5)
        self.assertEqual(max(glory[self.during('the-power-of-the-most-high')]), 1.0)
        self.assertGreater(min(glory[self.during('let-it-be')]), 0.5)

    def test_gabriel_comes_through_the_gate(self):
        walk = timeline.Walk(self.who['gabriel'])
        self.assertFalse(any(walk.seen(m) for m in self.all[self.during('nazareth')]))
        way = np.array([walk.at(m) for m in self.all if walk.seen(m)])
        left, front, right, back = annunciation.GATE
        in_wall = way[(way[:, 0] > left) & (way[:, 0] < right)]
        self.assertGreater(len(in_wall), 0)
        self.assertTrue(((in_wall[:, 1] > front + 0.4) & (in_wall[:, 1] < back - 0.4)).all())
        self.assertLess(np.linalg.norm(np.diff(way, axis=0), axis=1).max() * timeline.FPS, 1.35)
        self.assertGreater(np.hypot(*(way[-1] - self.who['mary']['at'])), 1.8)


@unittest.skipUnless(os.path.exists(os.path.join(FOLDER, 'layout.json')), 'needs unreal/Models/annunciation.py')
class YardTest(unittest.TestCase):
    def test_nothing_of_the_land_stands_in_the_yard(self):
        stage = Stage('annunciation')
        with open(os.path.join(FOLDER, 'layout.json')) as f:
            items = json.load(f)['items']
        for kind, rows in items.items():
            right, ahead = stage.to_stage(*np.array(rows)[:, :2].T)
            found = annunciation.inside(right, ahead, annunciation.YARD).sum()
            self.assertEqual(found, 1 if kind == 'yard' else 0, kind)

    def test_everybody_stands_on_its_level_floor(self):
        floor = moments.Floor(FOLDER)
        for member in Stage('annunciation').figures():
            for spot in (member['at'], member.get('from', member['at'])):
                self.assertAlmostEqual(floor(*spot), 0.0, places=4)


if __name__ == '__main__':
    unittest.main()
