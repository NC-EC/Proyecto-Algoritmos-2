import csv
import heapq
import math
import re
import unicodedata

import osmnx as ox
from pyproj import Transformer

import config
from busquedas import MapSearchProblem, get_coords, max_speed, path_stats, run
from kdtree import build_kd_tree, nearest_neighbor
from mapa import build_adjacency, load_map, _prepare_folders
from voronoi import contains, convex_hull, locate, voronoi_incremental

HOSPITALES_PATH = config.RESULTADOS_DIR / "hospitales.csv"
ETIQUETAS_OSM = {"amenity": "hospital", "healthcare": "hospital"}
EXCLUIR = ("pets", "vacunaci", "asilo")
MISMO_EDIFICIO_M = 50
DISTANCIA_DUPLICADO_M = 300
PALABRAS_GENERICAS = {"hospital", "nacional", "general", "de", "del", "la", "el", "y", "unidad", "salud",
                      "centro", "clinica", "isss", "anexo", "ninos", "medico", "medica"}
PRIORIDAD_ELEMENTO = {"relation": 0, "way": 1, "node": 2}
PALABRAS_CENTRO_SALUD = ("unidad", "centro de salud", "fosalud", "policl", "clínica", "clinica")
ALGORITMO_POR_DEFECTO = config.ALGORITMO_DEFECTO


def _own_words(name):
    plain = "".join(c for c in unicodedata.normalize("NFD", name.lower()) if unicodedata.category(c) != "Mn")
    return set(re.findall(r"[a-z0-9]+", plain)) - PALABRAS_GENERICAS


def _same_hospital(a, b):
    d = math.dist((a["x"], a["y"]), (b["x"], b["y"]))
    return d < MISMO_EDIFICIO_M or (d < DISTANCIA_DUPLICADO_M and bool(_own_words(a["nombre"]) & _own_words(b["nombre"])))


def download_hospitals(crs, hull):
    ox.settings.cache_folder = str(config.OSMNX_HTTP_CACHE_DIR)
    gdf = ox.features_from_address(config.ZONA, tags=ETIQUETAS_OSM, dist=config.RADIO).reset_index()
    stats = {"registros_osm": len(gdf)}

    gdf = gdf[gdf["name"].notna()]
    stats["con_nombre"] = len(gdf)
    if "emergency" in gdf.columns:
        gdf = gdf[gdf["emergency"] != "no"]
    stats["sin_emergency_no"] = len(gdf)
    gdf = gdf[~gdf["name"].str.lower().str.contains("|".join(EXCLUIR))]
    stats["sin_excluidos"] = len(gdf)

    to_latlon = Transformer.from_crs(crs, "EPSG:4326", always_xy=True)
    centroids = gdf.to_crs(crs).geometry.centroid
    candidates = []
    for (_, row), c in zip(gdf.iterrows(), centroids):
        if not contains(hull, (c.x, c.y)):
            continue
        lon, lat = to_latlon.transform(c.x, c.y)
        emergency = row.get("emergency") if isinstance(row.get("emergency"), str) else ""
        candidates.append({"nombre": row["name"], "osm": f"{row['element']}/{row['id']}", "emergencia": emergency,
                           "lat": lat, "lon": lon, "x": c.x, "y": c.y,
                           "prioridad": (emergency != "yes", PRIORIDAD_ELEMENTO[row["element"]])})
    stats["dentro_del_mapa"] = len(candidates)

    hospitals = []
    for h in sorted(candidates, key=lambda h: h["prioridad"]):
        if not any(_same_hospital(h, k) for k in hospitals):
            hospitals.append(h)
    stats["sin_duplicados"] = len(hospitals)
    for h in hospitals:
        del h["prioridad"]
        name = h["nombre"].lower()
        h["tipo"] = "centro de salud" if any(w in name for w in PALABRAS_CENTRO_SALUD) else "hospital"
    return hospitals, stats


