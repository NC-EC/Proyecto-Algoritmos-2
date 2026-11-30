import gc
import math
import random
import statistics
import time

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
from matplotlib.patches import Polygon as MplPolygon
from simpleai.search import uniform_cost

import config
from busquedas import MapSearchProblem
from componente1_kdtree import write_csv
from emergencias import ALGORITMO_POR_DEFECTO, emergency_route, load_service, plan_route, reverse_dijkstra
from kdtree import nearest_neighbor
from voronoi import area, contains, is_convex, locate, voronoi_incremental

N_VALIDACION = 10_000
N_TIEMPOS = 100
REPS_VORONOI = 5
SEPARACION_FRONTERA_M = 30
EJEMPLOS = [
    ("Catedral Metropolitana", 13.69852, -89.19108),
    ("Metrocentro", 13.70607, -89.21162),
    ("Estadio Cuscatlán", 13.68113, -89.22235),
    ("Universidad de El Salvador", 13.71938, -89.20292),
    ("Plaza Mundo Soyapango", 13.69834, -89.15025),
]
COLORES = plt.get_cmap("tab20").colors


class NearestHospitalProblem(MapSearchProblem):
    def __init__(self, adj, coords, origin, goals):
        super().__init__(origin, origin, adj, coords)
        self.goals = goals

    def is_goal(self, state):
        return state in self.goals


def random_points(hull, n, rng):
    xs, ys = [p[0] for p in hull], [p[1] for p in hull]
    points = []
    while len(points) < n:
        v = (rng.uniform(min(xs), max(xs)), rng.uniform(min(ys), max(ys)))
        if contains(hull, v):
            points.append(v)
    return points


def mean_sd(values):
    return statistics.mean(values), statistics.stdev(values) if len(values) > 1 else 0.0


def build_and_validate(service, rng):
    sites, hull, regions = service["sites"], service["hull"], service["regions"]
    times = []
    for _ in range(REPS_VORONOI):
        t0 = time.perf_counter()
        voronoi_incremental(sites, hull)
        times.append(time.perf_counter() - t0)
    t_mean, t_sd = mean_sd(times)

    points = random_points(hull, N_VALIDACION, rng)
    same = overlaps = 0
    for v in points:
        k = locate(regions, v)
        nearest = min(range(len(sites)), key=lambda i: math.dist(v, sites[i]))
        same += k is not None and math.isclose(math.dist(v, sites[k]), math.dist(v, sites[nearest]), abs_tol=1e-6)
        overlaps += sum(contains(r, v) for r in regions) > 1
    own = sum(contains(regions[i], s) for i, s in enumerate(sites))
    total_area, hull_area = sum(area(r) for r in regions), area(hull)
    convex = sum(is_convex(r) for r in regions)

    n = len(sites)
    return [
        {"prueba": "Tiempo de construcción (s)", "resultado": f"{t_mean:.4f} ± {t_sd:.4f}",
         "detalle": f"{n} sitios, {REPS_VORONOI} repeticiones, casco de {len(hull)} vértices"},
        {"prueba": "Puntos en la región del hospital más cercano", "resultado": f"{100 * same / len(points):.2f} %",
         "detalle": f"{same:,} de {len(points):,} puntos aleatorios contra fuerza bruta"},
        {"prueba": "Puntos en más de una región", "resultado": overlaps, "detalle": "fronteras incluidas"},
        {"prueba": "Hospitales dentro de su propia región", "resultado": f"{own} de {n}", "detalle": ""},
        {"prueba": "Suma de áreas contra área del casco", "resultado": f"{total_area / 1e6:.4f} km²",
         "detalle": f"casco {hull_area / 1e6:.4f} km², error relativo {abs(total_area - hull_area) / hull_area:.1e}"},
        {"prueba": "Regiones convexas", "resultado": f"{convex} de {n}", "detalle": ""},
    ]


