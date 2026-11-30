# Plan del proyecto: planeador de rutas en San Salvador

Situación Problema 2 · Análisis y diseño de algoritmos avanzados (Gpo 602).
Este archivo lista lo que falta por fase para repartirnos el trabajo. Pongan su nombre en **Responsable** y marquen `[x]` cuando una tarea tenga su evidencia (código, CSV o figura).

## Estado general

| Fase | Estado | Rúbrica | Responsable |
|---|---|---|---|
| 0. Entorno y mapa | ✅ Terminada | Base de todo | Nestor |
| 1. Árbol KD (Componente 1) | ✅ Terminada | 25 pts | Nestor |
| 2. Planeador de rutas (Componente 2) | ✅ Terminada | 25 pts | Paul |
| 3. Servicio de emergencias (Componente 3) | ✅ Terminada | 25 pts | Raymundo |
| 4. Integración (`app.py`, página web) | ✅ Terminada | 10 pts + hasta 5 extra en el examen | Raymundo |
| 5. Reporte y video | 🟡 Faltan 2 conclusiones, Figuras 6-7 y el video | 15 pts | Todos |

## Reglas que aplican a todo el proyecto

- Mapas solo con **OSMnx** (OpenStreetMap).
- Algoritmos de búsqueda **solo con SimpleAI o implementación propia**. No usar `nx.shortest_path`, `ox.shortest_path`, `nx.astar_path`, `nx.dijkstra_path` ni similares.
- El árbol KD y el Voronoi son **implementación propia**; no se usan scipy ni shapely para ellos (ver `LIBRERIAS.md`).
- Todo número del reporte sale de un CSV en `resultados/` generado por un script. Nada se copia a mano.
- El reporte **no lleva código**.
- Antes de subir: `python -m unittest discover tests` debe pasar.

## Lo que ya existe

| Archivo | Para qué sirve |
|---|---|
| `config.py` | Zona, radio (7,000 m), semilla (2026), rutas de archivos y límite de 60 s por búsqueda |
| `mapa.py` | `load_map()` carga los grafos (lat/lon y UTM) desde `cache/`; `build_adjacency(G)` da la lista de adyacencia `adj` y la inversa `adj_inv`; `latlon_to_xy()` convierte coordenadas |
| `kdtree.py` | `build_kd_tree`, `search_kd_tree`, `nearest_neighbor`, `exhaustive_nearest` |
| `componente1_kdtree.py` | Experimentos del Componente 1 |
| `tests/test_kdtree.py` | 11 pruebas del árbol KD |

Para trabajar: instalar el entorno (`LIBRERIAS.md`) y correr `python mapa.py` una vez; descarga el mapa a `cache/` (no se sube al repo).

---

## Fase 2. Planeador de rutas

**Objetivo:** comparar 7 algoritmos y elegir el algoritmo por defecto del planeador con datos.

- [x] Formulación como problema de búsqueda: estados, estado inicial, acciones, modelo de transición, prueba del objetivo y costo (para el reporte).
- [x] `busquedas.py`: clase `MapSearchProblem` (subclase de `SearchProblem` de SimpleAI) con `actions`, `result`, `is_goal`, `cost` y `heuristic`.
  - [x] Heurística: distancia en línea recta con haversine (no sobreestima, así A* es óptimo). Validarla contra `ox.distance.great_circle`.
  - [x] Límite de 60 s por ejecución; "no terminó" es un resultado válido.
  - [x] Contador de nodos expandidos.
- [x] Los 7 algoritmos: BFS, DFS, UCS, IDDFS, primero el mejor (greedy) y A* con SimpleAI; **bidireccional** con implementación propia (SimpleAI no la trae), usando `adj` y `adj_inv`.
- [x] `tests/test_busquedas.py`: heurística contra `great_circle`, UCS y A* dan el mismo costo, bidireccional en un grafo pequeño.
- [x] `componente2_rutas.py`:
  - [x] 5 parejas ≤ 1 km, 5 entre 1 y 5 km y 5 > 5 km (semilla fija) → `resultados/parejas.csv`.
  - [x] Los 7 algoritmos en cada pareja: tiempo, costo (m), aristas, tiempo de viaje, nodos expandidos, terminó sí/no, costo / costo óptimo → `resultados/rutas_minimo.csv`.
  - [x] Banco extenso: 20 parejas por categoría → `resultados/rutas_extenso.csv`.
  - [x] Generalización: repetir con costo = tiempo de viaje → `resultados/rutas_travel_time.csv`.
  - [x] Figuras: tiempo por algoritmo y categoría (escala log), costo contra el óptimo, mapa con las 7 rutas de una pareja.
