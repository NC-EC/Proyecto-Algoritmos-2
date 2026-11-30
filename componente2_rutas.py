#------------------------------------------------------------------------------------------------------------------
#   Fase 2: experimentos del planeador de rutas (Componente 2).
#
#   Uso:  python componente2_rutas.py            corre todos los pasos
#         python componente2_rutas.py parejas    corre solo un paso
#------------------------------------------------------------------------------------------------------------------

#------------------------------------------------------------------------------------------------------------------
#   Imports
#------------------------------------------------------------------------------------------------------------------
import csv
import gc
import random
import statistics
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import osmnx as ox
from geopy.distance import distance

import config
from mapa import load_map, build_adjacency
from busquedas import ALGORITHMS, MapSearchProblem, get_coords, max_speed, path_stats, run

#------------------------------------------------------------------------------------------------------------------
#   Parameters
#------------------------------------------------------------------------------------------------------------------
CATEGORIES = ["corta", "media", "larga"]
N_PER_CAT = 20          # Parejas por categoría en el banco extenso
N_MIN = 5               # Las primeras de cada categoría forman el banco mínimo

REPS = 3                # Repeticiones del tiempo si la corrida termina
TOL = 1e-9

PAIRS_CSV = config.RESULTADOS_DIR / "parejas.csv"
MIN_CSV = config.RESULTADOS_DIR / "rutas_minimo.csv"
EXT_CSV = config.RESULTADOS_DIR / "rutas_extenso.csv"
TT_CSV = config.RESULTADOS_DIR / "rutas_travel_time.csv"
WEIGHTS_CSV = config.RESULTADOS_DIR / "rutas_pesos.csv"
SUMMARY_CSV = config.RESULTADOS_DIR / "rutas_resumen.csv"

TIMES_PNG = config.FIGURAS_DIR / "rutas_tiempos.png"
RATIO_PNG = config.FIGURAS_DIR / "rutas_costo_relativo.png"
ROUTES_PNG = config.FIGURAS_DIR / "rutas_mapa.png"

CAT_LABELS = {"corta": "Corta (100 m a 1 km)", "media": "Media (1 a 5 km)", "larga": "Larga (más de 5 km)"}
CAT_COLORS = {"corta": "#257de0", "media": "#f47230", "larga": "#00b894"}
ROUTE_COLORS = {"BFS": "#257de0", "DFS": "#f47230", "UCS": "#00b894", "IDDFS": "#f2a600",
                "Bidireccional": "#ee7fac", "Greedy": "#008a17", "A*": "#6a4ce2"}

#------------------------------------------------------------------------------------------------------------------
#   Auxiliar functions
#------------------------------------------------------------------------------------------------------------------
def load_data():
    G = load_map()[0]
    adj, adj_inv = build_adjacency(G)[:2]
    return G, adj, adj_inv, get_coords(G)


def write_csv(path, rows):
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def read_csv(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))

#------------------------------------------------------------------------------------------------------------------
#   Pairs
#------------------------------------------------------------------------------------------------------------------
def category(d):
    if 100 <= d <= 1000:
        return "corta"
    if 1000 < d <= 5000:
        return "media"
    if d > 5000:
        return "larga"
    return None


def pick_pairs(adj, coords, n_per_cat, rnd):
    # Muestreo con rechazo hasta llenar las tres categorías
    nodes = list(adj)
    found = {c: [] for c in CATEGORIES}
    used = set()
    while any(len(found[c]) < n_per_cat for c in CATEGORIES):
        s, g = rnd.sample(nodes, 2)
        d = distance(coords[s], coords[g]).meters
        c = category(d)
        if c is None or len(found[c]) == n_per_cat or (s, g) in used:
            continue
        used.add((s, g))
        found[c].append((s, g, d))

    rows = []
    for c in CATEGORIES:
        for i, (s, g, d) in enumerate(found[c]):
            rows.append({"pareja": len(rows) + 1, "banco": "minimo" if i < N_MIN else "extenso", "categoria": c,
                         "origen": s, "destino": g,
                         "lat_origen": coords[s][0], "lon_origen": coords[s][1],
                         "lat_destino": coords[g][0], "lon_destino": coords[g][1],
                         "distancia_recta_m": round(d, 3)})
    return rows


def make_pairs(data):
    G, adj, adj_inv, coords = data
    rows = pick_pairs(adj, coords, N_PER_CAT, random.Random(config.SEMILLA))
    write_csv(PAIRS_CSV, rows)
    print(f"Parejas guardadas: {len(rows)} en {PAIRS_CSV.name}")