def coverage(service):
    rows, worst = [], None
    for h, site, region in zip(service["hospitals"], service["sites"], service["regions"]):
        far = max(region, key=lambda v: math.dist(v, site))
        d = math.dist(far, site)
        rows.append({"hospital": h["nombre"], "tipo": h["tipo"], "area_km2": round(area(region) / 1e6, 3),
                     "vertices_region": len(region), "punto_mas_lejano_m": round(d)})
        if worst is None or d > worst[1]:
            worst = (far, d, h["nombre"])
    rows.sort(key=lambda r: -r["area_km2"])
    return rows, worst


def border_example(service, k):
    region = service["regions"][k]
    for a, b in zip(region, region[1:] + region[:1]):
        mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
        nx, ny = b[1] - a[1], a[0] - b[0]
        norm = math.hypot(nx, ny)
        inside = (mx - nx / norm * SEPARACION_FRONTERA_M, my - ny / norm * SEPARACION_FRONTERA_M)
        outside = (mx + nx / norm * SEPARACION_FRONTERA_M, my + ny / norm * SEPARACION_FRONTERA_M)
        j = locate(service["regions"], outside)
        if j is not None and j != k:
            return [inside, outside]
    return []


def examples(service, road):
    dist_to, nearest_road = road
    locations = list(EJEMPLOS)
    x, y = service["to_utm"].transform(EJEMPLOS[0][2], EJEMPLOS[0][1])
    for i, (bx, by) in enumerate(border_example(service, locate(service["regions"], (x, y)))):
        lon, lat = service["to_latlon"].transform(bx, by)
        locations.append((f"Junto a una frontera ({'dentro' if i == 0 else 'fuera'})", lat, lon))

    rows, routes = [], []
    for name, lat, lon in locations:
        r = emergency_route(service, lat, lon, ALGORITMO_POR_DEFECTO)
        h = service["hospitals"][r["hospital"]]
        best = nearest_road[r["origen"]]
        x, y = service["to_utm"].transform(lon, lat)
        rows.append({"lugar": name, "lat": round(lat, 5), "lon": round(lon, 5),
                     "hospital_region": h["nombre"], "linea_recta_m": round(math.dist((x, y), service["sites"][r["hospital"]])),
                     "ruta_m": round(r["metros"]), "viaje_min": round(r["segundos_viaje"] / 60, 1),
                     "expandidos": r["expandidos"], "busqueda_ms": round(r["tiempo_s"] * 1000, 1),
                     "mas_cercano_por_calle": service["hospitals"][best]["nombre"],
                     "ruta_mas_cercana_m": round(dist_to[best][r["origen"]]),
                     "coincide": "sí" if best == r["hospital"] else "no"})
        routes.append((name, r["ruta"], r["hospital"]))
    return rows, routes


def search_times(service, rng):
    adj, adj_inv, coords, hospitals = service["adj"], service["adj_inv"], service["coords"], service["hospitals"]
    goals = {h["vertice"] for h in hospitals}
    t_a, t_b, t_c, agree, exact_equal = [], [], [], 0, 0
    gc.disable()
    try:
        for x, y in random_points(service["hull"], N_TIEMPOS, rng):
            lon, lat = service["to_latlon"].transform(x, y)

            t0 = time.perf_counter()
            ra = emergency_route(service, lat, lon, ALGORITMO_POR_DEFECTO)
            t_a.append(time.perf_counter() - t0)

            t0 = time.perf_counter()
            origin = nearest_neighbor(service["root"], (x, y))[0][2]
            rb = min((plan_route(adj, adj_inv, coords, origin, h["vertice"], ALGORITMO_POR_DEFECTO)
                      for h in hospitals), key=lambda r: r["metros"])
            t_b.append(time.perf_counter() - t0)

            t0 = time.perf_counter()
            origin = nearest_neighbor(service["root"], (x, y))[0][2]
            problem = NearestHospitalProblem(adj, coords, origin, goals)
            node = uniform_cost(problem, graph_search=True)
            t_c.append(time.perf_counter() - t0)

            agree += node.state == hospitals[ra["hospital"]]["vertice"]
            exact_equal += math.isclose(node.cost, rb["metros"], abs_tol=1e-6)
    finally:
        gc.enable()

    rows = []
    for label, times in (("(a) Región de Voronoi + 1 ruta A*", t_a),
                         (f"(b) A* a los {len(hospitals)} hospitales", t_b),
                         ("(c) UCS con todos los hospitales como meta", t_c)):
        m, s = mean_sd(times)
        rows.append({"metodo": label, "ubicaciones": len(times), "tiempo_medio_ms": round(m * 1000, 2),
                     "desv_ms": round(s * 1000, 2), "veces_mas_lento_que_a": round(m / statistics.mean(t_a), 1)})
    rows.append({"metodo": "(b) y (c) dan la misma distancia", "ubicaciones": len(t_a),
                 "tiempo_medio_ms": exact_equal, "desv_ms": "", "veces_mas_lento_que_a": ""})
    return rows, agree


