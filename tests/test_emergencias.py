import math
import random
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config
from emergencias import HOSPITALES_PATH, reverse_dijkstra

EDGES = [("A", "B", 1), ("B", "C", 1), ("A", "C", 5), ("C", "A", 1)]
ADJ_INV = {"A": [], "B": [], "C": []}
for u, v, w in EDGES:
    ADJ_INV[v].append((u, w, w))


class TestReverseDijkstra(unittest.TestCase):
    def test_one_source(self):
        dist, owner = reverse_dijkstra(ADJ_INV, ["C"])
        self.assertEqual(dist, {"A": 2, "B": 1, "C": 0})
        self.assertEqual(set(owner.values()), {"C"})

    def test_direction_matters(self):
        dist, _ = reverse_dijkstra(ADJ_INV, ["A"])
        self.assertEqual(dist["C"], 1)
        self.assertEqual(dist["B"], 2)

    def test_two_sources(self):
        dist, owner = reverse_dijkstra(ADJ_INV, ["A", "C"])
        self.assertEqual(owner["B"], "C")
        self.assertEqual(dist, {"A": 0, "B": 1, "C": 0})


@unittest.skipUnless(config.GRAFO_PROJ_PATH.exists() and HOSPITALES_PATH.exists(),
                     "Faltan el mapa o resultados/hospitales.csv (corre python emergencias.py)")


class TestRealMap(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from emergencias import load_service
        cls.service = load_service()
        cls.rng = random.Random(config.SEMILLA)

    def test_region_is_nearest_hospital(self):
        from emergencias import emergency_route
        from kdtree import exhaustive_nearest
        s = self.service
        edges = {(u, v) for u in s["adj"] for v, _, _ in s["adj"][u]}
        xs, ys = [p[0] for p in s["hull"]], [p[1] for p in s["hull"]]
        checked = 0
        while checked < 100:
            x, y = self.rng.uniform(min(xs), max(xs)), self.rng.uniform(min(ys), max(ys))
            lon, lat = s["to_latlon"].transform(x, y)
            r = emergency_route(s, lat, lon, "A*")
            if r is None:
                continue
            best = min(math.dist((x, y), site) for site in s["sites"])
            self.assertAlmostEqual(math.dist((x, y), s["sites"][r["hospital"]]), best, places=6)
            self.assertEqual(r["origen"], exhaustive_nearest(s["points"], (x, y))[0][2])
            self.assertEqual(r["ruta"][-1], s["hospitals"][r["hospital"]]["vertice"])
            self.assertTrue(all((u, v) in edges for u, v in zip(r["ruta"], r["ruta"][1:])))
            checked += 1

    def test_multi_source(self):
        s = self.service
        sources = [h["vertice"] for h in s["hospitals"]]
        dist_all, _ = reverse_dijkstra(s["adj_inv"], sources)
        single = [reverse_dijkstra(s["adj_inv"], [v])[0] for v in sources]
        for v in self.rng.sample(list(s["adj"]), 500):
            self.assertAlmostEqual(dist_all[v], min(d[v] for d in single), places=6)


if __name__ == "__main__":
    unittest.main()
