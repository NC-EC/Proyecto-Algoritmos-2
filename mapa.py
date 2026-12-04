import json
import platform
import subprocess
import sys
from datetime import datetime
from importlib.metadata import version

import osmnx as ox
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from pyproj import Transformer
from shapely.geometry import Point

import config


def _cpu_name():
    try:
        import winreg
        key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0")
        name, _ = winreg.QueryValueEx(key, "ProcessorNameString")
        return name.strip()
    except (ImportError, OSError):
        if platform.system() == "Darwin":
            return subprocess.run(["sysctl", "-n", "machdep.cpu.brand_string"],
                                  capture_output=True, text=True).stdout.strip()
        return platform.processor()


def _prepare_folders():
    for folder in (config.CACHE_DIR, config.RESULTADOS_DIR, config.FIGURAS_DIR, config.OSMNX_HTTP_CACHE_DIR):
        folder.mkdir(parents=True, exist_ok=True)

    ox.settings.cache_folder = str(config.OSMNX_HTTP_CACHE_DIR)


def download_map():
    _prepare_folders()

    print(f"Descargando '{config.ZONA}' (radio {config.RADIO} m, red '{config.TIPO_RED}')...")
    G_raw = ox.graph_from_address(config.ZONA, dist=config.RADIO, network_type=config.TIPO_RED)
    n_raw, m_raw = G_raw.number_of_nodes(), G_raw.number_of_edges()

    G = ox.truncate.largest_component(G_raw, strongly=True)
    n_scc, m_scc = G.number_of_nodes(), G.number_of_edges()

    G = ox.routing.add_edge_speeds(G)
    G = ox.routing.add_edge_travel_times(G)

    G_proj = ox.project_graph(G)

    ox.save_graphml(G, config.GRAFO_LATLON_PATH)
    ox.save_graphml(G_proj, config.GRAFO_PROJ_PATH)

    info = {
        "zona": config.ZONA,
        "radio_m": config.RADIO,
        "tipo_red": config.TIPO_RED,
        "fecha_descarga": datetime.now().isoformat(timespec="seconds"),
        "vertices_descargados": n_raw,
        "aristas_descargadas": m_raw,
        "vertices_componente_fuerte": n_scc,
        "aristas_componente_fuerte": m_scc,
        "crs_proyectado": str(G_proj.graph["crs"]),
        "osmnx_version": ox.__version__,
    }
    with open(config.MAPA_INFO_PATH, "w", encoding="utf-8") as f:
        json.dump(info, f, indent=2, ensure_ascii=False)

    return G, G_proj, info


def load_map(force_download=False):
    _prepare_folders()
    cached = (config.GRAFO_LATLON_PATH.exists() and config.GRAFO_PROJ_PATH.exists()
              and config.MAPA_INFO_PATH.exists())

    if force_download or not cached:
        return download_map()

    G = ox.load_graphml(config.GRAFO_LATLON_PATH)
    G_proj = ox.load_graphml(config.GRAFO_PROJ_PATH)
    with open(config.MAPA_INFO_PATH, encoding="utf-8") as f:
        info = json.load(f)
    return G, G_proj, info


def build_adjacency(G):
    best = {}
    n_parallel = 0
    n_loops = 0

    for u, v, data in G.edges(data=True):
        if u == v:
            n_loops += 1
            continue
        length = float(data["length"])
        travel_time = float(data["travel_time"])
        if (u, v) in best:
            n_parallel += 1
            if length < best[(u, v)][0]:
                best[(u, v)] = (length, travel_time)
        else:
            best[(u, v)] = (length, travel_time)

    adj = {node: [] for node in G.nodes}
    adj_inv = {node: [] for node in G.nodes}
    for (u, v), (length, travel_time) in best.items():
        adj[u].append((v, length, travel_time))
        adj_inv[v].append((u, length, travel_time))

    return adj, adj_inv, n_parallel, n_loops


def latlon_to_xy(lat, lon, crs):
    point, _ = ox.projection.project_geometry(Point(lon, lat), crs="EPSG:4326", to_crs=crs)
    return point.x, point.y


def make_transformer(crs):
    return Transformer.from_crs("EPSG:4326", crs, always_xy=True)