def straight_line_vs_street(service, idx, vertex_sites, label):
    G_proj = service["G_proj"]
    hospitals = [service["hospitals"][i] for i in idx]
    sites = [((G_proj.nodes[h["vertice"]]["x"], G_proj.nodes[h["vertice"]]["y"]) if vertex_sites
              else service["sites"][i]) for h, i in zip(hospitals, idx)]
    regions, _ = voronoi_incremental(sites, service["hull"])
    t0 = time.perf_counter()
    dist_to = [reverse_dijkstra(service["adj_inv"], [h["vertice"]])[0] for h in hospitals]
    t_all = time.perf_counter() - t0
    t0 = time.perf_counter()
    dist_multi, _ = reverse_dijkstra(service["adj_inv"], [h["vertice"] for h in hospitals])
    t_multi = time.perf_counter() - t0

    nearest_road, extra, extra_pct, mismatches = {}, [], [], []
    for v, d in service["G_proj"].nodes(data=True):
        k_road = min(range(len(hospitals)), key=lambda k: dist_to[k][v])
        assert math.isclose(dist_to[k_road][v], dist_multi[v], abs_tol=1e-6)
        nearest_road[v] = k_road
        k_region = locate(regions, (d["x"], d["y"]))
        if k_region != k_road:
            e = dist_to[k_region][v] - dist_to[k_road][v]
            extra.append(e)
            if dist_to[k_road][v] > 0:
                extra_pct.append(100 * e / dist_to[k_road][v])
            mismatches.append((d["x"], d["y"], k_region, k_road))

    n = service["G_proj"].number_of_nodes()
    extra.sort()
    worst = max(math.dist(p, s) for r, s in zip(regions, sites) for p in r)
    summary = {"variante": label, "sitios": len(idx), "punto_peor_atendido_m": round(worst),
               "vertices": n, "coinciden": n - len(extra), "porcentaje_coincide": round(100 * (n - len(extra)) / n, 2),
               "no_coinciden": len(extra), "metros_de_mas_media": round(statistics.mean(extra)),
               "metros_de_mas_mediana": round(statistics.median(extra)),
               "metros_de_mas_p90": round(extra[int(0.9 * len(extra))]), "metros_de_mas_max": round(extra[-1]),
               "porcentaje_de_mas_medio": round(statistics.mean(extra_pct), 1),
               "ucs_hacia_atras_un_hospital_ms": round(1000 * t_all / len(hospitals), 1),
               "ucs_hacia_atras_todos_a_la_vez_ms": round(1000 * t_multi, 1)}
    return summary, (dist_to, nearest_road), mismatches