def load_hospitals(crs, hull, root):
    if HOSPITALES_PATH.exists():
        with open(HOSPITALES_PATH, encoding="utf-8") as f:
            hospitals = list(csv.DictReader(f))
        for h in hospitals:
            for key in ("lat", "lon", "x", "y", "dist_vertice_m"):
                h[key] = float(h[key])
            h["vertice"] = int(h["vertice"])
        return hospitals

    hospitals, stats = download_hospitals(crs, hull)
    print("Limpieza de hospitales:", stats)
    for h in hospitals:
        point, dist, _ = nearest_neighbor(root, (h["x"], h["y"]))
        h["vertice"], h["dist_vertice_m"] = point[2], round(dist, 3)
    _prepare_folders()
    with open(HOSPITALES_PATH, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(hospitals[0].keys()))
        writer.writeheader()
        writer.writerows(hospitals)
    return hospitals


def reverse_dijkstra(adj_inv, sources):
    dist = {s: 0.0 for s in sources}
    owner = {s: s for s in sources}
    heap = [(0.0, s) for s in sources]
    heapq.heapify(heap)
    done = set()
    while heap:
        d, u = heapq.heappop(heap)
        if u in done:
            continue
        done.add(u)
        for v, length, _ in adj_inv[u]:
            if d + length < dist.get(v, math.inf):
                dist[v] = d + length
                owner[v] = owner[u]
                heapq.heappush(heap, (dist[v], v))
    return dist, owner


def load_service():
    G, G_proj, info = load_map()
    adj, adj_inv, _, _ = build_adjacency(G)
    crs = G_proj.graph["crs"]
    points = [(d["x"], d["y"], n) for n, d in G_proj.nodes(data=True)]
    root = build_kd_tree(points)
    hull = convex_hull([(p[0], p[1]) for p in points])
    hospitals = load_hospitals(crs, hull, root)
    sites = [(h["x"], h["y"]) for h in hospitals]
    regions, steps = voronoi_incremental(sites, hull)
    return {"G": G, "G_proj": G_proj, "info": info, "adj": adj, "adj_inv": adj_inv, "coords": get_coords(G),
            "points": points, "root": root, "hull": hull, "hospitals": hospitals, "sites": sites,
            "regions": regions, "steps": steps,
            "to_utm": Transformer.from_crs("EPSG:4326", crs, always_xy=True),
            "to_latlon": Transformer.from_crs(crs, "EPSG:4326", always_xy=True)}


def plan_route(adj, adj_inv, coords, origin, goal, algorithm, weight="length", limit_s=config.LIMITE_BUSQUEDA_S):
    vmax = max_speed(adj) if weight == "travel_time" else None
    problem = MapSearchProblem(origin, goal, adj, coords, adj_inv, weight, vmax, limit_s)
    r = run(algorithm, problem)
    meters, seconds, edges = path_stats(adj, r["path"]) if r["path"] else (None, None, None)
    return {"algoritmo": algorithm, "ruta": r["path"], "metros": meters, "segundos_viaje": seconds,
            "aristas": edges, "expandidos": r["expanded"], "explorados": problem.explored,
            "tiempo_s": r["time"], "termino": r["done"]}


def emergency_route(service, lat, lon, algorithm):
    x, y = service["to_utm"].transform(lon, lat)
    k = locate(service["regions"], (x, y))
    if k is None:
        return None
    origin = nearest_neighbor(service["root"], (x, y))[0][2]
    goal = service["hospitals"][k]["vertice"]
    route = plan_route(service["adj"], service["adj_inv"], service["coords"], origin, goal, algorithm)
    return {"hospital": k, "origen": origin, **route}


if __name__ == "__main__":
    service = load_service()
    hospitals = service["hospitals"]
    print(f"{len(hospitals)} hospitales y centros de salud "
          f"({sum(h['tipo'] == 'hospital' for h in hospitals)} hospitales)\n")

    r = emergency_route(service, 13.6985228, -89.1910796, ALGORITMO_POR_DEFECTO)
    h = hospitals[r["hospital"]]
    print(f"Catedral Metropolitana -> región de {h['nombre']}")
    print(f"Ruta con {r['algoritmo']}: {r['metros']:,.0f} m, {r['segundos_viaje'] / 60:.1f} min de viaje, "
          f"{r['expandidos']:,} nodos expandidos, {r['tiempo_s'] * 1000:.1f} ms")
