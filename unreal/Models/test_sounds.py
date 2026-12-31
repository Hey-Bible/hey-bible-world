"""Tests for the sounds of the app: that loops close, that speech is mixed up, and that everything heard is made. Run them like test_models.py."""
import json
import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import moments  # noqa: E402
import sounds  # noqa: E402

RNG = np.random.default_rng(1)


def noise(seconds):
    return RNG.normal(0, 0.1, int(seconds * sounds.RATE))


class SoundTest(unittest.TestCase):
    def test_a_loop_goes_round_without_a_click(self):
        t = np.arange(6 * sounds.RATE) / sounds.RATE
        whole = sounds.loop([np.sin(2 * np.pi * 110 * t)])
        self.assertEqual(len(whole), len(t) - int(sounds.FADE_S * sounds.RATE))
        self.assertLess(abs(whole[0] - whole[-1]), 2 * np.abs(np.diff(whole[sounds.RATE:2 * sounds.RATE])).max())

    def test_sounds_are_equally_loud(self):
        quiet, loud = sounds.even(noise(2) * 0.01), sounds.even(noise(2))
        self.assertAlmostEqual(np.sqrt((quiet ** 2).mean()), np.sqrt((loud ** 2).mean()), places=3)

    def test_mixed_up_speech_keeps_no_long_piece(self):
        speech = np.arange(20 * sounds.RATE) / (20 * sounds.RATE)  # every sample says where it was
        mixed = sounds.mixed_up(speech, np.random.default_rng(4))
        self.assertAlmostEqual(len(mixed), len(speech), delta=sounds.RATE)
        apart = np.abs(np.diff(mixed[::480]) - 480 / len(speech)) > 1e-4
        self.assertLess(np.diff(np.flatnonzero(apart)).max(), 0.21 * 100)

    def test_every_step_is_another_one(self):
        walk = noise(6) * 0.01
        for k in range(8):
            walk[int((0.4 + 0.6 * k) * sounds.RATE)] = 1.0 - 0.02 * k
        steps = sounds.footfalls(walk, 8)
        self.assertEqual({len(step) for step in steps}, {int(sounds.STEP_S * sounds.RATE)})
        with self.assertRaises(RuntimeError):
            sounds.footfalls(np.zeros(sounds.RATE), 8)

    def test_everything_heard_is_made(self):
        for name in [bed['sound'] for bed in sounds.BEDS]:
            self.assertIn(name, sounds.LOOPS)
        people = [{'model': f'{who}_talk', 'at': [k * 10, 0, 0]} for k, who in enumerate(('man', 'woman'))]
        for name, *_ in sounds.spoken(people):
            self.assertIn(f'talk_{name}', sounds.TALKS)
            self.assertIn(name, sounds.TURNS)

    def test_who_talks_with_women_only_sounds_like_women(self):
        def group(*models):
            return [{'model': model, 'at': [k, 0, 0]} for k, model in enumerate(models)]
        self.assertEqual([name for name, *_ in sounds.spoken(group('woman_talk', 'matron_listen'))], ['women'])
        self.assertEqual([name for name, *_ in sounds.spoken(group('man_talk', 'elder_listen'))], ['men'])
        self.assertEqual([name for name, *_ in sounds.spoken(group('man_talk', 'woman_listen'))], ['mixed'])

    def test_a_group_takes_turns(self):
        well = [{'model': model, 'at': [k * 0.5, 0, 0]} for k, model in enumerate(('woman_talk', 'woman_listen', 'youth_listen', 'woman_listen', 'matron_talk'))]
        self.assertEqual([(kind, x) for kind, x, *_ in sounds.spoken(well)], [('women', 1.0)])
        teacher = [{'model': f'{who}_{does}', 'at': [k * 0.5, 0, 0]} for k, (who, does) in enumerate([('elder', 'talk'), *[('man', 'listen')] * 4])]
        self.assertEqual([kind for kind, *_ in sounds.spoken(teacher)], ['one'])

    def test_turns_are_cut_where_it_is_quiet(self):
        talk = np.concatenate([np.concatenate([noise(2.8), np.zeros(sounds.RATE // 2)]) for _ in range(6)])
        turns = sounds.turns(talk, 4)
        self.assertEqual(len(turns), 4)
        for turn in turns:
            self.assertGreaterEqual(len(turn), sounds.TURN_S[0] * sounds.RATE)
            self.assertLess(len(turn), sounds.TURN_S[1] * sounds.RATE)
            self.assertLess(np.abs(turn[-480:]).max(), 0.01)
        with self.assertRaises(RuntimeError):
            sounds.turns(talk, 9)

    def test_every_scene_with_a_sound_is_there(self):
        with open(os.path.join(moments.OUT, 'moments.json')) as f:
            text = f.read()
        self.assertTrue(json.loads(text))
        for scene in {bed['scene'] for bed in sounds.BEDS if 'scene' in bed}:
            self.assertIn(scene, text)


if __name__ == '__main__':
    unittest.main()