def base_map(service, ax, regions, alpha):
    G = service["G_proj"]
    segments = [((G.nodes[u]["x"], G.nodes[u]["y"]), (G.nodes[v]["x"], G.nodes[v]["y"])) for u, v in G.edges()]
    ax.add_collection(LineCollection(segments, colors="#9a9a9a", linewidths=0.25, zorder=1))
    for k, region in enumerate(regions):
        if len(region) > 2:
            ax.add_patch(MplPolygon(region, closed=True, facecolor=COLORES[k % 20], edgecolor="#333333",
                                    linewidth=0.8, alpha=alpha, zorder=2))
    sites = service["sites"][:len(regions)]
    ax.scatter([s[0] for s in sites], [s[1] for s in sites], s=22, c="white", edgecolors="black", zorder=4)
    xs, ys = [p[0] for p in service["hull"]], [p[1] for p in service["hull"]]
    ax.set_xlim(min(xs), max(xs))
    ax.set_ylim(min(ys), max(ys))
    ax.set_aspect("equal")
    ax.set_xticks([])
    ax.set_yticks([])


def plot_partition(service, worst):
    fig, ax = plt.subplots(figsize=(10, 10))
    base_map(service, ax, service["regions"], 0.45)
    (wx, wy), d, name = worst
    ax.add_patch(plt.Circle((wx, wy), d, fill=False, linestyle="--", edgecolor="red", linewidth=1.2, zorder=5))
    ax.scatter([wx], [wy], marker="x", c="red", s=60, zorder=5)
    ax.set_title(f"Regiones de Voronoi de {len(service['sites'])} hospitales y centros de salud de San Salvador\n"
                 f"x roja: punto peor atendido ({d / 1000:.2f} km en línea recta a {name})", fontsize=10)
    fig.savefig(config.FIGURAS_DIR / "voronoi_hospitales.png", dpi=200, bbox_inches="tight")
    plt.close(fig)


def plot_incremental(service):
    steps = service["steps"]
    shown = sorted({1, 4, 9, len(steps) - 1})
    fig, axes = plt.subplots(1, len(shown), figsize=(5 * len(shown), 5))
    for ax, i in zip(axes, shown):
        base_map(service, ax, steps[i], 0.45)
        ax.set_title(f"Después de agregar {i + 1} hospitales", fontsize=10)
    fig.savefig(config.FIGURAS_DIR / "voronoi_incremental.png", dpi=150, bbox_inches="tight")
    plt.close(fig)


def plot_examples(service, routes):
    G = service["G_proj"]
    fig, ax = plt.subplots(figsize=(10, 10))
    base_map(service, ax, service["regions"], 0.25)
    for i, (name, path, _) in enumerate(routes):
        xs = [G.nodes[v]["x"] for v in path]
        ys = [G.nodes[v]["y"] for v in path]
        ax.plot(xs, ys, linewidth=2.4, color=plt.get_cmap("Dark2").colors[i % 8], zorder=6, label=name)
        ax.scatter([xs[0]], [ys[0]], marker="o", s=40, color=plt.get_cmap("Dark2").colors[i % 8],
                   edgecolors="black", zorder=7)
    ax.legend(loc="lower left", fontsize=8)
    ax.set_title("Ruta de cada ubicación al hospital de su región (A*)", fontsize=10)
    fig.savefig(config.FIGURAS_DIR / "emergencias_ejemplos.png", dpi=200, bbox_inches="tight")
    plt.close(fig)


