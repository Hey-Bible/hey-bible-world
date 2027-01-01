"""Tests for the faces that move: the rig of the standard face, blinks, gaze and speech. Run them like test_models.py."""
import contextlib
import io
import os
import struct
import sys
import types
import unittest
from unittest import mock

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import face_life as life  # noqa: E402
import face_rig as rig  # noqa: E402
from cast import real_face, story_face  # noqa: E402
from cast.timeline import Moment  # noqa: E402

COUNT = 20 * life.FPS


def still_head(eyes=1.6):
    """A head that looks along -y, as every head does at rest."""
    return life.Head({'eyes': eyes, 'front': -0.15, 'back': 0.04, 'frames': [{'head': [1, 0, 0, 0, 0, 0, 0]}] * COUNT})


class ReaderTest(unittest.TestCase):
    def test_lists_start_with_their_length(self):
        r = rig.Reader(struct.pack('>IHHIfI3sH', 2, 7, 9, 1, 0.5, 3, b'jaw', 4))
        self.assertEqual(r.list().tolist(), [7, 9])
        self.assertEqual(r.list('f').tolist(), [0.5])
        self.assertEqual((r.text(), r.number()), ('jaw', 4))

    def test_another_file_is_refused(self):
        with self.assertRaises(RuntimeError):
            rig.sections(b'GLB\x00\x02\x00\x05' + bytes(20))


class RigTest(unittest.TestCase):
    def setUp(self):
        r = self.rig = object.__new__(rig.Rig)
        r.controls, r.bones, r.corrections = ['open', 'wide'], ['jaw', 'lip'], 1
        r.mixed, r.of, r.share = np.array([2, 2]), np.array([0, 1]), np.array([1.0, 1.0])
        r.matrix = np.zeros((18, 3), np.float32)
        r.matrix[3, 0], r.matrix[9, 1], r.matrix[10, 2] = 20, 1, 0.5  # open turns the jaw, wide shifts the lip, and both together shift it down

    def test_a_correction_needs_both(self):
        bones, moves = self.rig.moves({'open': [1, 1, 0], 'wide': [0, 0.5, 1]})
        self.assertEqual(bones, ['jaw', 'lip'])
        self.assertEqual(moves[:, 0, 3].tolist(), [20, 20, 0])
        self.assertEqual(moves[:, 1, 1].tolist(), [0, 0.25, 0])

    def test_bones_that_never_move_are_left_out(self):
        self.assertEqual(self.rig.moves({'open': [0, 1]})[0], ['jaw'])

    def test_unreal_has_y_the_other_way(self):
        out = rig.in_unreal(np.array([1.0, 2, 3, 90, 0, 0, 0, 0, 0]))
        np.testing.assert_allclose(out[:7], [1, -2, 3, np.sqrt(0.5), -np.sqrt(0.5), 0, 0], atol=1e-6)


