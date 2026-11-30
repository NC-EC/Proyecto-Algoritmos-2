# Fase 2 · Plan de trabajo para Claude Code

Responsable: Paul. Este archivo es la guía que sigue Claude Code para terminar la Fase 2 de `PLAN.md`
(planeador de rutas, Componente 2). Cada paso dice qué hacer, qué archivo genera y cómo se comprueba.
No pasar al siguiente paso si la comprobación falla.

## Reglas (no negociables)

- Búsquedas **solo con SimpleAI o implementación propia**. Prohibido `nx.shortest_path`, `ox.shortest_path`,
  `nx.astar_path`, `nx.dijkstra_path`, `ox.routing.shortest_path` y similares. OSMnx solo para cargar y dibujar.
- Todo número del reporte sale de un CSV en `resultados/` generado por script. Nada se copia a mano.
- Todo lo configurable (semilla, límite de 60 s, rutas de archivos) se toma de `config.py`.
- El mapa se carga con `mapa.load_map()` y las listas con `mapa.build_adjacency(G)`. No se vuelve a descargar.
- Estilo de los archivos de la Fase 2: funciones, variables y clases en inglés con nombres cortos
  (`run`, `pick_pairs`, `path_stats`). Muy pocos comentarios, de una línea y en español. Sin docstrings de triple
  comilla y sin anotaciones de tipo (nada de `x: int` ni `-> list`). Separadores `#----` como el resto del repo.
  Textos que ve el usuario (prints, columnas de CSV, figuras) en español.
  No modificar archivos de otras fases (`kdtree.py`, `componente1_kdtree.py`, `mapa.py`).
- Antes de cada commit: `python -m unittest discover tests` debe pasar.
- Trabajar en la rama `fase2`. Un commit por paso. `cache/` no se sube.

## Lo que ya está hecho

- `busquedas.py`: `MapSearchProblem` (subclase de `SearchProblem`), `haversine`, `get_coords`, `max_speed`,
  `path_stats`, límite de tiempo (`Timeout` lanzado desde `actions`), contador `problem.expanded` (en `actions`),
  `bidirectional` propia por capas y `run(name, problem)`, que ejecuta cualquiera de los 7 algoritmos con
  `graph_search=True` y devuelve `{"path", "time", "done", "expanded"}`.
- `tests/test_busquedas.py`: 10 pruebas (heurística contra `great_circle`, UCS = A*, bidireccional, ejemplo 3
  de las diapositivas, límite de tiempo, los 7 algoritmos dan rutas válidas).
- No cambiar la formulación ni la bidireccional sin avisar a Paul: siguen las diapositivas del profesor.

## Decisiones tomadas

| Tema | Decisión | Por qué |
|---|---|---|
| Estado | ID del vértice | Hashable; el mapa es dato fijo del problema, como en la tarea del laberinto |
| Acción / transición | El vértice sucesor; `result` lo devuelve | Igual que la tarea del laberinto |
| Costo | `length` (m); generalización con `travel_time` (s) | `length` es lo que pide el enunciado |
| Heurística | Haversine a la meta; con `travel_time`, haversine / velocidad máxima del mapa | No sobreestima → A* óptimo |
| Búsqueda de grafo | `graph_search=True` en los 6 de SimpleAI | Como en las tareas; sin esto hay ciclos |
| Bidireccional | Dos BFS por capas (`adj` y `adj_inv`), marca y padre al meter a la cola, avanza la frontera menor, se detiene cuando un vértice nuevo ya está del otro lado | Convención de las diapositivas; óptima en aristas, no en metros |
| Distancia para clasificar parejas | `geopy.distance.distance` (geodésica) entre los dos vértices | Es la que usa el enunciado |
| Categorías | Corta: 100–1000 m · Media: 1000–5000 m · Larga: > 5000 m | El mínimo de 100 m evita parejas triviales de vértices vecinos |
| Selección de parejas | Muestreo con rechazo con `random.Random(config.SEMILLA)` hasta llenar cada categoría | Reproducible |
| Costo óptimo de referencia | El de UCS (con el mismo peso) | UCS es óptimo con costos no negativos |
| Medición de tiempo | `time.perf_counter`, `gc.collect()` antes de cada corrida, mediana de 3 repeticiones; si no termina en 60 s no se repite | Los tiempos de ms son ruidosos; repetir un timeout gasta minutos sin información |
| Comparación justa | Reportar nodos expandidos además del tiempo | SimpleAI crea un objeto por nodo y la bidireccional usa diccionarios |
| Algoritmo por defecto | Entre los que terminan el 100 % y dan siempre la ruta óptima en metros, el de menor mediana de tiempo | Un planeador debe dar la ruta más corta; luego, la más rápida de calcular |

