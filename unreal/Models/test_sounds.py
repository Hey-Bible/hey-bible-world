"""Tests for the sounds of the app: that loops close, that groups take turns, and that everything heard is made. Run them like test_models.py."""
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import moments  # noqa: E402
import sound_ear  # noqa: E402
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

    def test_a_turn_comes_and_goes_softly(self):
        turn = sounds.said(noise(5))
        self.assertEqual(len(turn), 5 * sounds.RATE)
        ends, middle = np.abs(np.concatenate([turn[:480], turn[-480:]])).max(), np.abs(turn).max()
        self.assertLess(ends, 0.05 * middle)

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
            self.assertIn(name, sounds.TURNS)

    def test_who_talks_with_women_only_sounds_like_women(self):
        def group(*models):
            return [{'model': model, 'at': [k, 0, 0]} for k, model in enumerate(models)]
        self.assertEqual([name for name, *_ in sounds.spoken(group('woman_talk', 'matron_listen'))], ['women'])
        self.assertEqual([name for name, *_ in sounds.spoken(group('man_talk', 'elder_listen'))], ['mixed'])
        self.assertEqual([name for name, *_ in sounds.spoken(group('man_talk', 'woman_listen'))], ['mixed'])

    def test_a_group_takes_turns(self):
        well = [{'model': model, 'at': [k * 0.5, 0, 0]} for k, model in enumerate(('woman_talk', 'woman_listen', 'youth_listen', 'woman_listen', 'matron_talk'))]
        self.assertEqual([(kind, x) for kind, x, *_ in sounds.spoken(well)], [('women', 1.0)])
        teacher = [{'model': f'{who}_{does}', 'at': [k * 0.5, 0, 0]} for k, (who, does) in enumerate([('elder', 'talk'), *[('man', 'listen')] * 4])]
        self.assertEqual([kind for kind, *_ in sounds.spoken(teacher)], ['mixed'])

    def test_turns_are_cut_where_it_is_quiet(self):
        talk = np.concatenate([np.concatenate([noise(3.8), np.zeros(sounds.RATE // 2)]) for _ in range(6)])
        turns = sounds.turns(talk, 4)
        self.assertEqual(len(turns), 4)
        for turn in turns:
            self.assertGreaterEqual(len(turn), sounds.TURN_S[0] * sounds.RATE)
            self.assertLess(len(turn), sounds.TURN_S[1] * sounds.RATE)
            self.assertLess(np.abs(turn[-480:]).max(), 0.01)
        with self.assertRaises(RuntimeError):
            sounds.turns(talk, 9)

    def test_an_answer_is_found_among_other_words(self):
        self.assertEqual(sound_ear.answer_in('Here: ```json\n{"eerie": 0}\n```'), {'eerie': 0})
        self.assertIsNone(sound_ear.answer_in('I cannot hear anything'))
        self.assertIsNone(sound_ear.answer_in('{"eerie": 0, "why": "cut o}'))

    def test_the_models_are_not_asked_about_silence(self):
        for said, loud in (('max_volume: -91.0 dB', -91), ('max_volume: -18.3 dB', -18.3)):
            with mock.patch.object(sound_ear.subprocess, 'run', return_value=mock.Mock(stderr=said)):
                self.assertEqual(sound_ear.loudest('a.wav'), loud)
        with mock.patch.object(sound_ear, 'loudest', return_value=-91), mock.patch.dict('os.environ', VENICE_API_KEY='key'), \
                mock.patch.object(sound_ear.sys, 'argv', ['', 'a.wav']), self.assertRaisesRegex(SystemExit, 'silent'):
            sound_ear.main()

    def test_one_bad_answer_does_not_lose_the_others(self):
        for wrong in (TimeoutError('late'), KeyError('choices')):
            with mock.patch.object(sound_ear, 'heard', side_effect=wrong):
                self.assertIn('failed', sound_ear.line('a.wav', 'ear', 'key'))
        with mock.patch.object(sound_ear, 'heard', return_value={'eerie': 3}):
            self.assertIn('eerie 3, natural ?', sound_ear.line('a.wav', 'ear', 'key'))

    def test_sounds_of_an_earlier_run_go_away(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(sounds, 'OUT', folder):
            os.mkdir(os.path.join(folder, 'raw'))
            for name in ('wind.wav', 'talk_man_1.wav', os.path.join('raw', 'wind-b.mp3')):
                open(os.path.join(folder, name), 'w').close()
            sounds.clear({'wind'})
            self.assertEqual(sorted(os.listdir(folder)), ['raw', 'wind.wav'])
            self.assertEqual(os.listdir(os.path.join(folder, 'raw')), ['wind-b.mp3'])

    def test_nobody_shouts_over_a_calmed_crowd(self):
        murmur = np.random.default_rng(1).normal(0, 0.05, 4 * sounds.RATE)
        loud = murmur.copy()
        loud[2 * sounds.RATE:int(2.5 * sounds.RATE)] *= 10
        calmed = sounds.calm(loud)
        usual = np.median(sounds.level(loud))
        self.assertLess(sounds.level(calmed).max(), 1.15 * sounds.OVER * usual)
        np.testing.assert_allclose(calmed[:sounds.RATE], murmur[:sounds.RATE])

    def test_a_shout_is_turned_down_wherever_its_take_is_used(self):
        def read(name):
            sound = np.random.default_rng(1).normal(0, 0.05, 30 * sounds.RATE)
            sound[10 * sounds.RATE:int(10.5 * sounds.RATE)] *= 10
            return sound
        with mock.patch.object(sounds, 'read', read), mock.patch.object(sounds, 'STEPS', {}):
            made = dict(sounds.files())

        def stands_out(name):
            # The softened ends of a turn are left out.
            parts = sounds.level(made[name])[20:-20]
            return parts.max() / np.median(parts)
        for name in ('temple', *[f'turn_mixed_{k + 1}' for k in range(sounds.TURNS_EACH)]):
            self.assertLess(stands_out(name), 1.3 * sounds.OVER, name)
        half = len(made['village']) // 2  # the first half is the crowd of the temple, the second another take
        parts = sounds.level(made['village'][:half])
        self.assertLess(parts.max() / np.median(parts), 1.3 * sounds.OVER)
        self.assertGreater(stands_out('wind'), 3)  # what nobody asked to calm stays as it is

    def test_every_scene_with_a_sound_is_there(self):
        with open(os.path.join(moments.OUT, 'moments.json')) as f:
            text = f.read()
        self.assertTrue(json.loads(text))
        for scene in {bed['scene'] for bed in sounds.BEDS if 'scene' in bed}:
            self.assertIn(scene, text)


if __name__ == '__main__':
    unittest.main()
