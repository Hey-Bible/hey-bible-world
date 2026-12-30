"""Tests for the presentation in the temple: the child on his way from one pair of arms to the other, and who joins later. Run them like test_models.py."""
import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import presentation  # noqa: E402
import temple  # noqa: E402
from cast import timeline  # noqa: E402
from cast.handover import Handover, Meeting, lying  # noqa: E402

MARY = {'id': 'mary', 'pose': 'carrying-child', 'from': [-1, -1.5], 'at': [-0.5, 4.6], 'facing_deg': 125}
SIMEON = {'id': 'simeon', 'pose': 'taking-child', 'from': [2.7, 8.4], 'at': [0.5, 4.6], 'facing_deg': 235}
ANNA = {'id': 'anna', 'pose': 'giving-thanks', 'joins': True, 'from': [5.2, 6.4], 'at': [1.6, 5.0], 'facing_deg': 242}


def shot(name, seconds, **cues):
    return {'id': name, 'seconds': seconds, 'cues': {'glory': [0, 0], 'host': [0, 0], 'awe': [0, 0], 'arrival': [1, 1], **cues}}


SCENE = {'shots': [shot('come', 7, arrival=[0, 1]), shot('give', 6, giving=[0, 1]), shot('praise', 6, giving=[1, 1], praise=[0, 1]),
                   shot('anna', 9, giving=[1, 1], praise=[1, 0], joining=[0, 1], thanks=[0, 1])]}
ALL = [timeline.moment(SCENE, f) for f in range(28 * timeline.FPS)]
GIVE = range(7 * timeline.FPS, 13 * timeline.FPS)


class HandoverTest(unittest.TestCase):
    def setUp(self):
        self.hold = Handover([MARY, SIMEON], 0.3, 1.0)
        self.at = np.array([(c.x, c.y, c.up) for c in map(self.hold.child, ALL)])

    def test_mary_carries_him_in_and_simeon_has_him_at_the_end(self):
        first, last = ALL[0], ALL[-1]
        self.assertAlmostEqual(np.hypot(*(self.at[0][:2] - self.hold.giver.at(first))), 0.3)
        self.assertAlmostEqual(np.hypot(*(self.at[-1][:2] - self.hold.taker.at(last))), 0.3)

    def test_he_is_never_without_hands(self):
        for f in GIVE:
            m = ALL[f]
            over = self.hold.child(m).over
            if over > 0:
                self.assertGreater(self.hold.takes(m), 0.8, 'Simeon has his hands under him before he moves')
            if over < 1:
                self.assertLess(self.hold.gives(m), 0.2, 'Mary does not let go before he has arrived')

    def test_he_moves_gently(self):
        speed = np.linalg.norm(np.diff(self.at[GIVE.start:GIVE.stop], axis=0), axis=1) * timeline.FPS
        self.assertLess(speed.max(), 0.6)

    def test_both_can_reach_him_half_way(self):
        m = min((ALL[f] for f in GIVE), key=lambda m: abs(self.hold.child(m).over - 0.5))
        for walk in (self.hold.giver, self.hold.taker):
            right, ahead, _ = self.hold.seen_by(walk, m)
            self.assertLess(np.hypot(right, ahead), 0.55)

    def test_he_lies_with_his_crown_where_it_should_be(self):
        for crown in (0, 35, 125, 325):
            a = lying(crown)
            np.testing.assert_allclose((-np.cos(a), -np.sin(a)), (np.sin(np.radians(crown)), np.cos(np.radians(crown))), atol=1e-9)



class MeetingTest(unittest.TestCase):
    """The storybook hand-over: hands hold the child, and never each other."""

    def setUp(self):
        self.hold = Meeting([MARY, SIMEON], 0.29, 0.955)

    def on_stage(self, m, giver):
        """Where the two hands of one of them are on the stage."""
        walk = self.hold.giver if giver else self.hold.taker
        (x, y), a = walk.at(m), np.radians(walk.turned(m))
        return [np.array((x + r * np.cos(a) + f * np.sin(a), y - r * np.sin(a) + f * np.cos(a), up)) for (r, f, up), _ in self.hold.hands(m, giver).values()]

    def test_somebody_holds_him_all_the_time(self):
        for f in GIVE:
            m = ALL[f]
            child = self.hold.child(m)
            middle = np.array((child.x, child.y, child.up))
            held = [giver for giver, free in ((True, self.hold.gives(m)), (False, 1 - self.hold.takes(m)))
                    if free < 0.05 and max(np.linalg.norm(h - middle) for h in self.on_stage(m, giver)) < 0.27]
            self.assertTrue(held, f'nobody holds him at frame {f}')

    def test_for_a_moment_both_hold_him(self):
        both = [m for m in (ALL[f] for f in GIVE) if self.hold.gives(m) == 0 and self.hold.takes(m) == 1 and abs(self.hold.child(m).over - 0.5) < 0.01]
        self.assertGreater(len(both), 0.5 * timeline.FPS)
        for m in both:
            hers, his = self.on_stage(m, True), self.on_stage(m, False)
            self.assertGreater(min(np.linalg.norm(a - b) for a in hers for b in his), 0.09, 'a hand lies in another hand')

    def test_nobody_reaches_further_than_an_arm(self):
        for f in GIVE:
            for giver in (True, False):
                for (right, ahead, _), _ in self.hold.hands(ALL[f], giver).values():
                    self.assertLess(np.hypot(right, ahead), 0.61)

    def test_hands_and_child_move_gently(self):
        at = np.array([[*self.on_stage(ALL[f], True), *self.on_stage(ALL[f], False)] for f in GIVE])
        self.assertLess(np.linalg.norm(np.diff(at, axis=0), axis=2).max() * timeline.FPS, 0.9)


class JoinTest(unittest.TestCase):
    def setUp(self):
        self.walk = timeline.Walk(ANNA)

    def test_she_is_there_from_the_start_and_waits(self):
        for m in ALL[:19 * timeline.FPS]:
            self.assertTrue(self.walk.seen(m))
            np.testing.assert_allclose(self.walk.at(m), ANNA['from'])
            self.assertEqual(self.walk.step(m)[1], 0)

    def test_she_walks_as_slowly_as_the_old_do_and_starts_softly(self):
        at = np.array([self.walk.at(m) for m in ALL])
        speed = np.linalg.norm(np.diff(at, axis=0), axis=1) * timeline.FPS
        self.assertLess(speed.max(), 1.0)
        self.assertLess(np.abs(np.diff(speed)).max(), 0.06)
        np.testing.assert_allclose(at[-1], ANNA['at'])

    def test_she_lifts_her_hands_once_she_stands(self):
        for m in ALL:
            if m.thanks > 0:
                self.assertGreater(m.joining, 0.99)
        self.assertEqual(ALL[-1].thanks, 1)


class CourtTest(unittest.TestCase):
    def test_only_what_is_near_is_kept(self):
        self.assertEqual(presentation.near({'house': [[0, 10, 0], [9000, 0, 0]], 'palm': [[0, 9000, 0]]}, 0, 0), {'house': [[0, 10, 0]]})

    def test_the_stage_is_flat_paving(self):
        x, y = np.meshgrid(np.arange(4.0, 22.0), np.arange(32.0, 48.0))
        np.testing.assert_allclose(temple.heights(x, y, lambda a, b: 0 * a - 5), temple.CHEL)


if __name__ == '__main__':
    unittest.main()
