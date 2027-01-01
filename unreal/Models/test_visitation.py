"""Tests for Mary's visit to Elizabeth: who speaks when, where they stand, whether their hands meet, and the yard. Run them like test_models.py."""
import json
import math
import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import annunciation  # noqa: E402
import face_life  # noqa: E402
import moments  # noqa: E402
import visitation  # noqa: E402
from cast import timeline  # noqa: E402
from cast.stage import Stage  # noqa: E402
from cast.story_face import grave, wide_open  # noqa: E402

FOLDER = os.path.join(moments.BUILD, 'visitation')


@unittest.skipUnless(os.path.exists(os.path.join(FOLDER, 'scene.json')), 'needs bun run unreal:scene nativity/visitation')
class VisitTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stage = Stage('visitation')
        cls.who = {m['id']: m for m in cls.stage.figures()}
        cls.first, total = timeline.starts(cls.stage.scene)
        cls.all = [timeline.moment(cls.stage.scene, k) for k in range(total)]
        cls.speaks = {who: np.array([bool(face_life.visit_feelings(who, m)[2]) for m in cls.all]) for who in cls.who}

    def during(self, shot):
        start = self.first[shot]
        return slice(start, start + next(timeline.frames_of(s) for s in self.stage.scene['shots'] if s['id'] == shot))

    def test_one_speaks_at_a_time(self):
        self.assertFalse((self.speaks['mary'] & self.speaks['elizabeth']).any())

    def test_each_speaks_where_luke_has_them_speak(self):
        says = {shot: {who for who, loud in self.speaks.items() if loud[self.during(shot)][20:].any()} for shot in self.first}
        self.assertEqual(says, {'hill-country': set(), 'greeting': {'mary'}, 'she-goes-to-meet-her': set(), 'blessed-are-you': {'elizabeth'},
                                'my-soul-magnifies': {'mary'}, 'three-months': set()})

    def test_elizabeth_hears_the_greeting_before_she_turns_and_marvels(self):
        called = self.speaks['mary'].argmax()
        turns = next(k for k, m in enumerate(self.all) if m.turning > 0.1)
        marvels = next(k for k, m in enumerate(self.all) if m.amazed > 0.1)
        self.assertLess(called, turns)
        self.assertLess(turns, marvels)

    def test_nothing_jumps_between_two_shots(self):
        for cue in ('arrival', 'turning', 'amazed', 'joining', 'giving', 'telling', 'praise'):
            line = np.array([getattr(m, cue) for m in self.all])
            self.assertLess(np.abs(np.diff(line)).max(), 0.065, cue)

    def test_she_who_speaks_is_earnest_and_both_smile_at_the_end(self):
        for who in self.who:
            spoken = [m for m, loud in zip(self.all, self.speaks[who], strict=True) if loud]
            self.assertTrue(all(grave('visitation', who, m, 1.0) for m in spoken))
            self.assertFalse(grave('visitation', who, self.all[-1], 0.0))
            self.assertTrue(wide_open('visitation', who, self.all[-1]))

    def test_elizabeth_waits_turned_away_and_then_goes_to_her(self):
        walk, at = timeline.Walk(self.who['elizabeth']), self.who['elizabeth']['from']
        to_gate = timeline.bearing(at, visitation.GATE[:2])
        away = abs((walk.turned(self.all[0]) - to_gate + 180) % 360 - 180)
        self.assertGreater(away, 75)
        turned = walk.turned(self.all[self.first['she-goes-to-meet-her'] - 1])
        self.assertLess(abs((turned - timeline.bearing(at, self.who['mary']['at']) + 180) % 360 - 180), 15)
        self.assertEqual(walk.at(self.all[self.first['she-goes-to-meet-her']]), tuple(at))

    def test_they_stand_face_to_face_within_reach(self):
        mary, elizabeth = self.who['mary'], self.who['elizabeth']
        self.assertAlmostEqual(math.dist(mary['at'], elizabeth['at']), 0.776, delta=0.02)  # APART_M of both looks
        self.assertAlmostEqual(timeline.bearing(mary['at'], elizabeth['at']) % 360, mary['facing_deg'], delta=2)
        self.assertAlmostEqual(timeline.bearing(elizabeth['at'], mary['at']) % 360, elizabeth['facing_deg'], delta=2)

    def test_mary_hurries_up_the_path_and_through_the_gate(self):
        walk = timeline.Walk(self.who['mary'])
        way = np.array([walk.at(m) for m in self.all])
        left, front, right, back = visitation.GATE
        in_wall = way[(way[:, 0] > left) & (way[:, 0] < right)]
        self.assertGreater(len(in_wall), 0)
        self.assertTrue(((in_wall[:, 1] > front + 0.4) & (in_wall[:, 1] < back - 0.4)).all())
        pace = np.linalg.norm(np.diff(way, axis=0), axis=1).max() * timeline.FPS
        self.assertGreater(pace, 0.9)
        self.assertLess(pace, 1.5)


@unittest.skipUnless(os.path.exists(os.path.join(FOLDER, 'layout.json')), 'needs unreal/Models/visitation.py')
class TerraceTest(unittest.TestCase):
    def test_nothing_of_the_land_stands_in_the_yard(self):
        stage = Stage('visitation')
        with open(os.path.join(FOLDER, 'layout.json')) as f:
            items = json.load(f)['items']
        for kind, rows in items.items():
            right, ahead = stage.to_stage(*np.array(rows)[:, :2].T)
            for box in (visitation.YARD, visitation.PATH):
                found = annunciation.inside(right, ahead, box).sum()
                self.assertEqual(found, 1 if kind == 'terrace' and box is visitation.YARD else 0, kind)

    def test_everybody_stands_on_its_level_floor(self):
        floor = moments.Floor(FOLDER)
        for member in Stage('visitation').figures():
            for spot in (member['at'], member['from']):
                self.assertAlmostEqual(floor(*spot), 0.0, places=4)


if __name__ == '__main__':
    unittest.main()
