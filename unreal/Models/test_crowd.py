"""Tests for the crowd in the temple: that nobody walks into anything, and that a recording goes round. Run them like test_models.py."""
import os
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import crowd  # noqa: E402
import necks  # noqa: E402
import temple  # noqa: E402
from cast import face_rows, looped, story_face  # noqa: E402
from cast.crowd import NOTICES, PEOPLE, STRIKES, step_of  # noqa: E402
from cast.timeline import FPS  # noqa: E402


def built():
    """The temple on flat land, as crowd.Floor would read it."""
    def flat(x, y):
        return np.full(np.broadcast(x, y).shape, -5.0)
    b = temple.everything(flat)
    line = np.linspace(-temple.FLOOR_HALF, temple.FLOOR_HALF, round(2 * temple.FLOOR_HALF / temple.FLOOR_GAP) + 1)
    floor = object.__new__(crowd.Floor)
    floor.h, floor.gap = temple.heights(*np.meshgrid(line, line), flat), temple.FLOOR_GAP
    floor.room, floor.cell = temple.free_room(b.solids, b.rounds), temple.FLOOR_GAP
    floor.boxes = b.boxes
    return floor


class StepTest(unittest.TestCase):
    def test_a_foot_on_the_ground_goes_back_as_fast_as_the_walk(self):
        stance, travel = 0.5, 0.45
        for phase in np.arange(0, stance - 0.02, 0.05):
            (one, up), (other, _) = step_of(phase, stance, travel), step_of(phase + 0.01, stance, travel)
            self.assertAlmostEqual((one - other) / 0.01, travel / stance, places=6)
            self.assertEqual(up, 0)

    def test_a_foot_comes_down_where_it_lifts_off_no_more(self):
        ahead, up = step_of(0.999, 0.5, 0.45)
        self.assertAlmostEqual(ahead, step_of(0, 0.5, 0.45)[0], places=3)
        self.assertLess(up, 0.01)
        self.assertGreater(step_of(0.75, 0.5, 0.45)[1], 0.99)

    def test_feet_come_down_in_turn(self):
        self.assertAlmostEqual(STRIKES[1] - STRIKES[0], 0.5)


class CrowdTest(unittest.TestCase):
    SCENE = ''

    @classmethod
    def setUpClass(cls):
        cls.floor = built()
        cls.rounds, cls.people = crowd.people(cls.floor, cls.SCENE)
        cls.lines = {(p['round'], p['aside']): crowd.beside(np.array(cls.rounds[p['round']]['points']), p['aside']) for p in cls.people if 'round' in p}
        cls.stands = np.array([p['at'] for p in cls.people if 'at' in p])

    def test_everybody_has_a_recording(self):
        for p in self.people:
            who, clip = p['model'].split('_')
            self.assertIn(clip, PEOPLE[who])

    def test_nobody_walks_into_a_wall_or_over_a_step(self):
        for (k, aside), line in self.lines.items():
            name = self.rounds[k]['name']
            self.assertGreater(self.floor.free(*line.T).min(), crowd.BODY_M, f'{name}, {aside}')
            self.assertLess(np.ptp(self.floor.height(*line.T)), 0.01, f'{name}, {aside}')

    def test_nobody_stands_in_a_wall(self):
        for p, free in zip([p for p in self.people if 'at' in p], self.floor.free(*self.stands[:, :2].T)):
            self.assertGreater(free, crowd.BODY_M, p)

    def test_who_walks_does_not_meet_who_stands(self):
        for (k, aside), line in self.lines.items():
            far = np.linalg.norm(line[:, None] - self.stands[None, :, :2], axis=2)
            near = np.unravel_index(far.argmin(), far.shape)
            self.assertGreater(far.min(), 2 * crowd.BODY_M, f'{self.rounds[k]["name"]}, {aside}, at {self.stands[near[1]]}')

    def test_who_stands_has_room(self):
        far = np.linalg.norm(self.stands[:, None] - self.stands[None], axis=2) + 9 * np.eye(len(self.stands))
        self.assertGreater(far.min(), 2 * crowd.BODY_M)

    def test_rounds_do_not_cross(self):
        for (k, a), one in self.lines.items():
            for (j, b), other in self.lines.items():
                if j > k:
                    self.assertGreater(np.linalg.norm(one[:, None] - other[None], axis=2).min(), 2 * crowd.BODY_M, (self.rounds[k]['name'], self.rounds[j]['name']))

    def test_who_walks_on_one_round_keeps_apart(self):
        for k, way in enumerate(self.rounds):
            walkers, count = [p for p in self.people if p.get('round') == k], len(way['points'])
            at = []
            for p in walkers:  # at every moment of the round, a point further each time
                on = p['along'] / way['long'] * count + np.arange(count)
                first, part = np.floor(on).astype(int), (on % 1)[:, None]
                line = self.lines[k, p['aside']]
                at.append(line[first % count] * (1 - part) + line[(first + 1) % count] * part)
            for a, one in enumerate(at):
                for b in range(a):
                    far = np.linalg.norm(one - at[b], axis=1).min()
                    self.assertGreater(far, 2 * crowd.BODY_M, f'{way["name"]}: {walkers[b]} and {walkers[a]}')

    def test_they_go_round_on_the_right(self):
        for way in self.rounds:
            x, y = np.array(way['points']).T
            self.assertGreater((x * np.roll(y, -1) - np.roll(x, -1) * y).sum(), 0, way['name'])  # against the clock, seen from above