def plot_mismatches(service, mismatches, summary):
    fig, ax = plt.subplots(figsize=(10, 10))
    base_map(service, ax, service["regions"], 0.25)
    ax.scatter([m[0] for m in mismatches], [m[1] for m in mismatches], s=3, c="red", zorder=5)
    ax.set_title(f"Vértices cuyo hospital más cercano por calle no es el de su región "
                 f"({summary['no_coinciden']:,} de {summary['vertices']:,}, {100 - summary['porcentaje_coincide']:.1f} %)",
                 fontsize=10)
    fig.savefig(config.FIGURAS_DIR / "voronoi_vs_calle.png", dpi=200, bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    rng = random.Random(config.SEMILLA)
    service = load_service()
    hospitals = service["hospitals"]
    print(f"{len(hospitals)} sitios: {sum(h['tipo'] == 'hospital' for h in hospitals)} hospitales y "
          f"{sum(h['tipo'] != 'hospital' for h in hospitals)} centros de salud "
          f"(vértice más cercano a {statistics.mean(h['dist_vertice_m'] for h in hospitals):.0f} m en promedio)")

    print("\n[Validación del diagrama]")
    validation = build_and_validate(service, rng)
    for row in validation:
        print(f"  {row['prueba']}: {row['resultado']}" + (f" ({row['detalle']})" if row['detalle'] else ""))
    write_csv(config.RESULTADOS_DIR / "voronoi_validacion.csv", validation)

    print("\n[Cobertura]")
    regions_rows, worst = coverage(service)
    write_csv(config.RESULTADOS_DIR / "voronoi_regiones.csv", regions_rows)
    print(f"  Región más grande: {regions_rows[0]['hospital']} ({regions_rows[0]['area_km2']} km²); "
          f"más pequeña: {regions_rows[-1]['hospital']} ({regions_rows[-1]['area_km2']} km²)")
    print(f"  Punto peor atendido: a {worst[1] / 1000:.2f} km en línea recta de {worst[2]}")

    print("\n[Línea recta contra calle, todos los vértices]")
    everyone = list(range(len(hospitals)))
    summary, road, mismatches = straight_line_vs_street(service, everyone, False, "todos, sitio = hospital")
    variants = [summary,
                straight_line_vs_street(service, everyone, True, "todos, sitio = su vértice")[0],
                straight_line_vs_street(service, [i for i, h in enumerate(hospitals) if h["emergencia"] == "yes"],
                                        False, "solo con urgencias (emergency=yes)")[0]]
    write_csv(config.RESULTADOS_DIR / "emergencias_coincidencia.csv", variants)
    for s in variants:
        print(f"  {s['variante']:<36} {s['sitios']:>2} sitios: coinciden {s['porcentaje_coincide']} % de "
              f"{s['vertices']:,} vértices; los que no, {s['metros_de_mas_media']} m de más en promedio "
              f"(mediana {s['metros_de_mas_mediana']}); peor punto a {s['punto_peor_atendido_m']} m")

    print("\n[Ejemplos]")
    example_rows, routes = examples(service, road)
    write_csv(config.RESULTADOS_DIR / "emergencias_ejemplos.csv", example_rows)
    for row in example_rows:
        print(f"  {row['lugar']:<32} -> {row['hospital_region'][:40]:<40} {row['ruta_m']:>6,} m "
              f"{row['viaje_min']:>4} min  por calle: {row['mas_cercano_por_calle'][:30]} ({row['coincide']})")

    print(f"\n[Tiempos] {N_TIEMPOS} ubicaciones aleatorias")
    times_rows, agree = search_times(service, rng)
    write_csv(config.RESULTADOS_DIR / "emergencias_tiempos.csv", times_rows)
    for row in times_rows[:3]:
        print(f"  {row['metodo']:<44} {row['tiempo_medio_ms']:>9} ± {row['desv_ms']} ms  x{row['veces_mas_lento_que_a']}")
    print(f"  (a) eligió el mismo hospital que (c) en {agree} de {N_TIEMPOS}; (b) y (c) coinciden en "
          f"{times_rows[3]['tiempo_medio_ms']} de {N_TIEMPOS}")

    plot_partition(service, worst)
    plot_incremental(service)
    plot_examples(service, routes)
    plot_mismatches(service, mismatches, summary)
    print("\nArchivos en resultados/: hospitales.csv, voronoi_validacion.csv, voronoi_regiones.csv, "
          "emergencias_coincidencia.csv, emergencias_ejemplos.csv, emergencias_tiempos.csv")
    print("Figuras: voronoi_hospitales.png, voronoi_incremental.png, emergencias_ejemplos.png, voronoi_vs_calle.png")
