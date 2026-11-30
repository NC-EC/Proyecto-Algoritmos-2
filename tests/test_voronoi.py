import math
import random
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config
from voronoi import area, clip, contains, convex_hull, cross, is_convex, locate, voronoi_incremental

BOX3 = [(-3, -3), (3, -3), (3, 3), (-3, 3)]
EJEMPLO1 = [(-1, -1), (1, -1), (1, 1), (-1, 1), (0, 0)]
BOX6 = [(-6, -6), (6, -6), (6, 6), (-6, 6)]
EJEMPLO2 = [(0, 0), (-3, -2), (4, -5), (1, 4)]
VERTICES2 = [(17 / 46, -175 / 46), (-43 / 10, 16 / 5), (83 / 14, 9 / 14)]


def same_polygon(p, q):
    return {(round(x, 9), round(y, 9)) for x, y in p} == {(round(x, 9), round(y, 9)) for x, y in q}


class TestPieces(unittest.TestCase):
    def test_clip_square(self):
        square = [(0, 0), (2, 0), (2, 2), (0, 2)]
        self.assertTrue(same_polygon(clip(square, (0, 1), (2, 1)), [(0, 0), (1, 0), (1, 2), (0, 2)]))
        self.assertTrue(same_polygon(clip(square, (2, 1), (0, 1)), [(1, 0), (2, 0), (2, 2), (1, 2)]))

    def test_clip_keeps_counterclockwise(self):
        square = [(0, 0), (2, 0), (2, 2), (0, 2)]
        half = clip(square, (0, 0), (2, 2))
        self.assertGreater(cross(half[0], half[1], half[2]), 0)
        self.assertAlmostEqual(area(half), 2)

    def test_contains(self):
        square = [(0, 0), (2, 0), (2, 2), (0, 2)]
        self.assertTrue(contains(square, (1, 1)))
        self.assertTrue(contains(square, (2, 1)))
        self.assertFalse(contains(square, (2.1, 1)))
        self.assertFalse(contains(square, (-0.1, -0.1)))

    def test_area(self):
        self.assertEqual(area([(1, 5), (7, 8), (3, 10)]), 12)
        self.assertEqual(area([(1, 2), (5, 1), (8, 2), (6, 7), (3, 6)]), 26)
        self.assertEqual(area(BOX3), 36)

    def test_convex_hull(self):
        points = [(0, 0), (4, 0), (4, 4), (0, 4), (2, 2), (1, 3), (2, 0), (3, 1)]
        hull = convex_hull(points)
        self.assertTrue(same_polygon(hull, [(0, 0), (4, 0), (4, 4), (0, 4)]))
        self.assertTrue(is_convex(hull))
        hull = convex_hull([(3, 5), (0, 7), (4, 0), (7, 5), (1, 2), (8, 2), (11, 8)])
        self.assertEqual(hull[0], (4, 0))
        self.assertTrue(same_polygon(hull, [(4, 0), (8, 2), (11, 8), (0, 7), (1, 2)]))


class TestProfessorExamples(unittest.TestCase):
    def test_example1_diamond(self):
        regions, steps = voronoi_incremental(EJEMPLO1, BOX3)
        self.assertTrue(same_polygon(regions[4], [(-1, 0), (0, -1), (1, 0), (0, 1)]))
        self.assertAlmostEqual(area(regions[4]), 2)
        self.assertAlmostEqual(sum(area(r) for r in regions), 36)
        self.assertEqual([len(s) for s in steps], [1, 2, 3, 4, 5])
        self.assertEqual(steps[0], [BOX3])

    def test_example2_vertices(self):
        regions, _ = voronoi_incremental(EJEMPLO2, BOX6)
        for vertex in VERTICES2:
            touching = sum(any(math.dist(vertex, p) < 1e-9 for p in r) for r in regions)
            self.assertEqual(touching, 3, vertex)
        self.assertAlmostEqual(sum(area(r) for r in regions), 144)


class TestAgainstBruteForce(unittest.TestCase):
    def setUp(self):
        rng = random.Random(config.SEMILLA)
        self.box = [(0, 0), (1000, 0), (1000, 1000), (0, 1000)]
        self.sites = [(rng.uniform(0, 1000), rng.uniform(0, 1000)) for _ in range(40)]
        self.regions, self.steps = voronoi_incremental(self.sites, self.box)
        self.rng = rng

    def test_nearest_site(self):
        for _ in range(3000):
            v = (self.rng.uniform(0, 1000), self.rng.uniform(0, 1000))
            k = locate(self.regions, v)
            best = min(math.dist(v, s) for s in self.sites)
            self.assertAlmostEqual(math.dist(v, self.sites[k]), best, places=6)

    def test_partition(self):
        self.assertAlmostEqual(sum(area(r) for r in self.regions), 1e6, delta=1e-3)
        for site, region in zip(self.sites, self.regions):
            self.assertTrue(contains(region, site))
            self.assertTrue(is_convex(region))

    def test_steps(self):
        self.assertEqual(len(self.steps), len(self.sites))
        self.assertEqual(self.steps[-1], self.regions)
        for k, step in enumerate(self.steps):
            self.assertAlmostEqual(sum(area(r) for r in step), 1e6, delta=1e-3, msg=f"paso {k}")


if __name__ == "__main__":
    unittest.main()