class SceneCrowdTest(CrowdTest):
    """The same for the crowd around Simeon and Anna."""
    SCENE = 'presentation'
    # In metres from the middle of the temple: the ways of the five, from where the scene plan has them, and where the cameras and the visitor stand.
    WAYS = {'mary': ((20.0, 38.6), (13.9, 39.0)), 'joseph': ((20.2, 37.5), (13.5, 38.0)), 'simeon': ((10.1, 42.2), (13.9, 40.0)), 'anna': ((12.1, 44.7), (13.5, 41.1))}
    CAMERAS = ((24.1, 41.4), (21.9, 41.1), (17.2, 39.8), (16.4, 39.1), (18.3, 38.4), (18.3, 41.8))

    def test_the_story_has_room(self):
        everybody = np.concatenate([self.stands[:, :2], *self.lines.values()])
        for who, (start, end) in self.WAYS.items():
            way = np.linspace(start, end, 30)
            self.assertGreater(np.linalg.norm(everybody[:, None] - way[None], axis=2).min(), 2.0, who)
        for spot in self.CAMERAS:
            self.assertGreater(np.linalg.norm(everybody - spot, axis=1).min(), 3.0, spot)

    def test_only_the_court_is_different(self):
        rounds, everybody = crowd.people(self.floor)
        kept = [way for way in rounds if way['name'] != crowd.WOMEN]
        self.assertEqual(kept, self.rounds[:len(kept)])

        def outside(some):
            return [p for p in some if (p['round'] < len(kept) if 'round' in p else not crowd.in_court(*p['at'][:2]))]
        self.assertGreater(len(outside(everybody)), 100)
        self.assertEqual(outside(everybody), outside(self.people))  # where they are, what they wear and all

    def test_some_wait_and_look_on(self):
        waiting = [p for p in self.people if 'at' in p and np.hypot(p['at'][0] - 7.8, p['at'][1] - 44.5) < 1.2]
        self.assertEqual(len(waiting), len(crowd.WAITING))

    def test_the_sun_is_on_their_faces(self):
        slope, turn = np.radians(26), np.radians(16)  # the light of MORNING in courts.py: down, and from the east-southeast
        to_sun = np.array([np.cos(slope) * np.cos(turn), -np.cos(slope) * np.sin(turn), np.sin(slope)])
        corners = np.array([[low, high] for _, low, high in self.floor.boxes])
        for x, y, who, _ in crowd.WAITING:
            through = (corners - (x, y, temple.CHEL + 1.5)) / to_sun
            enters, leaves = through.min(1).max(1), through.max(1).min(1)
            self.assertFalse(((enters < leaves) & (leaves > 0)).any(), f'{who} at {x}, {y} stands in the shadow of a wall')


