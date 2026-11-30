import json
import math
import socket
import threading
import time
import unicodedata
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import config
from busquedas import ALGORITHMS
from emergencias import ALGORITMO_POR_DEFECTO, load_service, plan_route, reverse_dijkstra
from kdtree import exhaustive_nearest, nearest_neighbor
from voronoi import locate, voronoi_incremental

PUERTO = 8000
STATIC_DIR = (config.BASE_DIR / "static").resolve()
LIMITE_UI_S = 10
MAX_EXPLORADOS = 20000
DISPOSITIVO_INICIAL = (13.6985228, -89.1910796)
TIPOS = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
         ".css": "text/css; charset=utf-8", ".png": "image/png"}

print("Cargando mapa, árbol KD, hospitales y regiones de Voronoi...")
SERVICE = load_service()
ADJ, ADJ_INV, COORDS = SERVICE["adj"], SERVICE["adj_inv"], SERVICE["coords"]
HOSPITALS = SERVICE["hospitals"]


def to_latlon(p):
    lon, lat = SERVICE["to_latlon"].transform(p[0], p[1])
    return [round(lat, 6), round(lon, 6)]


def vertex_latlon(v):
    return [round(COORDS[v][0], 6), round(COORDS[v][1], 6)]


def nearest_vertex(lat, lon):
    x, y = SERVICE["to_utm"].transform(lon, lat)
    return nearest_neighbor(SERVICE["root"], (x, y))[0][2]


def build_variant(idx):
    sites = [SERVICE["sites"][i] for i in idx]
    regions, steps = voronoi_incremental(sites, SERVICE["hull"])
    dist, owner = reverse_dijkstra(ADJ_INV, [HOSPITALS[i]["vertice"] for i in idx])
    hospital_of_vertex = {HOSPITALS[i]["vertice"]: i for i in idx}
    road = {v: hospital_of_vertex[owner[v]] for v in owner}

    mismatches = []
    for v, d in SERVICE["G_proj"].nodes(data=True):
        k = idx[locate(regions, (d["x"], d["y"]))]
        if k != road[v]:
            mismatches.append(vertex_latlon(v) + [k, road[v]])
    far, radius, k = max(((p, math.dist(p, s), i) for r, s, i in zip(regions, sites, idx) for p in r),
                         key=lambda t: t[1])
    n = SERVICE["G_proj"].number_of_nodes()
    return {"idx": idx, "regions": regions, "dist": dist, "road": road,
            "json": {"idx": idx, "regiones": [[to_latlon(p) for p in r] for r in regions],
                     "pasos": [[[to_latlon(p) for p in r] for r in step] for step in steps],
                     "desajustes": mismatches, "coincidencia_pct": round(100 * (n - len(mismatches)) / n, 1),
                     "peor": {"latlon": to_latlon(far), "radio_m": round(radius), "hospital": k}}}

VARIANTS = {"todos": build_variant(list(range(len(HOSPITALS)))),
            "urgencias": build_variant([i for i, h in enumerate(HOSPITALS) if h["emergencia"] == "yes"])}
DEVICE = {"lat": DISPOSITIVO_INICIAL[0], "lon": DISPOSITIVO_INICIAL[1], "visto": None}
EVENTS = []
LOCK = threading.Lock()


def path_latlon(path):
    G = SERVICE["G"]
    points = [vertex_latlon(path[0])]
    for u, v in zip(path, path[1:]):
        edge = min(G[u][v].values(), key=lambda d: d["length"])
        if "geometry" in edge:
            points += [[round(lat, 6), round(lon, 6)] for lon, lat in list(edge["geometry"].coords)[1:]]
        else:
            points.append(vertex_latlon(v))
    return points


def route_json(r, with_explored):
    out = {"algoritmo": r["algoritmo"], "termino": r["termino"], "metros": r["metros"],
           "minutos": r["segundos_viaje"] / 60 if r["segundos_viaje"] is not None else None,
           "aristas": r["aristas"], "expandidos": r["expandidos"], "busqueda_ms": r["tiempo_s"] * 1000,
           "ruta": path_latlon(r["ruta"]) if r["ruta"] else []}
    if with_explored:
        unique = list(dict.fromkeys(r["explorados"]))[:MAX_EXPLORADOS]
        out["explorados"] = [vertex_latlon(v) for v in unique]
    return out


