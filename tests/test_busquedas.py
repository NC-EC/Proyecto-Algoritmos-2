#------------------------------------------------------------------------------------------------------------------
#   Pruebas de la Fase 2: heurística, optimalidad de UCS y A*, bidireccional y límite de tiempo.
#------------------------------------------------------------------------------------------------------------------

#------------------------------------------------------------------------------------------------------------------
#   Imports
#------------------------------------------------------------------------------------------------------------------
import random
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import osmnx as ox

from busquedas import MapSearchProblem, run, haversine, path_stats, max_speed

#------------------------------------------------------------------------------------------------------------------
#   Datos de prueba
#------------------------------------------------------------------------------------------------------------------
def grid_graph(n, seed):
    # Rejilla con calles de uno y dos sentidos; cada arista mide al menos su línea recta
    rnd = random.Random(seed)
    coords = {}
    for i in range(n):
        for j in range(n):
            coords[i * n + j] = (13.69 + i * 0.002 + rnd.uniform(-0.0004, 0.0004),
                                 -89.22 + j * 0.002 + rnd.uniform(-0.0004, 0.0004))
    adj = {v: [] for v in coords}
    adj_inv = {v: [] for v in coords}

    def add(u, v):
        length = haversine(*coords[u], *coords[v]) * rnd.uniform(1.0, 1.5)
        t = length / rnd.uniform(5, 20)
        adj[u].append((v, length, t))
        adj_inv[v].append((u, length, t))

    for i in range(n):
        for j in range(n):
            u = i * n + j
            for v in ([u + 1] if j < n - 1 else []) + ([u + n] if i < n - 1 else []):
                r = rnd.random()
                if r < 0.7:
                    add(u, v)
                    add(v, u)
                elif r < 0.85:
                    add(u, v)
                else:
                    add(v, u)
    return adj, adj_inv, coords


def valid_path(adj, path, s, g):
    if path[0] != s or path[-1] != g:
        return False
    return all(any(w == v for w, _, _ in adj[u]) for u, v in zip(path, path[1:]))

#------------------------------------------------------------------------------------------------------------------
#   Pruebas
#------------------------------------------------------------------------------------------------------------------
class TestHeuristic(unittest.TestCase):

    def test_great_circle(self):
        rnd = random.Random(2026)
        for _ in range(200):
            lat1, lat2 = rnd.uniform(13.6, 13.8), rnd.uniform(13.6, 13.8)
            lon1, lon2 = rnd.uniform(-89.3, -89.1), rnd.uniform(-89.3, -89.1)
            self.assertAlmostEqual(haversine(lat1, lon1, lat2, lon2),
                                   ox.distance.great_circle(lat1, lon1, lat2, lon2), delta=1e-6)

    def test_admissible(self):
        # h(s) <= costo óptimo (UCS)
        adj, adj_inv, coords = grid_graph(6, 1)
        for s in range(0, 36, 5):
            p = MapSearchProblem(s, 35, adj, coords)
            r = run("UCS", p)
            if r["path"]:
                self.assertLessEqual(p.heuristic(s), path_stats(adj, r["path"])[0] + 1e-9)


class TestOptimality(unittest.TestCase):

    def test_ucs_astar_cost(self):
        adj, adj_inv, coords = grid_graph(8, 7)
        vmax = max_speed(adj)
        rnd = random.Random(3)
        for _ in range(30):
            s, g = rnd.sample(list(adj), 2)
            for w, k in (("length", 0), ("travel_time", 1)):
                p = MapSearchProblem(s, g, adj, coords, weight=w, vmax=vmax)
                ucs, a = run("UCS", p), run("A*", p)
                self.assertEqual(ucs["path"] is None, a["path"] is None)
                if ucs["path"]:
                    self.assertAlmostEqual(path_stats(adj, ucs["path"])[k], path_stats(adj, a["path"])[k], places=6)

    def test_astar_expands_less(self):
        adj, adj_inv, coords = grid_graph(10, 4)
        p = MapSearchProblem(0, 99, adj, coords)
        self.assertLessEqual(run("A*", p)["expanded"], run("UCS", p)["expanded"])


