from pathlib import Path

ZONA = "San Salvador, El Salvador"
RADIO = 7000
TIPO_RED = "drive"
MAX_VERTICES_SUGERIDO = 40000

SEMILLA = 2026

LIMITE_BUSQUEDA_S = 60

ALGORITMO_DEFECTO = "A*"

BASE_DIR = Path(__file__).resolve().parent
CACHE_DIR = BASE_DIR / "cache"
RESULTADOS_DIR = BASE_DIR / "resultados"
FIGURAS_DIR = BASE_DIR / "figuras"

GRAFO_LATLON_PATH = CACHE_DIR / "san_salvador_latlon.graphml"
GRAFO_PROJ_PATH = CACHE_DIR / "san_salvador_utm.graphml"
MAPA_INFO_PATH = RESULTADOS_DIR / "mapa_info.json"
ENTORNO_PATH = RESULTADOS_DIR / "entorno.json"
FIGURA_MAPA_PATH = FIGURAS_DIR / "mapa.png"

OSMNX_HTTP_CACHE_DIR = CACHE_DIR / "osmnx_http"