#------------------------------------------------------------------------------------------------------------------
#   Banks
#------------------------------------------------------------------------------------------------------------------
def measure(name, problem):
    # Mediana de 3 corridas; si no termina no se repite
    gc.collect()
    first = run(name, problem)
    times = [first["time"]]
    if first["done"]:
        for _ in range(REPS - 1):
            gc.collect()
            times.append(run(name, problem)["time"])
    return first, statistics.median(times)


def valid_path(adj, path, s, g):
    if not path or path[0] != s or path[-1] != g:
        return False
    return all(any(w == v for w, _, _ in adj[u]) for u, v in zip(path, path[1:]))


def solve_pair(pair, data, weight, vmax, label):
    G, adj, adj_inv, coords = data
    s, g = int(pair["origen"]), int(pair["destino"])
    cost_col = "costo_m" if weight == "length" else "tiempo_viaje_s"
    rows = []
    for name in ALGORITHMS:
        print(f"{label}, {name}", flush=True)
        problem = MapSearchProblem(s, g, adj, coords, adj_inv=adj_inv, weight=weight, vmax=vmax)
        r, t = measure(name, problem)
        row = {"pareja": pair["pareja"], "categoria": pair["categoria"],
               "distancia_recta_m": pair["distancia_recta_m"], "algoritmo": name,
               "termino": "sí" if r["done"] else "no", "tiempo_s": round(t, 6),
               "costo_m": "", "aristas": "", "tiempo_viaje_s": "", "expandidos": r["expanded"],
               "costo_relativo": ""}
        if r["done"]:
            if not valid_path(adj, r["path"], s, g):
                sys.exit(f"Ruta no válida: pareja {pair['pareja']}, {name}")
            row["costo_m"], row["tiempo_viaje_s"], row["aristas"] = path_stats(adj, r["path"])
        rows.append(row)

    # Costo relativo contra UCS con el mismo peso
    done = {row["algoritmo"]: row for row in rows if row["termino"] == "sí"}
    if "UCS" in done:
        best = done["UCS"][cost_col]
        for row in done.values():
            row["costo_relativo"] = row[cost_col] / best
            if row["costo_relativo"] < 1 - TOL:
                sys.exit(f"{row['algoritmo']} es mejor que UCS en la pareja {pair['pareja']}")
        if "A*" in done and abs(done["A*"]["costo_relativo"] - 1) > TOL:
            sys.exit(f"UCS y A* dan costos distintos en la pareja {pair['pareja']}")
    return rows


def run_bank(pairs, data, path, title, weight="length", vmax=None):
    rows = []
    for i, pair in enumerate(pairs, 1):
        rows += solve_pair(pair, data, weight, vmax, f"{title}: pareja {i}/{len(pairs)}")
    write_csv(path, rows)
    failed = sum(row["termino"] == "no" for row in rows)
    print(f"{title}: {len(rows)} filas en {path.name}, {failed} sin terminar")


def min_bank(data):
    pairs = [p for p in read_csv(PAIRS_CSV) if p["banco"] == "minimo"]
    run_bank(pairs, data, MIN_CSV, "Banco mínimo")


def full_bank(data):
    run_bank(read_csv(PAIRS_CSV), data, EXT_CSV, "Banco extenso")


def travel_time_bank(data):
    adj = data[1]
    run_bank(read_csv(PAIRS_CSV), data, TT_CSV, "Tiempo de viaje", weight="travel_time", vmax=max_speed(adj))
    compare_weights()


def compare_weights():
    # Ruta más corta (metros) contra ruta más rápida (segundos), las dos de UCS
    short = {r["pareja"]: r for r in read_csv(EXT_CSV) if r["algoritmo"] == "UCS" and r["termino"] == "sí"}
    fast = {r["pareja"]: r for r in read_csv(TT_CSV) if r["algoritmo"] == "UCS" and r["termino"] == "sí"}
    rows = []
    for k in short:
        if k not in fast:
            continue
        a, b = short[k], fast[k]
        different = (abs(float(a["costo_m"]) - float(b["costo_m"])) > 1e-6
                     or abs(float(a["tiempo_viaje_s"]) - float(b["tiempo_viaje_s"])) > 1e-6)
        rows.append({"pareja": k, "categoria": a["categoria"],
                     "metros_ruta_corta": a["costo_m"], "segundos_ruta_corta": a["tiempo_viaje_s"],
                     "metros_ruta_rapida": b["costo_m"], "segundos_ruta_rapida": b["tiempo_viaje_s"],
                     "ruta_distinta": "sí" if different else "no"})
    write_csv(WEIGHTS_CSV, rows)
    n = sum(r["ruta_distinta"] == "sí" for r in rows)
    print(f"La ruta más rápida es distinta de la más corta en {n} de {len(rows)} parejas")

