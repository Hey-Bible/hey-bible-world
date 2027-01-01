"""Tests for unreal/Scripts/headfit.py and facefile.py: hair on a MetaHuman head, the head on one of our people, and its face. Any Python runs them:

    python3 unreal/Models/test_heads.py
"""
import array
import json
import math
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'Scripts'))
import facefile  # noqa: E402
import headfit as h  # noqa: E402

STILL = (1.0, 0.0, 0.0, 0.0)
REST = {'root': (STILL, (0, 0, 0), 1.0), 'spine_04': ((0.6, 0, 0.8, 0), (0, 4.2, 127), 1.0), 'spine_05': ((0.8, 0, 0.6, 0), (0, 0.7, 146.7), 1.0), 'neck_01': ((0.6, 0.8, 0, 0), (0, -0.8, 158.7), 1.0),
        'neck_02': (STILL, (0, 0.3, 164.1), 1.0), 'head': ((0, 0, 0.6, 0.8), (0, 1.5, 169.7), 1.0)}
THEIRS = {'eyes': 175.6, 'front': 13.2, 'back': -7.6}
OURS = {'eyes': 1.72, 'front': -0.151, 'back': 0.043}


def about_x(degrees, pivot, shift=(0, 0, 0)):
    """A nod around a point, as Blender writes it."""
    a = math.radians(degrees)
    q = (math.cos(a / 2), math.sin(a / 2), 0.0, 0.0)
    return [*q, *(p + s - v for p, s, v in zip(pivot, shift, h.turned(q, pivot)))]


def from_feet(local):
    """The bones as seen from the actor, worked out from bone to bone as Unreal does."""
    root = local['root']
    out = {'spine_05': h.after(h.after(root, REST['spine_04']), local['spine_05'])}
    out['neck_01'] = h.after(out['spine_05'], local['neck_01'])
    out['neck_02'] = h.after(out['neck_01'], local['neck_02'])
    out['head'] = h.after(out['neck_02'], local['head'])
    return out


class HairTest(unittest.TestCase):
    def test_finds_the_scale_and_shift_between_two_heads(self):
        standard = [(x, y, z) for x in (-5, 0, 5) for y in (8, 14) for z in (161.5, 166)]
        ours = [(x * 1.02, y * 0.9 + 2, z * 1.1 - 3) for x, y, z in standard]
        scale, shift = h.fit('Eyebrows', standard, standard, ours)
        for got, wanted in zip((*scale, *shift), (1.02, 0.9, 1.1, 0, 2, -3)):
            self.assertAlmostEqual(got, wanted, 6)

    def test_looks_only_at_the_skin_near_the_hair(self):
        near = [(x, y, z) for x in (-5, 5) for y in (8, 14) for z in (161.5, 166)]
        scale, shift = h.fit('Eyebrows', [*near, (0, 0, 100)], [*near, (0, 0, 100)], [*near, (50, 50, 50)])
        self.assertEqual([round(v, 9) for v in (*scale, *shift)], [1, 1, 1, 0, 0, 0])

    def test_starts_from_the_head_the_hair_was_combed_on(self):
        standard = [(x, y, z) for x in (-5, 5) for y in (8, 14) for z in (161.5, 166)]
        smaller = [(x * 0.9, y * 0.9, z * 0.92) for x, y, z in standard]
        scale, shift = h.fit('Eyebrows', standard, smaller, standard)
        for got, wanted in zip((*scale, *shift), (1 / 0.9, 1 / 0.9, 1 / 0.92, 0, 0, 0)):
            self.assertAlmostEqual(got, wanted, 6)

    def test_says_what_is_wrong_with_the_heads(self):
        with self.assertRaisesRegex(ValueError, 'differ'):
            h.fit('Beards', [(0, 0, 0)], [(0, 0, 0)], [])
        with self.assertRaisesRegex(ValueError, 'no points where Beards'):
            h.fit('Beards', [(0, 0, 0)], [(0, 0, 0)], [(0, 0, 0)])
        with self.assertRaisesRegex(ValueError, 'no scale'):
            h.line([1, 1], [2, 3])


class MoveTest(unittest.TestCase):
    def test_undone_takes_a_move_back(self):
        move = ((0.6, 0, 0.8, 0), (3, -4, 5), 0.9)
        for got, wanted in zip(h.moved(h.undone(move), h.moved(move, (1, 2, 3))), (1, 2, 3)):
            self.assertAlmostEqual(got, wanted, 9)

    def test_halfway_takes_the_short_way(self):
        a = h.halfway(STILL, (-math.cos(0.2), -math.sin(0.2), 0, 0))
        self.assertAlmostEqual(abs(a[1]), math.sin(0.1), 9)

    def test_blender_and_unreal_agree_on_where_a_point_goes(self):
        turn = [0.8, 0.36, -0.48, 0.0, 1.0, 2.0, 0.5]
        x, y, z = (a + b for a, b in zip(h.turned(turn[:4], (0.1, -0.2, 1.7)), turn[4:]))
        for got, wanted in zip(h.moved(h.on_stage(turn), (10, 20, 170)), (x * 100, -y * 100, z * 100)):
            self.assertAlmostEqual(got, wanted, 6)