- [x] Elegir el **algoritmo por defecto** con tiempo y calidad (completitud, optimalidad, tiempo, espacio).

| Responsable | Paul |
|---|---|

## Fase 3. Servicio de emergencias

**Objetivo:** dividir el mapa en regiones de hospitales con Voronoi y trazar la ruta al hospital de la región.

- [x] `emergencias.py`: hospitales y centros de salud de OSM, centroide en UTM, sin duplicados (39 sitios), y vértice más cercano con **nuestro árbol KD** → `resultados/hospitales.csv`.
- [x] `voronoi.py`: método incremental de las diapositivas; región de cada hospital = intersección de semiplanos de las mediatrices, recortada al casco convexo del mapa (Graham). Todo implementación propia, sin `shapely`.
- [x] Validación propia del Voronoi → `resultados/voronoi_validacion.csv`:
  - [x] 10,000 puntos aleatorios: la región que los contiene es la del hospital más cercano por fuerza bruta (100 %).
  - [x] Cada hospital está dentro de su región.
  - [x] La suma de áreas es igual al área del casco convexo.
  - [x] Las regiones no se traslapan.
  - [x] Cada región es convexa.
- [x] `tests/test_voronoi.py` y `tests/test_emergencias.py`: las pruebas anteriores más el ejemplo de 5 puntos del profe hecho a mano.
- [x] Aplicación: ubicación → región → hospital → ruta con el algoritmo por defecto de la Fase 2 (A*).
- [x] `componente3_emergencias.py`:
  - [x] Figuras: mapa particionado, construcción incremental, ejemplos (uno junto a una frontera) y Voronoi contra "por calle".
  - [x] Ventaja: región + 1 ruta A* contra A* a los 39 hospitales (100 ubicaciones) → `resultados/emergencias_tiempos.csv`.
  - [x] Limitación: los 13,662 vértices, % que coincide con el hospital más cercano **por calle** (Dijkstra hacia atrás) y metros de más → `resultados/emergencias_coincidencia.csv`.

| Responsable | Raymundo |
|---|---|

## Fase 4. Integración

**Objetivo:** un solo programa con las tres funciones.

- [x] `app.py` + `static/index.html`: página web local (`python app.py` y abrir `localhost:8000`), solo con la biblioteca estándar.
  - [x] Modo vértice: un clic da el vértice más cercano con el árbol KD y lo compara con la búsqueda exhaustiva.
  - [x] Modo ruta: clic en origen y destino, algoritmo por defecto o elegido, animación de los nodos explorados y "Comparar los 7".
  - [x] Modo emergencia: **regiones de Voronoi** coloreadas, ruta al hospital de la región, variante "con urgencias", construcción paso a paso y punto peor atendido.
- [x] Botón de pánico físico con ESP32 (`esp32/boton_panico.py`); sin la placa, el botón "Simular alerta" hace lo mismo.

| Responsable | Raymundo |
|---|---|

## Fase 5. Reporte y video

**Reporte** (Google Doc del equipo; mismo estilo que la SP1; sin código):

- [x] Portada
- [x] Introducción
- [x] 1. Descripción de la aplicación
- [x] 2. Resultados de la evaluación del árbol KD
- [x] 3. Resultados de la evaluación de algoritmos de búsqueda (faltan las Figuras 6 y 7)
- [x] 4. Resultados de la evaluación del sistema de emergencias
- [ ] 5. Conclusiones personales: **una por integrante**, con hallazgos concretos y números
  - [ ] Nestor
  - [ ] Paul
  - [x] Raymundo
- [x] Referencias completas (APA 7)

**Video** (corto): muestra cómo se usa la aplicación y cómo se ven los resultados; no explica código.

- [x] Guion: zona del mapa → vértice más cercano → ruta y cambio de algoritmo → emergencia con regiones de Voronoi → botón físico.
- [ ] Grabación y edición.

El póster ya no se hace.

| Responsable | Todos (video: Raymundo) |
|---|---|

## Cómo nos dividimos (propuesta)

Las fases 2 y 3 se pueden trabajar en paralelo: la 3 solo necesita de la 2 el nombre del algoritmo por defecto para trazar la ruta (mientras tanto puede usar A*). La 4 necesita las dos. El reporte de cada sección lo puede empezar quien hizo esa fase.