def api_estado(q):
    hospitals = [{"nombre": h["nombre"], "tipo": h["tipo"], "emergencia": h["emergencia"],
                  "latlon": [round(h["lat"], 6), round(h["lon"], 6)], "vertice": vertex_latlon(h["vertice"])}
                 for h in HOSPITALS]
    info = SERVICE["info"]
    return {"mapa": {"zona": info["zona"], "vertices": info["vertices_componente_fuerte"],
                     "aristas": info["aristas_componente_fuerte"], "fecha": info["fecha_descarga"][:10],
                     "casco": [to_latlon(p) for p in SERVICE["hull"]]},
            "hospitales": hospitals, "variantes": {k: v["json"] for k, v in VARIANTS.items()},
            "algoritmos": list(ALGORITHMS), "por_defecto": ALGORITMO_POR_DEFECTO,
            "dispositivo": {"lat": DEVICE["lat"], "lon": DEVICE["lon"]}, "ultimo_evento": len(EVENTS),
            "url_esp32": f"http://{local_ip()}:{PUERTO}/api/panico"}


def api_calles(q):
    G = SERVICE["G"]
    return {"segmentos": [[vertex_latlon(u), vertex_latlon(v)] for u, v in G.edges() if u < v or not G.has_edge(v, u)]}


def api_vertice(q):
    lat, lon = float(q["lat"]), float(q["lon"])
    x, y = SERVICE["to_utm"].transform(lon, lat)
    t0 = time.perf_counter()
    p, d, visited = nearest_neighbor(SERVICE["root"], (x, y))
    t_kd = time.perf_counter() - t0
    t0 = time.perf_counter()
    exhaustive_nearest(SERVICE["points"], (x, y))
    t_ex = time.perf_counter() - t0
    return {"vertice": p[2], "latlon": vertex_latlon(p[2]), "distancia_m": d, "visitados": visited,
            "kd_us": t_kd * 1e6, "exhaustiva_ms": t_ex * 1e3, "total_vertices": len(SERVICE["points"])}


def api_ruta(q):
    origin = nearest_vertex(float(q["olat"]), float(q["olon"]))
    goal = nearest_vertex(float(q["dlat"]), float(q["dlon"]))
    weight = "travel_time" if q.get("peso") == "tiempo" else "length"
    algorithm = q.get("alg", ALGORITMO_POR_DEFECTO)
    if algorithm not in ALGORITHMS:
        raise ValueError(f"algoritmo desconocido: {algorithm}")
    r = plan_route(ADJ, ADJ_INV, COORDS, origin, goal, algorithm, weight, LIMITE_UI_S)
    return route_json(r, q.get("explorados") == "1")


def api_carrera(q):
    origin = nearest_vertex(float(q["olat"]), float(q["olon"]))
    goal = nearest_vertex(float(q["dlat"]), float(q["dlon"]))
    weight = "travel_time" if q.get("peso") == "tiempo" else "length"
    return {"resultados": [route_json(plan_route(ADJ, ADJ_INV, COORDS, origin, goal, name, weight, LIMITE_UI_S), False)
                           for name in ALGORITHMS]}


def emergency(lat, lon, variant_name, algorithm):
    variant = VARIANTS[variant_name]
    x, y = SERVICE["to_utm"].transform(lon, lat)
    k_local = locate(variant["regions"], (x, y))
    if k_local is None:
        raise ValueError("la ubicación está fuera del mapa")
    k = variant["idx"][k_local]
    origin = nearest_vertex(lat, lon)
    r = plan_route(ADJ, ADJ_INV, COORDS, origin, HOSPITALS[k]["vertice"], algorithm, "length", LIMITE_UI_S)
    k_road = variant["road"][origin]
    out = {"hospital": k, "nombre": HOSPITALS[k]["nombre"], "ubicacion": [lat, lon], "origen": vertex_latlon(origin),
           **route_json(r, False), "hospital_calle": k_road, "nombre_calle": HOSPITALS[k_road]["nombre"],
           "metros_calle": variant["dist"][origin], "coincide": k == k_road, "ruta_calle": []}
    if k != k_road:
        r2 = plan_route(ADJ, ADJ_INV, COORDS, origin, HOSPITALS[k_road]["vertice"], algorithm, "length", LIMITE_UI_S)
        out["ruta_calle"] = route_json(r2, False)["ruta"]
    return out