class HeadTest(unittest.TestCase):
    seated = h.seat(THEIRS, OURS)

    def test_the_skull_fills_the_head_cloth_and_the_eyes_are_as_high(self):
        front = h.moved(self.seated, (0, THEIRS['front'], THEIRS['eyes']))
        back = h.moved(self.seated, (0, THEIRS['back'], THEIRS['eyes']))
        self.assertAlmostEqual(front[1], 15.1, 6)
        self.assertAlmostEqual(back[1], -4.3, 6)
        self.assertAlmostEqual(front[2], 172, 6)

    def test_at_rest_every_bone_is_where_it_was(self):
        still = [*STILL, 0, 0, 0]
        got = from_feet(h.bones(REST, self.seated, {b: still for b in ('spine_03', 'neck_01', 'head')}))
        for bone, (_, at, scale) in got.items():
            self.assertAlmostEqual(scale, self.seated[2], 9)
            for a, b in zip(at, h.moved(self.seated, REST[bone][1])):
                self.assertAlmostEqual(a, b, 6)

    def test_the_head_goes_where_the_body_carries_it(self):
        turns = {'spine_03': about_x(10, (0, 0, 1.3), (1, 2, 0)), 'neck_01': about_x(20, (0, 0, 1.5), (1, 2, 0)), 'head': about_x(35, (0, 0, 1.6), (1, 2, 0))}
        got = from_feet(h.bones(REST, self.seated, turns))
        wanted = h.after(h.after(h.on_stage(turns['head']), self.seated), REST['head'])
        for a, b in zip((*got['head'][0], *got['head'][1]), (*wanted[0], *wanted[1])):
            self.assertAlmostEqual(a, b, 6)

    def test_a_narrow_chest_leaves_neck_and_head_as_they_were(self):
        turns = {'spine_03': about_x(10, (0, 0, 1.3)), 'neck_01': about_x(20, (0, 0, 1.5)), 'head': about_x(35, (0, 0, 1.6))}
        wide, narrow = (from_feet(h.bones(REST, self.seated, turns, size)) for size in (1.0, 0.8))
        self.assertAlmostEqual(narrow['spine_05'][2], 0.8 * wide['spine_05'][2], 9)
        in_front, behind = ((h.moved(h.undone(REST['spine_05']), (0, y, 150))) for y in (10, -6))
        moves = [math.dist(h.moved(wide['spine_05'], p), h.moved(narrow['spine_05'], p)) for p in (in_front, behind)]
        self.assertGreater(moves[0], 5 * moves[1])
        for bone in ('neck_01', 'neck_02', 'head'):
            for a, b in zip((*wide[bone][1], wide[bone][2]), (*narrow[bone][1], narrow[bone][2])):
                self.assertAlmostEqual(a, b, 6)

    def test_a_smaller_head_keeps_its_eyes_as_high(self):
        small = h.seat(THEIRS, OURS, 0.9)
        self.assertAlmostEqual(small[2], 0.9 * self.seated[2], 9)
        self.assertAlmostEqual(h.moved(small, (0, 0, THEIRS['eyes']))[2], 172, 6)

    def test_hair_hangs_where_it_was_fitted(self):
        fitted = STILL, (0, 0.7, 30), (0.98, 1.04, 0.89)
        q, at, scale = h.seen_from(REST['head'], fitted[2], fitted[1])
        point = (3, 12, 150)
        on_bone = tuple(a + b for a, b in zip(h.turned(q, tuple(p * s for p, s in zip(point, scale))), at))
        for a, p, s, shift in zip(h.moved(REST['head'], on_bone), point, fitted[2], fitted[1]):
            self.assertAlmostEqual(a, p * s + shift, 6)


class FaceFileTest(unittest.TestCase):
    def setUp(self):
        held = tempfile.TemporaryDirectory()
        self.addCleanup(held.cleanup)
        self.folder = held.name
        self.head = self.put('mary.head.json', b'{"frames": 2}')
        self.put('joseph.head.json', b'{}')
        self.numbers = array.array('f', range(2 * facefile.NUMBERS))
        self.put('mary.face.bin', self.numbers.tobytes())
        self.put('mary.face.json', json.dumps({'bones': ['jaw'], 'frames': 2, 'heads': facefile.stamps(self.folder)}).encode())

    def put(self, name, content):
        path = os.path.join(self.folder, name)
        with open(path, 'wb') as file:
            file.write(content)
        return path

    def refused(self, why, frames=2):
        with self.assertRaisesRegex(RuntimeError, why):
            facefile.read(self.head, frames)

    def test_reads_the_face_of_a_head(self):
        self.assertEqual(facefile.read(self.head, 2), (['jaw'], self.numbers))

    def test_a_face_is_refused_when_any_head_of_the_scene_moves_differently(self):
        self.put('joseph.head.json', b'{"frames": 3}')
        self.refused('other head movements')

    def test_a_face_is_refused_when_somebody_with_a_head_of_his_own_moves_differently(self):
        self.put('jesus.look.json', b'{}')
        self.refused('other head movements')

    def test_a_face_that_does_not_say_which_heads_it_is_for_is_refused(self):
        self.put('mary.face.json', b'{"bones": ["jaw"], "frames": 2}')
        self.refused('other head movements')

    def test_a_missing_face_or_another_length_is_refused(self):
        self.refused('3', frames=3)
        self.put('mary.face.bin', b'')
        self.refused('0 numbers')
        os.remove(os.path.join(self.folder, 'mary.face.json'))
        self.refused('is missing')


if __name__ == '__main__':
    unittest.main()