class NoticeTest(unittest.TestCase):
    """Who turns their head, where, and to whom."""

    def test_a_neck_is_behind_the_eyes_and_below_them(self):
        for look, slot in (('real', 'eyes'), ('story', 'ink')):
            eyes = np.array([[-0.05, -0.15, 1.52], [0.05, -0.12, 1.55]])
            found = necks.neck(look, {slot: eyes, 'robe': np.array([[0, 0, 0], [0, 0, 1.7]])}, 1.7)
            self.assertLess(found['low'], found['high'])
            self.assertLess(found['high'], 100 * eyes[:, 2].min())
            self.assertTrue(0 <= found['y'] < 12, look)
            self.assertAlmostEqual(found['x'], 0)
            mouth = np.array([[0, -0.16, 1.40]])
            self.assertEqual(found, necks.neck(look, {slot: np.concatenate([eyes, mouth]), 'robe': np.array([[0, 0, 0], [0, 0, 1.7]])}, 1.7))

    def test_who_sits_has_the_neck_of_who_stands(self):
        for look, slot in (('real', 'eyes'), ('story', 'ink')):
            stands = {slot: np.array([[-0.05, -0.15, 1.52], [0.05, -0.12, 1.55]]), 'wrap': np.array([[0, 0, 1.2], [0, 0, 1.7]])}
            sits = {part: points - (0, 0, 0.49) for part, points in stands.items()}
            up, down = (necks.neck(look, parts, necks.height(stands)) for parts in (stands, sits))
            for key, lower in (('x', 0), ('y', 0), ('low', 49), ('high', 49), ('reach', 0)):
                self.assertAlmostEqual(up[key] - down[key], lower, msg=f'{look}, {key}')

    def test_nobody_at_prayer_looks_up(self):
        self.assertNotIn('pray', NOTICES)
        self.assertTrue({'listen', 'talk', 'walk'} <= set(NOTICES))

    def test_anna_is_heard_until_the_scene_ends(self):
        cues = {'glory': (0, 0), 'host': (0, 0), 'awe': (0, 0)}
        scene = {'shots': [{'id': 'before', 'seconds': 4, 'cues': cues}, {'id': 'thanks', 'seconds': 10, 'cues': {**cues, 'thanks': (0, 1)}}]}
        call, = crowd.calls(scene)
        self.assertTrue(4 < call['from'] < 12)
        self.assertGreaterEqual(call['to'], (14 * FPS - 2) / FPS)  # LongS() in HbwExplorer.h, where the clock of the app stops
        near = [(x, y) for x, y, *_ in crowd.WAITING if np.hypot(x - call['at'][0], y - call['at'][1]) < call['within']]
        self.assertEqual(len(near), len(crowd.WAITING))

    def test_a_head_that_turns_to_anna_is_seen_to_turn_but_not_too_far(self):
        for _, _, who, aside in crowd.WAITING:
            self.assertTrue(30 <= abs(aside) <= 45, who)  # the app turns nobody further than 45 degrees


def drawn_face():
    """A few points of a storybook face that faces -y: two eyes, a mouth, brows and a smile."""
    eyes = [(side * x, -0.14, z) for side in (-1, 1) for x, z in ((0.025, 1.40), (0.06, 1.42), (0.095, 1.40))]
    line, inside = (np.array(at) * (-1, -1, 1) + (0, 0, 1.40) for at in (story_face.stroke(story_face.SMILE, story_face.LINE_M)[0], story_face.dark(0)))
    return {'ink': np.array([*eyes, *inside]),
            'hair': np.array([(-0.06, -0.13, 1.46), (0.06, -0.13, 1.46), (0.0, 0.15, 1.46)]),
            'terracotta-deep': line, 'robe': np.zeros((2, 3))}