def save_environment():
    libs = ["osmnx", "networkx", "simpleai", "geopy", "shapely", "pyproj", "geopandas", "matplotlib", "pandas"]
    env = {
        "fecha": datetime.now().isoformat(timespec="seconds"),
        "python": sys.version.split()[0],
        "sistema_operativo": f"{platform.system()} {platform.release()} ({platform.version()})",
        "procesador": _cpu_name(),
        "librerias": {lib: version(lib) for lib in libs},
    }
    with open(config.ENTORNO_PATH, "w", encoding="utf-8") as f:
        json.dump(env, f, indent=2, ensure_ascii=False)
    return env


def plot_map(G, info, path):
    fig, ax = ox.plot_graph(G, show=False, close=False, bgcolor="white", node_size=0,
                            edge_color="#2b2b2b", edge_linewidth=0.3, figsize=(10, 10))
    ax.set_title(f"Red vial de {info['zona']} (radio {info['radio_m']} m)\n"
                 f"{info['vertices_componente_fuerte']:,} vértices, {info['aristas_componente_fuerte']:,} aristas · "
                 f"OSM descargado el {info['fecha_descarga'][:10]} · © colaboradores de OpenStreetMap",
                 fontsize=10)
    fig.savefig(path, dpi=200, bbox_inches="tight", facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    G, G_proj, info = load_map()

    print("\n--- Mapa ---")
    print(f"Fecha de descarga: {info['fecha_descarga']}")
    print(f"Descargado:                 {info['vertices_descargados']:>7,} vértices, {info['aristas_descargadas']:>7,} aristas")
    print(f"Componente fuertemente con.: {info['vertices_componente_fuerte']:>7,} vértices, "
          f"{info['aristas_componente_fuerte']:>7,} aristas")
    print(f"CRS proyectado: {info['crs_proyectado']}")
    if info["vertices_componente_fuerte"] > config.MAX_VERTICES_SUGERIDO:
        print(f"AVISO: el grafo pasa de {config.MAX_VERTICES_SUGERIDO:,} vértices; considera RADIO = 6000.")

    adj, adj_inv, n_parallel, n_loops = build_adjacency(G)
    n_edges_adj = sum(len(lst) for lst in adj.values())
    print("\n--- Lista de adyacencia ---")
    print(f"Vértices: {len(adj):,} · aristas dirigidas: {n_edges_adj:,}")
    print(f"Aristas paralelas descartadas (se quedó la más corta): {n_parallel:,} · lazos descartados: {n_loops:,}")
    sin_salida = sum(1 for lst in adj.values() if not lst)
    print(f"Vértices sin sucesores: {sin_salida} (debe ser 0 en la componente fuertemente conexa)")

    crs = G_proj.graph["crs"]
    node = next(iter(G.nodes))
    lat, lon = G.nodes[node]["y"], G.nodes[node]["x"]
    x1, y1 = latlon_to_xy(lat, lon, crs)
    x2, y2 = make_transformer(crs).transform(lon, lat)
    xg, yg = G_proj.nodes[node]["x"], G_proj.nodes[node]["y"]
    print("\n--- Conversión lat/lon -> UTM (vértice de prueba) ---")
    print(f"Vértice {node}: lat {lat:.6f}, lon {lon:.6f}")
    print(f"OSMnx:  x = {x1:.3f} m, y = {y1:.3f} m")
    print(f"pyproj: x = {x2:.3f} m, y = {y2:.3f} m")
    print(f"G_proj: x = {xg:.3f} m, y = {yg:.3f} m")
    diff = max(abs(x1 - x2), abs(y1 - y2), abs(x1 - xg), abs(y1 - yg))
    print(f"Diferencia máxima: {diff * 1000:.6f} mm ({'OK' if diff < 0.001 else 'REVISAR'})")

    env = save_environment()
    plot_map(G, info, config.FIGURA_MAPA_PATH)
    print("\n--- Archivos ---")
    print(f"Python {env['python']} · {env['procesador']}")
    print(f"{config.GRAFO_LATLON_PATH.relative_to(config.BASE_DIR)}")
    print(f"{config.GRAFO_PROJ_PATH.relative_to(config.BASE_DIR)}")
    print(f"{config.MAPA_INFO_PATH.relative_to(config.BASE_DIR)}")
    print(f"{config.ENTORNO_PATH.relative_to(config.BASE_DIR)}")
    print(f"{config.FIGURA_MAPA_PATH.relative_to(config.BASE_DIR)}")
