"""Tests for Gabriel's visit to Zechariah: who speaks when, where they stand, and the holy room. Run them like test_models.py."""
import json
import os
import re
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import face_life  # noqa: E402
import incense  # noqa: E402
import moments  # noqa: E402
import temple  # noqa: E402
from cast import timeline  # noqa: E402
from cast.stage import Stage  # noqa: E402
from cast.story_face import grave  # noqa: E402

FOLDER = os.path.join(moments.BUILD, 'incense')


@unittest.skipUnless(os.path.exists(os.path.join(FOLDER, 'scene.json')), 'needs bun run unreal:scene nativity/incense')
class AltarTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stage = Stage('incense')
        cls.who = {m['id']: m for m in cls.stage.figures()}
        cls.first, total = timeline.starts(cls.stage.scene)
        cls.all = [timeline.moment(cls.stage.scene, k) for k in range(total)]
        cls.speaks = {who: np.array([bool(face_life.altar_feelings(who, m)[2]) for m in cls.all]) for who in cls.who}

    def during(self, shot):
        start = self.first[shot]
        return slice(start, start + next(timeline.frames_of(s) for s in self.stage.scene['shots'] if s['id'] == shot))

    def test_each_speaks_where_luke_has_them_speak(self):
        self.assertFalse((self.speaks['zechariah'] & self.speaks['gabriel']).any())
        says = {shot: {who for who, loud in self.speaks.items() if loud[self.during(shot)][35:].any()} for shot in self.first}
        silent = {shot: set() for shot in ('the-holy-room', 'the-incense', 'a-light-beside-the-altar', 'he-was-afraid', 'he-cannot-speak')}
        self.assertEqual(says, silent | {'do-not-be-afraid': {'gabriel'}, 'how-shall-i-know-this': {'zechariah'}, 'i-am-gabriel': {'gabriel'}})

    def test_he_has_no_voice_at_the_end(self):
        end = self.during('he-cannot-speak')
        self.assertFalse(self.speaks['zechariah'][end].any())
        self.assertEqual(self.all[-1].silenced, 1.0)
        self.assertTrue(all(grave('incense', 'zechariah', m, 0.0) for m in self.all))

    def test_nothing_jumps_between_two_shots(self):
        for cue in ('glory', 'host', 'joining', 'giving', 'turning', 'amazed', 'telling', 'asking', 'silenced'):
            line = np.array([getattr(m, cue) for m in self.all])
            self.assertLess(np.abs(np.diff(line)).max(), 0.07, cue)

    def test_light_comes_before_the_angel(self):
        walk = timeline.Walk(self.who['gabriel'])
        seen = np.array([walk.seen(m) for m in self.all])
        appears = int(np.argmax(seen))
        self.assertEqual(appears, self.first['he-was-afraid'])  # at a cut, so nobody sees him pop up
        self.assertTrue(seen[appears:].all())
        self.assertGreater(self.all[appears - 1].glory, 0.5)
        self.assertEqual(self.all[appears].arrival, 1.0)

    def test_the_first_light_goes_out_when_the_angel_brings_his_own(self):
        seen = np.array([timeline.Walk(self.who['gabriel']).seen(m) for m in self.all])
        glory = np.array([m.glory for m in self.all])
        for look in ('story', 'real'):
            with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'Scripts', 'shaders', f'{look}_dawning.hlsl')) as f:
                limit = float(re.search(r'step\(Glory, ([\d.]+)\)', f.read()).group(1))
            np.testing.assert_array_equal(glory > limit, seen, look)

    def test_his_hand_goes_to_the_bowl_then_the_coals_and_comes_back_before_it_goes_down(self):
        ways = np.array([timeline.strewing(timeline.Moment('', 0, 0, 0, 0, giving=t)) for t in np.linspace(0, 1, 101)])
        peaks = ways[:, :3].argmax(axis=0)
        self.assertTrue((np.diff(peaks) > 0).all())
        self.assertEqual(list(ways[-1]), [0, 0, 0, 1])
        self.assertFalse(((ways[:, 1] > 0) & (ways[:, 3] > 0)).any())

    def test_he_stands_at_the_right_side_of_the_altar(self):
        """As Zechariah sees it, who faces it."""
        right, ahead = self.who['gabriel']['at']
        self.assertEqual(self.who['zechariah']['facing_deg'], 0)
        self.assertGreater(right - incense.ALTAR[0], 0.8)
        self.assertLess(abs(ahead - incense.ALTAR[1]), 0.5)

    def test_he_does_not_walk_through_the_altar(self):
        walk = timeline.Walk(self.who['zechariah'])
        way = np.array([walk.at(m) for m in self.all])
        self.assertGreater(np.hypot(*(way - incense.ALTAR).T).min(), 0.6)


class RoomTest(unittest.TestCase):
    def test_it_is_forty_by_twenty_cubits_and_sixty_high(self):
        self.assertAlmostEqual((incense.EAST - incense.CURTAIN) / temple.C, 40)
        self.assertAlmostEqual(2 * incense.HALF / temple.C, 20)
        self.assertAlmostEqual(incense.HIGH / temple.C, 60)

    def test_it_lies_inside_the_house(self):
        self.assertGreater(incense.CURTAIN - 20 * temple.C, temple.HOUSE_BACK)  # with room for the inner room behind it
        self.assertLess(incense.EAST, temple.HOUSE_FRONT)

    def test_the_lampstand_has_seven_lamps_and_the_table_twelve_loaves(self):
        self.assertEqual(len(incense.flames()), 7)
        _, faces = next(mesh for slot, mesh, _ in incense.table() if slot == 'Bread')
        self.assertEqual(len(faces) % 12, 0)

    @unittest.skipUnless(os.path.exists(os.path.join(FOLDER, 'layout.json')), 'needs unreal/Models/incense.py')
    def test_things_stand_on_their_sides(self):
        """The lampstand in the south and the table in the north (Exodus 40:22-24), and the actors inside the walls."""
        with open(os.path.join(FOLDER, 'layout.json')) as f:
            layout = json.load(f)
        items, axis = layout['items'], layout['items']['holy_house'][0][1] + temple.AXIS
        self.assertLess(items['lampstand'][0][1], axis - 1)
        self.assertGreater(items['bread_table'][0][1], axis + 1)
        stage = Stage('incense')
        for member in stage.figures():
            for spot in (member['at'], member.get('from', member['at'])):
                east, north = stage.to_map(*spot)
                self.assertLess(abs(north - axis), incense.HALF - 1)
                self.assertTrue(incense.CURTAIN + 1 < east - items['holy_house'][0][0] < incense.EAST - 1)


if __name__ == '__main__':
    unittest.main()