class FaceTest(unittest.TestCase):
    """What the faces of a crowd do, and where that is in the picture."""

    def test_a_face_is_found_again_where_somebody_moved_it(self):
        here = np.random.default_rng(3).normal(size=(40, 3))
        a = 0.4
        turn = np.array([[np.cos(a), np.sin(a), 0], [-np.sin(a), np.cos(a), 0], [0, 0, 1]])
        found, shift, off = face_rows.fitted(here, here @ turn + (1, 2, 3))
        self.assertTrue(np.allclose(found, turn) and np.allclose(shift, (1, 2, 3)))
        self.assertLess(off, 1e-9)

    def test_eyes_turn_each_around_its_own_middle(self):
        eye = np.array([(0, -1, 0), (0, 1, 0), (1, 0, 0), (-1, 0, 0)]) * 0.012
        moves = face_rows.gaze(np.concatenate([eye - (0.03, 0, 0), eye + (0.03, 0, 0)]))
        self.assertTrue(np.allclose(moves[:4], moves[4:]))
        self.assertGreater(moves[0, 0], 0)  # against the clock, the front of an eye that faces -y goes to +x

    def test_a_drawn_face_does_each_thing_with_the_right_part(self):
        face = drawn_face()
        moves = face_rows.drawn(face, 'hair')
        blink, speak, smile, gaze = (moves['ink'][k] for k in range(4))
        shut = face['ink'][:6] + blink[:6]
        self.assertLess(np.ptp(shut[:, 2]), 0.4 * np.ptp(face['ink'][:6, 2]))
        self.assertFalse(blink[6:].any() or speak[:6].any() or smile.any() or gaze[6:].any())
        self.assertTrue(np.allclose(face['ink'][6:] + speak[6:], story_face.dark(1) * (-1, -1, 1) + (0, 0, 1.40)), 'the dark part opens')
        self.assertTrue(np.allclose(face['terracotta-deep'] + moves['terracotta-deep'][1], story_face.open_smile() * (-1, -1, 1) + (0, 0, 1.40)), 'and the smile around it')
        self.assertTrue((moves['hair'][2][:2, 2] > 0).all() and not moves['hair'][2][2].any(), 'brows go up, and the back of the head stays')
        self.assertGreater(moves['terracotta-deep'][2][face['terracotta-deep'][:, 0].argmax(), 0], 0)
        self.assertFalse(moves['robe'].any())

    def test_a_mouth_with_other_points_is_refused(self):
        face = drawn_face()
        for changed in ({'terracotta-deep': face['terracotta-deep'][:-1]}, {'ink': face['ink'] - np.arange(len(face['ink']))[:, None] * (0, 1e-4, 0)}):
            with self.assertRaises(ValueError):
                face_rows.drawn({**face, **changed}, 'hair')

    def test_a_headband_stays_when_the_brows_go_up(self):
        face = drawn_face()
        band = {**face, 'brown': face['hair'] + (0, 0, 0.005)}
        moves = face_rows.drawn(band, 'hair')
        self.assertFalse(moves['brown'].any())
        self.assertTrue((moves['hair'][2][:2, 2] > 0).all())
        self.assertTrue((face_rows.drawn(band, 'brown')['brown'][2][:2, 2] > 0).all(), 'the merchant has brown hair')

    def test_the_rows_of_a_face_come_after_the_last_frame_and_only_once(self):
        frames, rows, points = 3, 2, looped.WIDE + 5
        picture = np.zeros((2 * frames * rows, looped.WIDE, 3), np.float32)
        moves = np.zeros((4, 2, 3))
        moves[1, 1] = (0.25, 0.5, 1)
        numbers = looped.numbers(points)[[3, looped.WIDE + 4]]
        out = face_rows.with_rows(face_rows.with_rows(picture, frames, rows, numbers, moves + 7), frames, rows, numbers, moves)
        self.assertEqual(len(out), (2 * frames + 4) * rows)
        self.assertEqual(out[(2 * frames + 1) * rows + 1, 4].tolist(), [0.25, -0.5, 1])
        self.assertEqual(np.count_nonzero(out), 3)

    def test_a_picture_reads_back(self):
        picture = np.random.default_rng(5).integers(-8, 8, (6, looped.WIDE, 3)) / 16
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, 'some.exr')
            looped.write_exr(path, picture)
            self.assertTrue(np.array_equal(looped.read_exr(path), picture))


class LoopTest(unittest.TestCase):
    def test_a_loop_closes(self):
        t = np.arange(150)
        drifting = np.stack([np.sin(t * 2 * np.pi / 40) + 0.004 * t], -1)[..., None]
        loop = looped.closed(drifting, 80, 40)
        self.assertEqual(len(loop), 80)
        steps = np.abs(np.diff(np.concatenate([loop, loop[:1]]), axis=0))
        self.assertLess(steps.max(), 0.18)

    def test_too_short_a_recording_is_refused(self):
        with self.assertRaises(ValueError):
            looped.closed(np.zeros((50, 1, 3)), 40, 20)

    def test_the_picture_holds_every_point(self):
        rng = np.random.default_rng(1)
        at = rng.normal(size=(3, looped.WIDE + 5, 3)).astype(np.float32)
        faces = rng.integers(0, at.shape[1], (4000, 3))
        rest, picture = looped.picture(at, faces)
        self.assertEqual(picture.shape, (3 * 2 * 2, looped.WIDE, 3))
        x, y = looped.numbers(at.shape[1])[-1].astype(int)
        self.assertTrue(np.allclose(rest[-1] + picture[2 * 4 + y, x], at[2, -1], atol=1e-5))
        self.assertAlmostEqual(np.linalg.norm(picture[2 * 4 + 2, 0]), 1, places=4)

    def test_the_picture_is_written_in_full(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, 'a.exr')
            looped.write_exr(path, np.zeros((4, 8, 3), np.float32))
            with open(path, 'rb') as f:
                raw = f.read()
            self.assertEqual(raw[:4], b'\x76\x2f\x31\x01')
            self.assertEqual(int.from_bytes(raw[-(8 + 48):-(4 + 48)], 'little'), 3)


if __name__ == '__main__':
    unittest.main()