#------------------------------------------------------------------------------------------------------------------
#   Summary
#------------------------------------------------------------------------------------------------------------------
def is_optimal(row):
    return row["termino"] == "sí" and row["costo_relativo"] != "" and abs(float(row["costo_relativo"]) - 1) <= TOL


def summary_row(weight, name, cat, rows):
    done = [r for r in rows if r["termino"] == "sí"]
    ratios = [float(r["costo_relativo"]) for r in done if r["costo_relativo"] != ""]
    return {"peso": weight, "algoritmo": name, "categoria": cat,
            "pct_termino": round(100 * len(done) / len(rows), 2),
            "mediana_tiempo_s": round(statistics.median(float(r["tiempo_s"]) for r in rows), 6),
            "mediana_expandidos": statistics.median(int(r["expandidos"]) for r in rows),
            "media_costo_relativo": round(statistics.mean(ratios), 6) if ratios else "",
            "pct_optimas": round(100 * sum(map(is_optimal, rows)) / len(rows), 2),
            "por_defecto": "no"}


def pick_default(summary):
    # Termina siempre y da la ruta más corta; entre esos, el de menor mediana de tiempo
    length = [r for r in summary if r["peso"] == "length"]
    valid = [name for name in ALGORITHMS
             if all(r["pct_termino"] == 100 and r["pct_optimas"] == 100
                    for r in length if r["algoritmo"] == name and r["categoria"] in CATEGORIES)]
    times = {r["algoritmo"]: r["mediana_tiempo_s"] for r in length if r["categoria"] == "todas"}
    return min(valid, key=times.get)


def summarize(data=None):
    summary = []
    for weight, path in (("length", EXT_CSV), ("travel_time", TT_CSV)):
        rows = read_csv(path)
        for name in ALGORITHMS:
            mine = [r for r in rows if r["algoritmo"] == name]
            for cat in CATEGORIES:
                summary.append(summary_row(weight, name, cat, [r for r in mine if r["categoria"] == cat]))
            summary.append(summary_row(weight, name, "todas", mine))

    best = pick_default(summary)
    for r in summary:
        if r["peso"] == "length" and r["algoritmo"] == best:
            r["por_defecto"] = "sí"
    write_csv(SUMMARY_CSV, summary)
    print(f"Resumen: {len(summary)} filas en {SUMMARY_CSV.name}")
    print(f"Algoritmo por defecto: {best}")
    if getattr(config, "ALGORITMO_DEFECTO", None) != best:
        print(f'AVISO: poner ALGORITMO_DEFECTO = "{best}" en config.py')

#------------------------------------------------------------------------------------------------------------------
#   Figures
#------------------------------------------------------------------------------------------------------------------
def grouped_boxes(rows, column, title, ylabel):
    # Una caja por algoritmo y categoría, en escala logarítmica
    fig, ax = plt.subplots(figsize=(12, 6))
    names = list(ALGORITHMS)
    for j, cat in enumerate(CATEGORIES):
        values = [[float(r[column]) for r in rows
                   if r["algoritmo"] == name and r["categoria"] == cat and r[column] != ""] for name in names]
        boxes = ax.boxplot(values, positions=[i + 0.26 * (j - 1) for i in range(len(names))], widths=0.22,
                           patch_artist=True, manage_ticks=False,
                           medianprops={"color": "black", "linewidth": 1.5},
                           flierprops={"marker": "o", "markersize": 3, "markeredgecolor": CAT_COLORS[cat]})
        for box in boxes["boxes"]:
            box.set_facecolor(CAT_COLORS[cat])
        boxes["boxes"][0].set_label(CAT_LABELS[cat])

    ax.set_yscale("log")
    ax.set_xticks(range(len(names)), names)
    for i in range(len(names) - 1):
        ax.axvline(i + 0.5, color="#e7e7e7", linewidth=0.8, zorder=0)
    ax.yaxis.grid(True, color="#e7e7e7", linewidth=0.8)
    ax.set_axisbelow(True)
    ax.set_title(title)
    ax.set_xlabel("Algoritmo")
    ax.set_ylabel(ylabel)
    return fig, ax


