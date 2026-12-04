import math


class KDNode:
    def __init__(self, m=None, left=None, right=None, points=None):
        self.m = m
        self.left = left
        self.right = right
        self.points = points

    def is_leaf(self):
        return self.points is not None


def median(values):
    n = len(values)
    if n % 2 == 1:
        return values[n // 2]
    return (values[n // 2 - 1] + values[n // 2]) / 2


def build_kd_tree(points, depth=0):
    if len(points) == 1:
        return KDNode(points=list(points))

    axis = depth % 2
    m = median(sorted(p[axis] for p in points))

    points_left = [p for p in points if p[axis] <= m]
    points_right = [p for p in points if p[axis] > m]

    if not points_right:
        return KDNode(points=list(points))

    v_left = build_kd_tree(points_left, depth + 1)
    v_right = build_kd_tree(points_right, depth + 1)
    return KDNode(m=m, left=v_left, right=v_right)


def tree_stats(node, depth=0):
    if node.is_leaf():
        return depth, 1, int(len(node.points) > 1)
    h1, l1, mp1 = tree_stats(node.left, depth + 1)
    h2, l2, mp2 = tree_stats(node.right, depth + 1)
    return max(h1, h2), l1 + l2, mp1 + mp2


def _inside(p, region):
    xmin, xmax, ymin, ymax = region
    return xmin <= p[0] <= xmax and ymin <= p[1] <= ymax


def _intersects(region, cell):
    return not (region[1] < cell[0] or region[0] > cell[1] or region[3] < cell[2] or region[2] > cell[3])


def search_kd_tree(node, region, depth=0, cell=(-math.inf, math.inf, -math.inf, math.inf), found=None):
    if found is None:
        found = []

    if node.is_leaf():
        for p in node.points:
            if _inside(p, region):
                found.append(p)
        return found

    xmin, xmax, ymin, ymax = cell
    if depth % 2 == 0:
        cell_left, cell_right = (xmin, node.m, ymin, ymax), (node.m, xmax, ymin, ymax)
    else:
        cell_left, cell_right = (xmin, xmax, ymin, node.m), (xmin, xmax, node.m, ymax)

    if _intersects(region, cell_left):
        search_kd_tree(node.left, region, depth + 1, cell_left, found)
    if _intersects(region, cell_right):
        search_kd_tree(node.right, region, depth + 1, cell_right, found)
    return found


def nearest_neighbor(root, q):
    best = [None, math.inf]
    visited = [0]

    def _search(node, depth):
        visited[0] += 1
        if node.is_leaf():
            for p in node.points:
                d2 = (p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2
                if d2 < best[1]:
                    best[0], best[1] = p, d2
            return

        axis = depth % 2
        if q[axis] <= node.m:
            near, far = node.left, node.right
        else:
            near, far = node.right, node.left

        _search(near, depth + 1)
        if (q[axis] - node.m) ** 2 <= best[1]:
            _search(far, depth + 1)

    _search(root, 0)
    return best[0], math.sqrt(best[1]), visited[0]


def exhaustive_nearest(points, q):
    best, best_d2 = None, math.inf
    for p in points:
        d2 = (p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2
        if d2 < best_d2:
            best, best_d2 = p, d2
    return best, math.sqrt(best_d2)


if __name__ == "__main__":
    example = [(3, 12, "p1"), (2, 4, "p2"), (4, 6, "p3"), (6, 10, "p4"), (10, 13, "p5"),
               (8, 7, "p6"), (11, 10, "p7"), (14, 3, "p8"), (10, 1, "p9")]
    root = build_kd_tree(example)

    def show(node, depth=0, label="raíz"):
        indent = "    " * depth
        if node.is_leaf():
            print(f"{indent}{label}: hoja {[p[2] for p in node.points]}")
        else:
            line = "x" if depth % 2 == 0 else "y"
            print(f"{indent}{label}: {line} = {node.m:g}")
            show(node.left, depth + 1, "izq" if depth % 2 == 0 else "abajo")
            show(node.right, depth + 1, "der" if depth % 2 == 0 else "arriba")

    print("Árbol KD del ejemplo del OneNote:")
    show(root)

    region = (4, 9, 6, 11)
    print(f"\nPuntos en x ∈ [4, 9], y ∈ [6, 11]: {sorted(p[2] for p in search_kd_tree(root, region))}")

    q = (7, 8)
    p, d, visited = nearest_neighbor(root, q)
    print(f"Vecino más cercano a {q}: {p[2]} a {d:.3f} (nodos visitados: {visited})")
