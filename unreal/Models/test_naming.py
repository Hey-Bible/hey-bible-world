"""Tests for the naming of John: who speaks when, the way of the tablet, and what is written on it. Run them like test_models.py."""
import math
import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import face_life  # noqa: E402
import moments  # noqa: E402
from cast import tablet, timeline  # noqa: E402
from cast.handover import Handover, Meeting  # noqa: E402
from cast.stage import Stage  # noqa: E402
from cast.story_face import grave, wide_open  # noqa: E402

FOLDER = os.path.join(moments.BUILD, 'naming')


class WordsTest(unittest.TestCase):
    """The board by itself, without a scene."""

    def setUp(self):
        self.words = tablet.Writing(0.26, 0.19)

    def test_the_words_are_those_of_luke_from_right_to_left(self):
        t = tablet
        self.assertEqual(t.WORDS, ((t.YOD, t.VAV, t.HET, t.NUN, t.LAST_NUN), (t.SHIN, t.MEM, t.VAV)))  # yohanan shemo
        firsts = [stroke[:, 0].mean() for stroke in t.letters(0.26, 0.19)]
        word = firsts[:1 + 1 + 2 + 1 + 1]
        self.assertEqual(word.index(max(word)), 0)
        self.assertEqual(word.index(min(word)), len(word) - 1)

    def test_they_fit_on_the_wax(self):
        for stroke in tablet.letters(0.26, 0.19):
            self.assertLess(np.abs(stroke[:, 0]).max(), 0.26 / 2 - 0.02)
            self.assertLess(np.abs(stroke[:, 1]).max(), 0.19 / 2 - 0.015)

    def at(self, writing):
        return timeline.Moment('', 0.0, 0.0, 0.0, 0.0, writing=writing)

    def test_the_words_appear_bit_by_bit_under_the_point_of_the_stick(self):
        self.assertFalse(any(self.words.written(self.at(0))))
        self.assertTrue(all(self.words.written(self.at(1))))
        before = 0
        for share in np.linspace(0, 1, 200):
            m = self.at(share)
            count = sum(self.words.written(m))
            self.assertGreaterEqual(count, before)
            x, y, up = self.words.point(m)
            if count > before and up == 0:
                p, q, *_ = self.words.bits[count - 1]
                self.assertLess(min(math.dist((x, y), q), math.dist((x, y), p)), 0.02)
            before = count

    def test_he_has_the_stick_in_his_hand_while_he_writes(self):
        for share in np.linspace(tablet.PICKS_UP, tablet.LAYS_DOWN, 30):
            self.assertAlmostEqual(self.words.in_hand(self.at(share)), 1.0, places=6)
        self.assertEqual(self.words.in_hand(self.at(0)), 0)
        self.assertEqual(self.words.in_hand(self.at(1)), 0)


class HandoverTest(unittest.TestCase):
    """The way of the board from her to him, without a scene."""

    def test_the_board_goes_to_him_as_fast_as_her_hands_do(self):
        figures = [{'id': 'kinswoman', 'pose': 'bringing-tablet', 'at': [1.0, 0.0], 'facing_deg': 270}, {'id': 'zechariah', 'pose': 'writing', 'at': [0.0, 0.0], 'facing_deg': 180}]
        board = tablet.Tablet(figures, (0, 0.37, 0.98, 16), (0, 0.37, 0.655, 24), (0, 0.42, 0.86, 76), 0.9)
        hers = (0.7, 0.05, 1.0, 20.0, 450.0)  # as her body carries it, a little beside the place that her walk gives
        for giving in np.linspace(0, 0.5, 26):
            m = timeline.Moment('', 0.0, 0.0, 0.0, 0.0, giving=giving)
            gone = math.dist(board.at(m, hers)[:3], hers[:3]) / math.dist(board.met[:3], hers[:3])
            self.assertAlmostEqual(gone, board.comes(m), places=6)


class CradleTest(unittest.TestCase):
    def test_a_child_who_is_cradled_stays_where_he_is_when_something_else_is_given(self):
        her = {'id': 'elizabeth', 'pose': 'cradling', 'at': [0.5, 5.0], 'facing_deg': 200}
        for kind in (Handover, Meeting):
            hold = kind([her], 0.3, 1.0)
            places = {hold.child(timeline.Moment('', 0.0, 0.0, 0.0, 0.0, giving=g)) for g in (0, 0.5, 1)}
            self.assertEqual(len(places), 1)


