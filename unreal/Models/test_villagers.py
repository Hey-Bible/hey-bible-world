"""Tests for the people of Bethlehem: that nobody walks through a wall, up a bank or into somebody else. Run them like test_models.py."""
import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import crowd  # noqa: E402
import journey  # noqa: E402
import villagers  # noqa: E402
from cast import things  # noqa: E402
from cast.crowd import BEASTS, PEOPLE, THINGS  # noqa: E402

BY_A_WALL = ('sit', 'still')  # these belong at a wall


class ThingTest(unittest.TestCase):
    def test_the_trough_is_one_closed_piece(self):
        points, faces = things.trough()
        edges = [(a, b) for face in faces for a, b in zip(face, face[1:] + face[:1])]
        self.assertEqual(len(edges), len(set(edges)))
        self.assertEqual({(b, a) for a, b in edges}, set(edges))
        at = np.array(points)
        volume = sum(np.dot(at[f[0]], np.cross(at[f[k]], at[f[k + 1]])) / 6 for f in faces for k in (1, 2))
        self.assertAlmostEqual(volume, 1.30 * 0.52 * 0.44 - 1.10 * 0.34 * 0.28)  # and its faces look outward

    def test_nobody_at_the_well_stands_in_the_trough(self):
        points, _ = things.well()['trough'][0]
        x, y = np.array(points[:4])[:, :2].T  # its outline on the ground, in the model, which looks along -y
        a = np.radians(villagers.WELL_LOOKS)
        corners = villagers.WELL + np.stack([-x * np.cos(a) - y * np.sin(a), x * np.sin(a) - y * np.cos(a)], -1)  # as Placed() in HbwCrowd.cpp turns it
        share = np.linspace(0, 1, 131)[:, None]
        outline = np.concatenate([one + share * (other - one) for one, other in zip(corners, np.roll(corners, -1, 0))])
        for way, model in villagers.AT_WELL:
            at = villagers.around(villagers.WELL, way, villagers.AT_WELL_M)
            self.assertGreater(np.linalg.norm(outline - at, axis=1).min(), crowd.BODY_M, (way, model))


class LaneTest(unittest.TestCase):
    def test_the_way_goes_around_what_costs_much(self):
        cost = np.ones((9, 9))
        cost[4, :8] = 400
        path = villagers.walk(cost, (0, 0), (8, 0))
        self.assertEqual((path[0], path[-1]), ((0, 0), (8, 0)))
        self.assertIn((4, 8), path)

    def test_a_lane_goes_there_on_the_right_and_comes_back(self):
        path, long = villagers.there_and_back(np.stack([np.arange(21.0), np.zeros(21)], -1), 1.0)
        self.assertLess(path[5, 1], 0)  # to the east, the right side is the south
        self.assertAlmostEqual(long, 40 + 2 * np.pi, delta=0.2)
        self.assertLess(np.linalg.norm(np.diff(np.concatenate([path, path[:1]]), axis=0), axis=1).max(), 0.6)


@unittest.skipUnless(os.path.exists(os.path.join(journey.DATA, 'layout.json')), 'journey.py has not made the land')
class VillageTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.village = villagers.load()
        cls.rounds, cls.people = villagers.people(cls.village)
        cls.lines = {(p['round'], p['aside']): crowd.beside(np.array(cls.rounds[p['round']]['points']), p['aside']) for p in cls.people if 'round' in p}
        cls.stand = [p for p in cls.people if 'at' in p]
        cls.at = np.array([p['at'][:2] for p in cls.stand])

    def test_everybody_has_a_recording(self):
        known = PEOPLE | BEASTS | THINGS
        for p in self.people:
            who, clip = p['model'].split('_')
            self.assertIn(clip, known[who])

    def test_nobody_walks_into_a_wall_or_up_a_bank(self):
        for (k, aside), line in self.lines.items():
            name = self.rounds[k]['name']
            self.assertGreater(self.village.free(*line.T).min(), crowd.BODY_M, name)
            rise = np.abs(np.diff(self.village.ground(*line.T))) / np.linalg.norm(np.diff(line, axis=0), axis=1)
            self.assertLess(rise.max(), 0.5, name)

    def test_who_stands_is_clear_of_the_walls(self):
        for p, free in zip(self.stand, self.village.free(*self.at.T)):
            self.assertGreater(free, 0.15 if p['model'].endswith(BY_A_WALL) else crowd.BODY_M, p)

    def test_who_walks_does_not_meet_who_stands(self):
        wide = np.array([{'well': 1.6, 'donkey': 1.0, 'sheep': 0.7}.get(p['model'].split('_')[0], 0.35) for p in self.stand])
        for (k, _), line in self.lines.items():
            spare = np.linalg.norm(line[:, None] - self.at[None], axis=2).min(axis=0) - wide - crowd.BODY_M
            self.assertGreater(spare.min(), 0, f'{self.rounds[k]["name"]}, {self.stand[spare.argmin()]}')

    def test_lanes_do_not_cross_and_do_not_touch_themselves(self):
        for (k, a), one in self.lines.items():
            for (j, b), other in self.lines.items():
                if j > k:
                    self.assertGreater(np.linalg.norm(one[:, None] - other[None], axis=2).min(), 2 * crowd.BODY_M, (self.rounds[k]['name'], self.rounds[j]['name']))
            n = len(one)
            apart = np.abs(np.arange(n)[:, None] - np.arange(n)[None])
            apart = np.minimum(apart, n - apart)
            near = np.linalg.norm(one[:, None] - one[None], axis=2)
            self.assertGreater(near[apart > 8].min(), 0.9, self.rounds[k]['name'])

    def test_who_shares_a_lane_keeps_apart(self):
        for k, way in enumerate(self.rounds):
            along = sorted({round(along * way['long'], 2) for name, along, _, _ in villagers.WALKS if name == way['name']})
            self.assertGreater(np.diff([*along, along[0] + way['long']]).min(), 1.5, self.rounds[k]['name'])

    def test_who_sits_has_a_house_behind(self):
        sit = [p for p in self.stand if p['model'].endswith('_sit')]
        self.assertGreater(len(sit), 8)
        for p in sit:
            a = np.radians(p['looks'])
            back = np.array(p['at'][:2]) - 0.8 * np.array([np.sin(a), np.cos(a)])
            self.assertLess(self.village.free(*back), 0, p)

    def test_the_well_stands_on_level_ground(self):
        ring = villagers.WELL + 1.2 * np.stack([np.cos(np.arange(0, 6.3, 0.3)), np.sin(np.arange(0, 6.3, 0.3))], -1)
        self.assertLess(np.ptp(self.village.ground(*ring.T)), 0.4)


if __name__ == '__main__':
    unittest.main()