def save_figure(fig, path):
    fig.savefig(path, dpi=200, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(f"Figura guardada: {path.name}")


def plot_times(rows):
    fig, ax = grouped_boxes(rows, "tiempo_s", "Tiempo por algoritmo y categoría (banco extenso, 20 parejas por caja)",
                            "Tiempo (s), escala logarítmica")
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:g}"))
    ax.legend(title="Distancia en línea recta", loc="upper left")
    save_figure(fig, TIMES_PNG)


def plot_ratios(rows):
    fig, ax = grouped_boxes(rows, "costo_relativo",
                            "Longitud de la ruta contra la óptima (banco extenso, 20 parejas por caja)",
                            "Costo relativo (metros / metros de UCS), escala logarítmica")
    ticks = [1, 1.5, 2, 3, 5, 10, 20, 50, 100, 200]
    ax.set_yticks(ticks, [f"{t:g}" for t in ticks])
    ax.yaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
    ax.set_ylim(0.9, 250)
    ax.axhline(1, color="#666666", linestyle="--", linewidth=1, zorder=0, label="Ruta óptima (1)")
    ax.legend(title="Distancia en línea recta", loc="upper right")
    save_figure(fig, RATIO_PNG)


def plot_routes(data):
    # Primera pareja larga del banco mínimo; las de abajo van más gruesas y dos van punteadas
    G, adj, adj_inv, coords = data
    pair = next(p for p in read_csv(PAIRS_CSV) if p["banco"] == "minimo" and p["categoria"] == "larga")
    s, g = int(pair["origen"]), int(pair["destino"])
    order = ["DFS", "IDDFS", "Greedy", "BFS", "Bidireccional", "UCS", "A*"]
    widths = [1.5, 8, 3.5, 5.5, 5.5, 2.8, 2.8]
    dashed = ["Bidireccional", "A*"]

    routes, labels = [], {}
    for name in order:
        r = run(name, MapSearchProblem(s, g, adj, coords, adj_inv=adj_inv))
        if not r["done"]:
            print(f"{name} no terminó, no se dibuja")
            continue
        routes.append(name)
        meters = path_stats(adj, r["path"])[0]
        labels[name] = (r["path"], f"{name}: {meters / 1000:.1f} km")

    fig, ax = ox.plot_graph(G, show=False, close=False, bgcolor="white", node_size=0,
                            edge_color="#c2c2c2", edge_linewidth=0.3, figsize=(12, 12))
    for name, width in zip(order, widths):
        if name not in routes:
            continue
        ox.plot_graph_route(G, labels[name][0], ax=ax, route_color=ROUTE_COLORS[name], route_linewidth=width,
                            route_alpha=1, orig_dest_size=0, show=False, close=False)
        if name in dashed:
            ax.lines[-1].set_linestyle((0, (2.5, 2)))

    handles = [plt.Line2D([], [], color=ROUTE_COLORS[name], linewidth=4,
                          linestyle=(0, (2, 1)) if name in dashed else "-", label=labels[name][1])
               for name in ALGORITHMS if name in routes]
    for node, marker, text in ((s, "o", "Origen"), (g, "*", "Destino")):
        lat, lon = coords[node]
        handles.append(ax.plot(lon, lat, marker, color="black", markersize=14, markeredgecolor="white",
                               linestyle="", zorder=20, label=text)[0])
    ax.legend(handles=handles, loc="upper left", bbox_to_anchor=(1.0, 1.0), frameon=False, fontsize=11)
    ax.set_title(f"Rutas de los 7 algoritmos, pareja {pair['pareja']} "
                 f"({float(pair['distancia_recta_m']) / 1000:.1f} km en línea recta)\n"
                 "© colaboradores de OpenStreetMap", fontsize=12)
    save_figure(fig, ROUTES_PNG)


def make_figures(data):
    rows = read_csv(EXT_CSV)
    plot_times(rows)
    plot_ratios(rows)
    plot_routes(data)

#------------------------------------------------------------------------------------------------------------------
#   Program
#------------------------------------------------------------------------------------------------------------------
STEPS = {
    "parejas": make_pairs,
    "minimo": min_bank,
    "extenso": full_bank,
    "travel_time": travel_time_bank,
    "resumen": summarize,
    "figuras": make_figures,
}

if __name__ == "__main__":
    names = sys.argv[1:] or list(STEPS)
    for name in names:
        if name not in STEPS:
            sys.exit(f"Paso desconocido: {name}. Opciones: {', '.join(STEPS)}")

    print("Cargando el mapa...")
    data = load_data()
    for name in names:
        print(f"\n--- Paso: {name} ---")
        STEPS[name](data)

#------------------------------------------------------------------------------------------------------------------
#   End of file
#------------------------------------------------------------------------------------------------------------------