@unittest.skipUnless(os.path.exists(os.path.join(FOLDER, 'scene.json')), 'needs bun run unreal:scene nativity/naming')
class NamingTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stage = Stage('naming')
        cls.who = {m['id']: m for m in cls.stage.figures()}
        cls.first, total = timeline.starts(cls.stage.scene)
        cls.all = [timeline.moment(cls.stage.scene, k) for k in range(total)]
        cls.speaks = {who: np.array([bool(face_life.naming_feelings(who, m)[2]) for m in cls.all]) for who in cls.who if who != 'john'}
        cls.board = tablet.Tablet(cls.stage.figures(), (0, 0.37, 0.98, 16), (0, 0.37, 0.655, 24), (0, 0.42, 0.86, 76), 0.9)

    def during(self, shot):
        start = self.first[shot]
        return slice(start, start + next(timeline.frames_of(s) for s in self.stage.scene['shots'] if s['id'] == shot))

    def test_one_speaks_at_a_time(self):
        self.assertLessEqual(sum(loud.astype(int) for loud in self.speaks.values()).max(), 1)

    def test_each_speaks_where_luke_has_them_speak(self):
        says = {shot: {who for who, loud in self.speaks.items() if loud[self.during(shot)][20:].any()} for shot in self.first}
        self.assertEqual({shot: who for shot, who in says.items() if who}, {
            'after-his-father': {'kinsman'}, 'no-says-his-mother': {'elizabeth'}, 'his-mouth-is-opened': {'zechariah'}, 'what-will-this-child-be': {'neighbor'}})

    def test_zechariah_is_silent_until_he_has_written(self):
        begins = self.all[int(self.speaks['zechariah'].argmax())]
        self.assertEqual(begins.writing, 1)
        self.assertEqual(begins.amazed, 1)  # "they all marveled", and then "at once his mouth was opened"

    def test_nothing_jumps_between_two_shots(self):
        for cue in ('arrival', 'asking', 'telling', 'signing', 'pleading', 'joining', 'giving', 'writing', 'answer', 'amazed', 'praise', 'turning'):
            line = np.array([getattr(m, cue) for m in self.all])
            self.assertLess(np.abs(np.diff(line)).max(), 0.09, cue)

    def test_the_tablet_never_jumps(self):
        at = np.array([self.board.at(m) for m in self.all])
        self.assertLess(np.linalg.norm(np.diff(at[:, :3], axis=0), axis=1).max(), 0.06)
        turned = (np.diff(at[:, 4]) + 180) % 360 - 180
        self.assertLess(np.abs(turned).max(), 12)

    def test_somebody_always_holds_the_tablet_or_it_lies_on_his_knees(self):
        for m in self.all:
            hers, his = 1 - self.board.leaves(m), self.board.takes(m)
            self.assertGreater(max(hers, his), 0.99)

    def test_what_comes_through_the_tablet_stays_at_its_back(self):
        board = (0.24, 0.17, 0.01)
        at = np.array([(0.0, 0.0, 0.002), (0.0, 0.0, -0.005), (0.0, 0.0, -0.05), (0.13, 0.0, 0.002), (0.0, 0.0, 0.2)])
        out = tablet.behind(at, board)
        self.assertTrue((out[:2, 2] < -0.01).all(), 'a tip in front, and one inside')
        self.assertEqual(np.abs(out[2:] - at[2:]).max(), 0, 'behind it, beside it, and far in front')

    def test_he_reads_it_first_and_then_the_others_do(self):
        writes = self.all[self.first['they-marvel']]
        shown = self.all[self.first['his-mouth-is-opened']]
        facing = self.who['zechariah']['facing_deg']
        for m, out in ((writes, -1), (shown, 1)):
            normal = tablet.frame_of(self.board.at(m))[:, 2]
            ahead = np.array((math.sin(math.radians(facing)), math.cos(math.radians(facing)), 0))
            self.assertGreater(out * float(normal @ ahead), 0.3)
            self.assertGreater(tablet.frame_of(self.board.at(m))[2, 1], 0.3)  # the words stand upright

    def test_nobody_smiles_while_speaking_and_all_smile_at_the_end(self):
        for who, loud in self.speaks.items():
            self.assertTrue(all(grave('naming', who, m, 1.0) for m, says in zip(self.all, loud, strict=True) if says))
            self.assertFalse(grave('naming', who, self.all[-1], 0.0))
        self.assertTrue(wide_open('naming', 'zechariah', self.all[self.first['what-will-this-child-be'] - 1]))

    def test_who_brings_the_tablet_keeps_clear_of_his_seat(self):
        walk, (x, y) = timeline.Walk(self.who['kinswoman']), self.who['zechariah']['at']
        self.assertGreater(min(math.dist(walk.at(m), (x, y)) for m in self.all), 0.85)


if __name__ == '__main__':
    unittest.main()
