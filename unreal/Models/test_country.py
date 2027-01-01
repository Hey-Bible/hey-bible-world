"""Tests for the land from Nazareth to Bethlehem. Run them like test_models.py."""
import json
import os
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import country  # noqa: E402
import journey  # noqa: E402

STOP = {'place': 'place.a', 'name': 'A', 'x': 40.0, 'y': -20.0, 'houses': 12, 'size_m': [90, 60]}


def make(folder, height, water=lambda x, y: 0 * x):
    """A 9 km square of land, written as `bun run unreal:journey` does, with one road running north to south."""
    n = 301
    x, y = np.meshgrid(-4500 + 30.0 * np.arange(n), 4500 - 30.0 * np.arange(n))
    (np.broadcast_to(height(x, y), x.shape) * 10).round().astype('<i2').tofile(os.path.join(folder, 'heights.i16'))
    water(x, y).astype(np.uint8).tofile(os.path.join(folder, 'water.u8'))
    info = {'rows': n, 'cols': n, 'spacingM': 30, 'west': -4500, 'north': 4500, 'steps_per_m': 10, 'waters': ['lake'],
            'roads': [{'id': 'hills', 'path': [[100, 4000], [100, -4000]]}], 'river': [[3000, 4000], [3000, -4000]], 'stops': [STOP], 'temple': [0, 0]}
    with open(os.path.join(folder, 'journey.json'), 'w') as f:
        json.dump(info, f)
    return country.Country(folder)


class CountryTest(unittest.TestCase):
    def land(self, height, **more):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        return make(root.name, height, **more)

    def test_heights_are_exact_on_a_slope(self):
        c = self.land(lambda x, y: 500 + 0.1 * x + 0.05 * y)
        x, y = np.array([12.0, -700.5]), np.array([33.0, 1234.0])
        for surface in (c.on_mesh, c.smooth):
            np.testing.assert_allclose(surface(x, y), 500 + 0.1 * x + 0.05 * y, atol=0.11)

    def test_open_water_is_flat(self):
        c = self.land(lambda x, y: np.where(x < -3000, -210 + (y % 7) / 5, 100), water=lambda x, y: x < -3000)
        self.assertEqual(np.ptp(c.h[c.water == 1]), 0)

    def test_a_patch_meets_the_country_at_its_rim(self):
        c = self.land(lambda x, y: 600 + 60 * np.sin(x / 400) * np.cos(y / 300))
        patch = country.Patch(c, STOP)
        self.assertEqual((patch.x0 % 30, patch.y0 % 30), (0, 0))
        s = np.linspace(-country.HALF_M, country.HALF_M, 500)
        for x, y in ((patch.x0 + s, patch.y0 + 0 * s + country.HALF_M), (patch.x0 + 0 * s - country.HALF_M, patch.y0 + s)):
            np.testing.assert_allclose(patch.ground(x, y)[0], c.on_mesh(x, y), atol=1e-6)

    def test_a_village_added_later_clears_its_own_ground_and_moves_nothing_else(self):
        c = self.land(lambda x, y: 600 + 0 * x)
        x = np.linspace(-1500, 1500, 400)
        items = journey.Items()
        items.put('olive_0', x, 0 * x - 20, 600.0, 0.0, 1.0)
        before = items.of['olive_0'][0]
        self.assertEqual(len(journey.off_later(c, items).of['olive_0'][0]), 400)
        c.info['stops'] = [{**STOP, 'seed': 3}]
        patch = country.Patch(c, c.info['stops'][0])
        kept = journey.off_later(c, items).of['olive_0'][0]
        near = np.abs(before[:, 0] - patch.x0) <= country.HALF_M + 4
        self.assertTrue(near.any())
        np.testing.assert_array_equal(kept, before[~near])

    def test_pieces_run_on_under_each_other(self):
        c = self.land(lambda x, y: 600 + 0 * x)
        patch = country.Patch(c, STOP)
        axis, x, y, (h, *_) = journey.patch_ground(patch)
        self.assertEqual(axis[-1], country.HALF_M + 150)
        self.assertAlmostEqual(h[0, 0], 600 - country.TUCK_M[-1])
        under = journey.tuck_under(c)
        i, j = round((c.north - patch.y0) / 30), round((patch.x0 - c.west) / 30)
        n = country.HALF_M // 30
        self.assertEqual((under[i, j], under[i, j - n], under[i, j - n - 1]), (country.TUCK_M[-1], 0, 0))

    def test_staging_moves_the_ground_only_a_little(self):
        c = self.land(lambda x, y: 600 + 0.2 * x)
        patch = country.Patch(c, STOP)
        x, y = np.meshgrid(np.linspace(-500, 500, 120), np.linspace(-500, 500, 120))
        self.assertLess(np.abs(patch.ground(x, y)[0] - c.smooth(x, y)).max(), 3.5)

    def test_distance_to_path_matches_the_slow_way(self):
        rng = np.random.default_rng(1)
        path = country.resample(np.array([[0, 0], [300, 100], [320, 500]], float), 1.0)
        x, y = rng.uniform(-200, 500, (2, 3000))
        slow = np.hypot(x[:, None] - path[:, 0], y[:, None] - path[:, 1]).min(1)
        fast = country.distance_to_path(x, y, path, 50.0)
        np.testing.assert_allclose(fast[slow < 50], slow[slow < 50])
        self.assertTrue(np.all(np.isinf(fast[slow > 50])))

    def test_the_desert_is_where_it_should_be(self):
        # Metres from Bethlehem, and height: Jericho, the hills east of Jerusalem, then Nazareth, Bethlehem, Beth-shan.
        dry = country.dryness([21600, 14000, 8500, 0, 27900], [16400, 10000, 111000, 0, 88900], [-225, 250, 348, 770, -130])
        self.assertTrue(np.all(dry[:2] > 0.8), dry)
        self.assertTrue(np.all(dry[2:] < 0.1), dry)

    def test_a_road_lies_just_above_the_land(self):
        c = self.land(lambda x, y: 600 + 40 * np.sin(x / 200) * np.cos(y / 150))
        path = c.roads['hills']
        x, y, h, mask = journey.ribbon(c, path, 3.0, 1.0, 0.4)
        above = h - c.on_mesh(x, y)
        np.testing.assert_allclose(above[mask == 1], 0.4)
        np.testing.assert_allclose(above[mask == 0], 0)

    def test_the_river_never_runs_uphill_and_lies_in_its_bed(self):
        land = self.land(lambda x, y: 50 + y / 200 + 4 * np.sin(y / 90) + 0 * x)
        self.assertLessEqual(np.diff(land.river_h).max(), 1e-9)
        self.assertTrue((land.on_mesh(land.river[:, 0], land.river[:, 1]) < land.river_h).mean() > 0.95)

    def test_houses_keep_off_the_road_and_stand_on_the_ground(self):
        c = self.land(lambda x, y: 600 + 0.1 * y)
        patch, items = country.Patch(c, STOP), journey.Items()
        ground = journey.patch_ground(patch)
        journey.furnish(c, patch, ground, items, np.random.default_rng(1))
        houses = np.concatenate([np.array(v) for k, v in items.done().items() if k.startswith('house')])
        self.assertEqual(len(houses), 12)
        self.assertGreater(patch.on_track(houses[:, 0], houses[:, 1]).min(), 4)
        np.testing.assert_allclose(houses[:, 2], patch.ground(houses[:, 0], houses[:, 1])[0], atol=0.6)


if __name__ == '__main__':
    unittest.main()