Notas ya medidas (para no sorprenderse): IDDFS termina pero tarda hasta ~15 s en parejas de 10 km y, con
`graph_search=True`, sus rutas no son mínimas en aristas; DFS da rutas de 50–100 km; Greedy es el más rápido
pero no óptimo; BFS y bidireccional son óptimos en aristas, no en metros.

## Pasos

### Paso 1. Revisión inicial
- Correr `python -m unittest discover tests` y `python mapa.py` (no descarga, usa `cache/`). Debe generar
  `resultados/entorno.json` y `figuras/mapa.png` en esta computadora.
- Comprobación: pruebas en verde y los dos archivos existen.

### Paso 2. Parejas → `resultados/parejas.csv`
- Script `componente2_rutas.py`, función `pick_pairs(adj, coords, n, rnd)`.
- Banco mínimo: 5 por categoría. Banco extenso: 20 por categoría, que **incluye** las 5 del mínimo
  (las primeras 5 de cada categoría son el banco mínimo).
- Columnas: `pareja, banco, categoria, origen, destino, lat_origen, lon_origen, lat_destino, lon_destino,
  distancia_recta_m`.
- Comprobación: 60 filas, 20 por categoría, 15 marcadas como mínimo, todas las distancias dentro de su rango,
  sin parejas repetidas; al correr dos veces el CSV sale idéntico.

### Paso 3. Banco mínimo → `resultados/rutas_minimo.csv`
- Los 7 algoritmos en las 15 parejas, costo = `length`.
- Columnas: `pareja, categoria, distancia_recta_m, algoritmo, termino, tiempo_s, costo_m, aristas,
  tiempo_viaje_s, expandidos, costo_relativo` (`costo_m / costo_m de UCS`; vacío si no terminó).
- Comprobación: 105 filas; UCS y A* tienen `costo_relativo` = 1 (tolerancia 1e-9); toda ruta es válida
  (aristas existentes, empieza en el origen y acaba en el destino).

### Paso 4. Banco extenso → `resultados/rutas_extenso.csv`
- Igual que el paso 3 con las 60 parejas. Mismas columnas.
- Comprobación: 420 filas; las mismas condiciones del paso 3.

### Paso 5. Generalización → `resultados/rutas_travel_time.csv`
- Las 60 parejas con costo = `travel_time` (`weight="travel_time"`, `vmax=max_speed(adj)`).
- Mismas columnas, pero `costo_relativo` se calcula con el tiempo de viaje contra UCS con `travel_time`.
- Comprobación: UCS y A* con `costo_relativo` = 1; reportar cuántas rutas óptimas en tiempo difieren de las
  óptimas en metros.

### Paso 6. Resumen → `resultados/rutas_resumen.csv`
- Por algoritmo, categoría y peso (`length` / `travel_time`), a partir del banco extenso y de travel time:
  `% terminó, mediana tiempo_s, mediana expandidos, media costo_relativo, % rutas óptimas`.
- Elegir el algoritmo por defecto con la regla de la tabla de decisiones y guardarlo en el mismo CSV
  (columna `por_defecto`). Agregar `ALGORITMO_DEFECTO = "<nombre>"` a `config.py` (la Fase 3 lo usa).
- Comprobación: el algoritmo elegido cumple la regla en las tres categorías.

### Paso 7. Figuras → `figuras/`
- `rutas_tiempos.png`: tiempo por algoritmo y categoría, escala logarítmica (banco extenso).
- `rutas_costo_relativo.png`: costo relativo contra el óptimo por algoritmo y categoría.
- `rutas_mapa.png`: las 7 rutas de una pareja larga del banco mínimo sobre el mapa, una por color, con
  leyenda (se puede dibujar con `ox.plot_graph_routes`; solo dibuja, no busca).
- Todos los textos de las figuras en español. Comprobación: abrir cada imagen y revisar que se lea.

### Paso 8. Cierre
- Correr todo de cero: `python componente2_rutas.py` regenera todos los CSV y figuras sin errores.
- Pruebas en verde. Marcar en `PLAN.md` las casillas de la Fase 2 y poner "Paul" como responsable.
- Escribir en `resultados/fase2_notas.md` un resumen con los números clave (leídos de los CSV) para la
  sección 3 del reporte: tiempos por categoría, optimalidad, nodos expandidos, algoritmo por defecto y por qué.
