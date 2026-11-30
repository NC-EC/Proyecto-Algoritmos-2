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
import random
import sys

from geopy.distance import distance

import config
from mapa import load_map, build_adjacency
from busquedas import get_coords

#------------------------------------------------------------------------------------------------------------------
#   Parameters
#------------------------------------------------------------------------------------------------------------------
CATEGORIES = ["corta", "media", "larga"]
N_PER_CAT = 20          # Parejas por categoría en el banco extenso
N_MIN = 5               # Las primeras de cada categoría forman el banco mínimo

PAIRS_CSV = config.RESULTADOS_DIR / "parejas.csv"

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
#   Program
#------------------------------------------------------------------------------------------------------------------
STEPS = {
    "parejas": make_pairs,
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
