from functools import cmp_to_key

EPS = 1e-6


def cross(o, a, b):
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def convex_hull(points):
    p0 = min(points, key=lambda p: (p[1], p[0]))

    def compare(a, b):
        c = cross(p0, a, b)
        if c != 0:
            return -1 if c > 0 else 1
        return -1 if (a[0] - p0[0]) ** 2 + (a[1] - p0[1]) ** 2 < (b[0] - p0[0]) ** 2 + (b[1] - p0[1]) ** 2 else 1

    stack = [p0]
    for p in sorted((p for p in set(points) if p != p0), key=cmp_to_key(compare)):
        while len(stack) >= 2 and cross(stack[-2], stack[-1], p) <= 0:
            stack.pop()
        stack.append(p)
    return stack


def clip(polygon, p, q):
    mx, my = (p[0] + q[0]) / 2, (p[1] + q[1]) / 2
    dx, dy = q[0] - p[0], q[1] - p[1]

    def side(v):
        return (v[0] - mx) * dx + (v[1] - my) * dy

    result = []
    for i in range(len(polygon)):
        a, b = polygon[i], polygon[(i + 1) % len(polygon)]
        sa, sb = side(a), side(b)
        if sa <= 0:
            result.append(a)
        if sa * sb < 0:
            t = sa / (sa - sb)
            result.append((a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]) ))
    return result


def voronoi_incremental(sites, boundary):
    regions, steps = [], []
    for i, p in enumerate(sites):
        new_region = list(boundary)
        for q in sites[:i]:
            new_region = clip(new_region, p, q)
        regions = [clip(region, sites[j], p) for j, region in enumerate(regions)]
        regions.append(new_region)
        steps.append([list(r) for r in regions])
    return regions, steps


def contains(polygon, v):
    n = len(polygon)
    return n > 2 and all(cross(polygon[i], polygon[(i + 1) % n], v) >= -EPS for i in range(n))


def locate(regions, v):
    for i, region in enumerate(regions):
        if contains(region, v):
            return i
    return None


def area(polygon):
    n = len(polygon)
    return abs(sum(polygon[i][0] * polygon[(i + 1) % n][1] - polygon[(i + 1) % n][0] * polygon[i][1] for i in range(n))) / 2


def is_convex(polygon):
    n = len(polygon)
    return all(cross(polygon[i], polygon[(i + 1) % n], polygon[(i + 2) % n]) >= -EPS for i in range(n))


if __name__ == "__main__":
    sites = [(-1, -1), (1, -1), (1, 1), (-1, 1), (0, 0)]
    box = [(-3, -3), (3, -3), (3, 3), (-3, 3)]
    regions, steps = voronoi_incremental(sites, box)
    for s, r in zip(sites, regions):
        print(f"Región de {s}: {[(round(x, 3), round(y, 3)) for x, y in r]}  área = {area(r):g}")
    print(f"Suma de áreas = {sum(area(r) for r in regions):g} (recuadro = {area(box):g})")
    print(f"(0.2, 0.3) está en la región de {sites[locate(regions, (0.2, 0.3))]}")