class LifeTest(unittest.TestCase):
    def test_people_blink_every_few_seconds_and_open_their_eyes_again(self):
        for seed in range(20):
            lids = life.blinks(COUNT, [30, 33, 200], np.random.default_rng(seed))
            starts = np.flatnonzero((lids[1:] > 0) & (lids[:-1] == 0))
            self.assertTrue(3 <= len(starts) <= 9, len(starts))
            self.assertGreaterEqual(np.diff(starts).min(), 0.7 * life.FPS)
            self.assertLess((lids > 0.5).mean(), 0.1)

    def test_a_head_knows_left_and_up(self):
        head = still_head()
        left, up = head.angles(np.tile([1.0, -1.12, 2.6], (COUNT, 1)))
        self.assertAlmostEqual(left[0], 45, delta=0.5)  # somebody who looks along -y has +x to the left
        self.assertAlmostEqual(up[0], 35.3, delta=0.5)

    def test_nobody_looks_at_what_is_behind(self):
        head, rng = still_head(), np.random.default_rng(1)
        seen = {'behind': np.tile([0.0, 5.0, 1.6], (COUNT, 1)), 'before': np.tile([0.2, -2.0, 1.6], (COUNT, 1))}
        self.assertEqual({life.chosen(head, seen, {'behind': 9, 'before': 1}, 0, rng)[0] for _ in range(20)}, {'before'})
        self.assertIsNone(life.chosen(head, seen, {'behind': 9}, 0, rng)[0])

    def test_speech_opens_and_closes_the_mouth_only_when_somebody_speaks(self):
        loud = np.zeros(COUNT)
        loud[COUNT // 2:] = 1
        jaw, *_ = life.speech(loud, np.random.default_rng(3))
        self.assertEqual(jaw[:COUNT // 2].max(), 0)
        said = jaw[COUNT // 2:]
        self.assertGreater(said.max(), 0.12)
        self.assertLess(said.max(), 0.35)
        self.assertGreater(((said[1:-1] > said[:-2]) & (said[1:-1] >= said[2:])).sum(), 15)

    def test_controls_stay_between_nothing_and_everything(self):
        now = [types.SimpleNamespace(praise=k / COUNT, giving=1.0, thanks=0.0, joining=0.0, awe=0.0, time=k / life.FPS) for k in range(COUNT)]
        seen = {'child': np.tile([0.1, -0.4, 1.2], (COUNT, 1))}
        out = life.controls('presentation', 'simeon', still_head(), seen, now)
        for name, line in out.items():
            self.assertEqual(len(line), COUNT, name)
            self.assertTrue(0 <= line.min() and line.max() <= 1, name)
        self.assertGreater(out['eyeLookDownL'][:60].max(), 0.4)  # at the child
        self.assertGreater(out['eyeLookUpL'][-60:].max(), 0.3)  # to the sky
        self.assertGreater(out['jawOpen'][-200:].max(), 3 * out['jawOpen'][:200].max())


class LengthTest(unittest.TestCase):
    scene = {'shots': [{'id': 'one', 'seconds': 2, 'camera': {}}]}

    def moments(self, counts):
        with mock.patch.object(life, 'moment', lambda scene, k: k), contextlib.redirect_stdout(io.StringIO()):
            return life.moments(self.scene, counts)

    def test_heads_may_all_stop_early(self):
        self.assertEqual(len(self.moments({'mary': 60, 'joseph': 60})), 60)
        self.assertEqual(len(self.moments({'mary': 10, 'joseph': 10})), 10)

    def test_heads_of_different_or_too_great_length_are_refused(self):
        for counts in ({'mary': 60, 'joseph': 10}, {'mary': 61}):
            with self.assertRaises(RuntimeError):
                self.moments(counts)


@unittest.skipUnless(os.path.exists(rig.DNA), 'the standard face comes with Unreal')
class StandardFaceTest(unittest.TestCase):
    def test_lids_jaw_and_eyes_go_the_right_way(self):
        face = rig.Rig()

        def move(bone, **frames):
            bones, moves = face.moves({name: [value] for name, value in frames.items()})
            return moves[0, bones.index(bone)]
        self.assertAlmostEqual(move('FACIAL_L_EyelidUpperA', eyeBlinkL=1)[3], 40, delta=3)
        self.assertAlmostEqual(move('FACIAL_L_Eye', eyeLookLeftL=1)[4], life.FULL['Left'], delta=1)
        self.assertAlmostEqual(-move('FACIAL_L_Eye', eyeLookUpL=1)[3], life.FULL['Up'], delta=1)
        self.assertAlmostEqual(move('FACIAL_L_Eye', eyeLookDownL=1)[3], life.FULL['Down'], delta=1)


class Part:
    """Stands in for an object of Blender."""

    location, rotation_euler, scale = (0, 0, 0), (0, 0, 0), (1, 1, 1)


def drawn_face(**changes):
    """A drawn face with one frame of life, and its parts by name."""
    parts, blends = {}, []

    class Kit:
        @staticmethod
        def blend(obj, mesh):
            blends.append([])
            return blends[-1].append
    face = story_face.Face(Kit, None, lambda name: parts.setdefault(name, Part()))
    does = {key: np.zeros(1) for key in ('eyeBlinkL', 'eyeLookLeftL', 'eyeLookRightL', 'eyeLookUpL', 'eyeLookDownL', 'mouthCornerPullL', 'jawOpen', 'browRaiseInL')}
    awake, speaks, gravely = changes.pop('awake', False), changes.pop('speaks', 0.0), changes.pop('gravely', False)
    does |= {key: np.array([value]) for key, value in changes.items()}
    face.learn(does, [awake], np.array([speaks]), [gravely or speaks > 0])
    return face, parts, dict(zip(('smile', 'flat', 'opens', 'closed', 'shut', 'open'), blends))


class DrawnFaceTest(unittest.TestCase):
    calm = Moment('', 0.0, 0.0, 0.0, 0.0)

    def test_a_blink_flattens_the_eyes_where_they_are(self):
        for awake, eye, other in ((False, 'closed1', 'open1'), (True, 'open1', 'closed1')):
            face, parts, _ = drawn_face(eyeBlinkL=1.0, awake=awake)
            face.update(0, self.calm)
            self.assertLess(parts[eye].scale[2], 0.3)
            self.assertAlmostEqual(parts[eye].location[2] + parts[eye].scale[2] * 0.018, 0.018)
            self.assertLess(max(parts[other].scale), 0.01)
            self.assertLess(max(parts['glint1'].scale), 0.01)

    def test_a_mouth_opens_only_for_who_speaks(self):
        for speaks in (0.0, 1.0):
            face, _, blends = drawn_face(jawOpen=0.24, speaks=speaks)
            face.update(0, self.calm)
            np.testing.assert_allclose([blends[key][0] for key in ('flat', 'opens', 'closed', 'shut', 'open')], [speaks, speaks, 1 - speaks, 0, speaks])

    def test_a_startled_mouth_is_round_and_the_only_one(self):
        face, parts, blends = drawn_face(jawOpen=0.24, speaks=1.0, awake=True)
        face.update(0, Moment('', 0.0, 1.0, 0.0, 1.0))
        self.assertLess(max(parts['smile'].scale), 0.01)
        self.assertEqual((blends['closed'], blends['shut'], blends['open']), ([0.0], [0.0], [0.0]))

    def test_there_is_one_mouth_at_every_opening(self):
        """The dark part never comes out over the edge of the smile, or it would look like a second mouth."""
        for line, wide in ((story_face.SMILE, 1.0), (story_face.LEVEL, story_face.SMALLER)):
            shut = np.array(story_face.stroke(line, story_face.LINE_M)[0])
            for opening in np.linspace(0, 1, 6):
                lips = shut + opening * (story_face.open_smile(line, wide) - shut)
                closed = story_face.dark(0, line, wide)
                for x, _, z in closed + opening * (story_face.dark(1, line, wide) - closed):
                    near = lips[np.abs(lips[:, 0] - x) < 0.004]
                    self.assertTrue(near[:, 2].min() - 1e-3 < z < near[:, 2].max() + 1e-3, (line, opening, x, z))

    def test_nobody_smiles_while_speaking(self):
        face, _, blends = drawn_face(mouthCornerPullL=0.5, speaks=1.0)
        face.update(0, self.calm)
        self.assertAlmostEqual(blends['smile'][0], 0)
        self.assertTrue(all(story_face.grave(name, 'simeon', self.calm, 1.0) for name in ('presentation', 'teachers')))

    def test_a_smile_comes_back_a_moment_after_the_last_word(self):
        talks = [False] * 30 + [True] * 60 + [False] * 60
        level = story_face.levels(talks)
        self.assertEqual(len(level), len(talks))
        self.assertTrue((level[30:90] > 0.99).all() and level[95] > 0.99, 'level at every word and a little longer')
        self.assertEqual((round(level[10], 6), round(level[130], 6)), (0, 0))
        self.assertLess(np.abs(np.diff(level)).max(), 0.25, 'it comes and goes softly')

    def test_his_parents_are_grave_and_the_scene_ends_with_his_smile(self):
        asks, end = Moment('', 23.0, 0.0, 0.0, 0.0, turning=1.0, amazed=1.0), Moment('', 32.0, 0.0, 0.0, 0.0, turning=1.0, amazed=1.0, answer=1.0)
        self.assertEqual([story_face.grave('teachers', who, asks, 0.0) for who in ('jesus', 'mary', 'teacher-old')], [True, True, True])
        self.assertEqual([story_face.grave('teachers', who, end, 0.0) for who in ('jesus', 'mary', 'teacher-old')], [False, True, False])

    def test_a_smile_widens_and_eyes_slide_to_their_left(self):
        face, parts, blends = drawn_face(mouthCornerPullL=0.25, eyeLookLeftL=0.5)
        face.update(0, self.calm)
        self.assertEqual(blends['smile'], [0.5])
        self.assertGreater(parts['closed1'].rotation_euler[2], 0)  # against the clock seen from above

    def test_brows_stay_under_the_headband(self):
        face, parts, _ = drawn_face(browRaiseInL=1.0, awake=True)
        face.update(0, Moment('', 0.0, 1.0, 0.0, 1.0))
        self.assertEqual(parts['brow1'].location[2], story_face.HIGHEST_M)

    def test_eyes_open_behind_closed_lids(self):
        awake = [False] * 20 + [True] * 20
        lids = story_face.closing(np.zeros(40), awake)
        self.assertEqual((lids[19], lids[20]), (1.0, 1.0))
        self.assertEqual((lids[10], lids[30]), (0.0, 0.0))

    def test_only_simeon_opens_his_eyes_as_he_praises(self):
        praise = Moment('', 0.0, 0.0, 0.0, 0.0, praise=1.0)
        self.assertEqual([story_face.wide_open('presentation', who, praise) for who in ('simeon', 'anna', 'mary')], [True, False, False])

    def test_a_drawn_head_looks_ahead(self):
        turn = np.sqrt(0.5)
        for turns, ahead in (((1, 0, 0, 0), (0, 5, 1)), ((turn, 0, 0, turn), (-5, 0, 1))):  # at rest along +y, and a quarter turn to its left
            head = life.DrawnHead([turns], [(0, 0, 1)])
            np.testing.assert_allclose([angle[0] for angle in head.angles(np.array([ahead], float))], 0, atol=1e-6)

    def test_the_child_looks_at_those_who_come(self):
        self.assertGreater(life.interest('magi', 'jesus', self.calm)['magus1'], 0)

    def test_the_child_looks_down_at_the_gold_beside_him_when_they_kneel(self):
        scene = {'cast': [{'members': [{'id': 'mary'}, {'id': 'jesus'}, {'id': 'magus1', 'gift': 'gold'}]}]}
        now = [Moment('', k / life.FPS, 0.0, 0.0, 0.0, worship=1.0) for k in range(COUNT)]
        away = np.sqrt(0.5)
        heads = {'mary': life.DrawnHead([(1, 0, 0, 0)] * COUNT, [(0, -0.2, 1.0)] * COUNT),
                 'jesus': life.DrawnHead([(1, 0, 0, 0)] * COUNT, [(0, 0, 0.66)] * COUNT),
                 'magus1': life.DrawnHead([(away, 0, 0, -away)] * COUNT, [(-0.5, 0.12, 0.91)] * COUNT)}  # to the child's left, facing across him
        seen = life.places(scene, 'magi', heads, now)
        np.testing.assert_allclose(seen['gold'][0], (-0.27, 0.12, 0.54), atol=1e-6)
        self.assertGreater(heads['jesus'].angles(seen['gold'])[0][0], life.SEEN)
        side, up, _ = life.gaze('magi', 'jesus', heads['jesus'], seen, now, np.random.default_rng(1))
        self.assertGreater(side.min(), 15)
        self.assertLess(up.max(), -10)


class OwnFaceTest(unittest.TestCase):
    """A realistic head that is not one of Epic's: see cast/real_face.py."""

    def lines(self, speaks=1.0, **does):
        names = ('eyeBlinkL', 'jawOpen', 'mouthCornerPullL', 'eyeLookLeftL', 'eyeLookRightL')
        return real_face.lines({name: np.array([does.get(name, 0.0)]) for name in names}, np.array([speaks]))

    def test_the_mouth_opens_only_for_who_speaks(self):
        self.assertEqual(self.lines(jawOpen=0.3)['speak'][0], real_face.OPENS)
        self.assertEqual(self.lines(jawOpen=0.3, speaks=0.0)['speak'][0], 0)
        self.assertEqual(self.lines(jawOpen=0.05)['speak'][0], 0)

    def test_the_eyes_turn_to_both_sides_but_never_bulge(self):
        self.assertAlmostEqual(self.lines(eyeLookLeftL=0.2)['gaze'][0], np.radians(0.2 * life.FULL['Left']))
        self.assertEqual(self.lines(eyeLookRightL=1.0)['gaze'][0], -real_face.FURTHEST)

    def test_brows_go_with_the_skin_under_them(self):
        skin, off = np.array([[0, 0, 0], [1, 0, 0]], float), np.array([[0, 0, 0.1], [0, 0, 0.5]])
        np.testing.assert_allclose(real_face.along(np.array([[0.9, 0, 0], [0.1, 0, 0]]), skin, off)[:, 2], [0.5, 0.1])



if __name__ == '__main__':
    unittest.main()