class TestBidirectional(unittest.TestCase):

    def test_slides_example(self):
        # Ejemplo 3 de las diapositivas: A, D, F
        suc = {"A": "BCD", "B": "D", "C": "E", "D": "ACF", "E": "DG", "F": "BG", "G": ""}
        coords = {v: (13.69, -89.22) for v in suc}
        adj = {u: [(v, 1, 1) for v in suc[u]] for u in suc}
        adj_inv = {v: [] for v in suc}
        for u in suc:
            for v in suc[u]:
                adj_inv[v].append((u, 1, 1))
        p = MapSearchProblem("A", "F", adj, coords, adj_inv=adj_inv)
        self.assertEqual(run("Bidireccional", p)["path"], ["A", "D", "F"])
        self.assertEqual(run("BFS", p)["path"], ["A", "D", "F"])

    def test_hand_example(self):
        # Por capas gana 0, 4, 3 aunque mida más
        coords = {i: (13.69, -89.22 + i * 0.001) for i in range(5)}
        adj = {0: [(1, 100, 10), (4, 500, 50)], 1: [(2, 100, 10)], 2: [(3, 100, 10)], 3: [], 4: [(3, 500, 50)]}
        adj_inv = {v: [] for v in adj}
        for u in adj:
            for v, length, t in adj[u]:
                adj_inv[v].append((u, length, t))
        p = MapSearchProblem(0, 3, adj, coords, adj_inv=adj_inv)
        self.assertEqual(run("Bidireccional", p)["path"], [0, 4, 3])
        self.assertEqual(run("BFS", p)["path"], [0, 4, 3])

    def test_one_way(self):
        # De 2 a 0 no hay ruta
        coords = {i: (13.69, -89.22 + i * 0.001) for i in range(3)}
        adj = {0: [(1, 100, 10)], 1: [(2, 100, 10)], 2: []}
        adj_inv = {0: [], 1: [(0, 100, 10)], 2: [(1, 100, 10)]}
        self.assertEqual(run("Bidireccional", MapSearchProblem(0, 2, adj, coords, adj_inv=adj_inv))["path"],
                         [0, 1, 2])
        self.assertIsNone(run("Bidireccional", MapSearchProblem(2, 0, adj, coords, adj_inv=adj_inv))["path"])

    def test_same_edges_as_bfs(self):
        adj, adj_inv, coords = grid_graph(8, 11)
        rnd = random.Random(5)
        for _ in range(40):
            s, g = rnd.sample(list(adj), 2)
            p = MapSearchProblem(s, g, adj, coords, adj_inv=adj_inv)
            b, bfs = run("Bidireccional", p), run("BFS", p)
            self.assertEqual(b["path"] is None, bfs["path"] is None)
            if b["path"]:
                self.assertTrue(valid_path(adj, b["path"], s, g))
                self.assertEqual(len(b["path"]), len(bfs["path"]))


class TestTimeout(unittest.TestCase):

    def test_timeout(self):
        adj, adj_inv, coords = grid_graph(6, 2)
        for name in ("BFS", "Bidireccional"):
            r = run(name, MapSearchProblem(0, 35, adj, coords, adj_inv=adj_inv, limit=-1))
            self.assertFalse(r["done"])
            self.assertIsNone(r["path"])


class TestAll(unittest.TestCase):

    def test_all_valid(self):
        adj, adj_inv, coords = grid_graph(6, 9)
        p = MapSearchProblem(0, 35, adj, coords, adj_inv=adj_inv)
        for name in ("BFS", "DFS", "UCS", "IDDFS", "Bidireccional", "Greedy", "A*"):
            r = run(name, p)
            self.assertTrue(r["done"], name)
            self.assertTrue(valid_path(adj, r["path"], 0, 35), name)
            self.assertGreater(r["expanded"], 0, name)


if __name__ == "__main__":
    unittest.main()

#------------------------------------------------------------------------------------------------------------------
#   End of file
#------------------------------------------------------------------------------------------------------------------