def api_emergencia(q):
    variant = q.get("variante", "todos")
    if variant not in VARIANTS:
        raise ValueError(f"variante desconocida: {variant}")
    return emergency(float(q["lat"]), float(q["lon"]), variant, q.get("alg", ALGORITMO_POR_DEFECTO))


def api_dispositivo(q):
    DEVICE["lat"], DEVICE["lon"] = float(q["lat"]), float(q["lon"])
    return {"lat": DEVICE["lat"], "lon": DEVICE["lon"]}


def api_latido(q):
    DEVICE["visto"] = time.time()
    return "ok"


def api_panico(q):
    variant = q.get("variante", "todos")
    if variant not in VARIANTS:
        raise ValueError(f"variante desconocida: {variant}")
    if q.get("origen") != "web":
        DEVICE["visto"] = time.time()
    e = emergency(DEVICE["lat"], DEVICE["lon"], variant, ALGORITMO_POR_DEFECTO)
    with LOCK:
        EVENTS.append({"id": len(EVENTS) + 1, "hora": time.strftime("%H:%M:%S"), "fuente": q.get("origen", "esp32"),
                       "variante": variant, **e})
    print(f"[{time.strftime('%H:%M:%S')}] ALERTA ({q.get('origen', 'esp32')}): {e['nombre']}, "
          f"{e['metros'] / 1000:.1f} km, {e['minutos']:.0f} min")
    name = unicodedata.normalize("NFD", e["nombre"]).encode("ascii", "ignore").decode()
    return f"{name[:40]}|{e['metros'] / 1000:.1f} km|{math.ceil(e['minutos'])} min"


def api_eventos(q):
    since = int(q.get("desde", 0))
    with LOCK:
        new = EVENTS[since:]
    seen = DEVICE["visto"]
    return {"eventos": new, "dispositivo": {"lat": DEVICE["lat"], "lon": DEVICE["lon"],
                                            "hace_s": None if seen is None else round(time.time() - seen)}}

API = {"/api/estado": api_estado, "/api/calles": api_calles, "/api/vertice": api_vertice, "/api/ruta": api_ruta,
       "/api/carrera": api_carrera, "/api/emergencia": api_emergencia, "/api/dispositivo": api_dispositivo,
       "/api/latido": api_latido, "/api/panico": api_panico, "/api/eventos": api_eventos}


def local_ip():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("10.255.255.255", 1))
            return s.getsockname()[0]
        except OSError:
            return "127.0.0.1"


class Handler(BaseHTTPRequestHandler):
    def send(self, body, content_type, status=200):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        url = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(url.query).items()}
        if url.path in ("/", "/index.html") or url.path.startswith("/static/"):
            rel = "index.html" if url.path in ("/", "/index.html") else url.path[len("/static/"):]
            path = (STATIC_DIR / rel).resolve()
            if STATIC_DIR in path.parents and path.is_file():
                return self.send(path.read_bytes(), TIPOS.get(path.suffix, "application/octet-stream"))
            return self.send(b"no encontrado", "text/plain; charset=utf-8", 404)
        if url.path not in API:
            return self.send(b"no encontrado", "text/plain; charset=utf-8", 404)
        try:
            body = API[url.path](q)
        except (KeyError, ValueError) as e:
            return self.send(json.dumps({"error": f"dato faltante o inválido: {e}"}).encode(), "application/json", 400)
        if isinstance(body, str):
            return self.send(body.encode(), "text/plain; charset=utf-8")
        return self.send(json.dumps(body).encode(), "application/json")

    do_POST = do_GET

    def log_message(self, format, *args):
        pass


if __name__ == "__main__":
    for name, v in VARIANTS.items():
        print(f"Variante '{name}': {len(v['idx'])} sitios, la región coincide con el más cercano por calle en "
              f"{v['json']['coincidencia_pct']} % de los vértices")
    server = ThreadingHTTPServer(("0.0.0.0", PUERTO), Handler)
    print(f"\nAbre http://localhost:{PUERTO}")
    print(f"ESP32 (misma red WiFi): http://{local_ip()}:{PUERTO}/api/panico   ·   Ctrl+C para salir")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.server_close()
