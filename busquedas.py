#------------------------------------------------------------------------------------------------------------------
#   Fase 2: el mapa como problema de búsqueda (SimpleAI), heurística y búsqueda bidireccional propia.
#------------------------------------------------------------------------------------------------------------------

#------------------------------------------------------------------------------------------------------------------
#   Imports
#------------------------------------------------------------------------------------------------------------------
import math
import time
from collections import deque

from simpleai.search import (SearchProblem, breadth_first, depth_first, uniform_cost,
                             iterative_limited_depth_first, greedy, astar)

import config

EARTH_R = 6371009       # Mismo radio que ox.distance.great_circle


class Timeout(Exception):
    pass

#------------------------------------------------------------------------------------------------------------------
#   Map data
#------------------------------------------------------------------------------------------------------------------
def haversine(lat1, lon1, lat2, lon2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_R * math.asin(math.sqrt(min(a, 1.0)))


def get_coords(G):
    return {n: (d["y"], d["x"]) for n, d in G.nodes(data=True)}


def max_speed(adj):
    v = 0
    for u in adj:
        for _, length, t in adj[u]:
            if t > 0:
                v = max(v, length / t)
    return v


def path_stats(adj, path):
    # Metros, segundos y aristas de una ruta
    meters, seconds = 0, 0
    for u, v in zip(path, path[1:]):
        for w, length, t in adj[u]:
            if w == v:
                meters += length
                seconds += t
                break
    return meters, seconds, len(path) - 1

#------------------------------------------------------------------------------------------------------------------
#   Search problem
#------------------------------------------------------------------------------------------------------------------
class MapSearchProblem(SearchProblem):

    def __init__(self, start, goal, adj, coords, adj_inv=None, weight="length", vmax=None,
                 limit=config.LIMITE_BUSQUEDA_S):
        super().__init__(initial_state=start)
        self.goal = goal
        self.adj = adj
        self.adj_inv = adj_inv
        self.coords = coords
        self.k = 1 if weight == "length" else 2
        self.vmax = vmax
        self.limit = limit
        self.reset()

    def reset(self):
        self.expanded = 0
        self.explored = []
        self.t0 = time.perf_counter()

    def check_time(self):
        if time.perf_counter() - self.t0 > self.limit:
            raise Timeout()

    def actions(self, state):
        # Se llama una vez por nodo expandido
        self.check_time()
        self.expanded += 1
        self.explored.append(state)
        return [v for v, _, _ in self.adj[state]]

    def result(self, state, action):
        return action

    def is_goal(self, state):
        return state == self.goal

    def cost(self, state, action, state2):
        for v, length, t in self.adj[state]:
            if v == state2:
                return length if self.k == 1 else t

    def heuristic(self, state):
        d = haversine(*self.coords[state], *self.coords[self.goal])
        return d if self.k == 1 else d / self.vmax

#------------------------------------------------------------------------------------------------------------------
#   Bidirectional search
#------------------------------------------------------------------------------------------------------------------
def expand(problem, queue, parents, other, nbrs):
    # Expande una capa; se marca y se guarda el padre al meter a la cola
    for _ in range(len(queue)):
        u = queue.popleft()
        problem.check_time()
        problem.expanded += 1
        problem.explored.append(u)
        for v, _, _ in nbrs[u]:
            if v not in parents:
                parents[v] = u
                if v in other:
                    return v
                queue.append(v)
    return None


def bidirectional(problem):
    s, g = problem.initial_state, problem.goal
    if s == g:
        return [s]
    pf, pb = {s: None}, {g: None}
    qf, qb = deque([s]), deque([g])

    while qf and qb:
        if len(qf) <= len(qb):
            m = expand(problem, qf, pf, pb, problem.adj)
        else:
            m = expand(problem, qb, pb, pf, problem.adj_inv)

        if m is not None:
            path = []
            n = m
            while n is not None:
                path.append(n)
                n = pf[n]
            path.reverse()
            n = pb[m]
            while n is not None:
                path.append(n)
                n = pb[n]
            return path
    return None

#------------------------------------------------------------------------------------------------------------------
#   Run
#------------------------------------------------------------------------------------------------------------------
ALGORITHMS = {
    "BFS": breadth_first,
    "DFS": depth_first,
    "UCS": uniform_cost,
    "IDDFS": iterative_limited_depth_first,
    "Bidireccional": bidirectional,
    "Greedy": greedy,
    "A*": astar,
}


def run(name, problem):
    problem.reset()
    t0 = time.perf_counter()
    try:
        if name == "Bidireccional":
            path = bidirectional(problem)
        else:
            node = ALGORITHMS[name](problem, graph_search=True)
            path = [s for _, s in node.path()] if node else None
        done = True
    except Timeout:
        path = None
        done = False
    t = time.perf_counter() - t0
    return {"path": path, "time": t, "done": done, "expanded": problem.expanded}

#------------------------------------------------------------------------------------------------------------------
#   End of file
#------------------------------------------------------------------------------------------------------------------
