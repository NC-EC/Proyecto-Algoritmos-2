# Fase 2 · Notas para la sección 3 del reporte

Datos de `rutas_minimo.csv`, `rutas_extenso.csv`, `rutas_travel_time.csv`, `rutas_pesos.csv` y `rutas_resumen.csv`.
Categorías según la distancia geodésica entre origen y destino: corta (100 m a 1 km), media (1 a 5 km) y larga
(más de 5 km). El banco extenso tiene 20 parejas por categoría; el mínimo, las primeras 5 de cada una.
Los tiempos son la mediana de 3 corridas y cambian entre ejecuciones y computadoras; lo demás se repite igual.

## Formulación como problema de búsqueda

- **Estados:** los vértices del grafo (su ID). El mapa es un dato fijo del problema.
- **Estado inicial:** el vértice de origen.
- **Acciones:** moverse a uno de los sucesores del vértice actual, respetando el sentido de las calles.
- **Modelo de transición:** el resultado de la acción es el vértice sucesor elegido.
- **Prueba del objetivo:** el vértice actual es el destino.
- **Costo:** la longitud de la arista en metros (`length`); en la generalización, su tiempo de viaje en segundos.
- **Heurística:** distancia haversine al destino (en la generalización, dividida entre la velocidad máxima).
- Los algoritmos de SimpleAI corren como búsqueda de grafo; la bidireccional es implementación propia (dos BFS).

## Completitud

De 945 filas en los tres bancos, 0 corridas no terminaron en 60 s. La más lenta del banco extenso fue
IDDFS con 35.2 s.

## Tiempo (mediana en milisegundos, costo en metros)

| Algoritmo | Corta | Media | Larga | Todas |
|---|---|---|---|---|
| BFS | 3.20 | 48.38 | 181.69 | 48.38 |
| DFS | 369.24 | 291.13 | 604.90 | 382.53 |
| UCS | 3.23 | 59.80 | 205.71 | 59.80 |
| IDDFS | 12.77 | 460.16 | 5,130.26 | 431.66 |
| Bidireccional | 0.35 | 2.96 | 9.49 | 2.96 |
| Greedy | 0.45 | 1.96 | 3.66 | 1.78 |
| A* | 1.06 | 19.23 | 75.23 | 19.23 |

- Menor mediana por categoría: corta, Bidireccional; media, Greedy; larga, Greedy.
- El tiempo de IDDFS es el que más crece con la distancia: de 12.77 ms en cortas a 5,130.26 ms en largas.
- La comparación de tiempos depende también de la implementación: SimpleAI crea un objeto por nodo y nuestra
  bidireccional usa diccionarios y colas. Por eso conviene mirar además los nodos expandidos.

## Optimalidad (longitud en metros)

Costo relativo medio (1 = igual que UCS):

| Algoritmo | Corta | Media | Larga | Todas |
|---|---|---|---|---|
| BFS | 1.060 | 1.157 | 1.186 | 1.134 |
| DFS | 52.659 | 21.838 | 11.539 | 28.679 |
| UCS | 1.000 | 1.000 | 1.000 | 1.000 |
| IDDFS | 1.878 | 1.928 | 2.201 | 2.003 |
| Bidireccional | 1.170 | 1.184 | 1.190 | 1.181 |
| Greedy | 1.082 | 1.264 | 1.223 | 1.190 |
| A* | 1.000 | 1.000 | 1.000 | 1.000 |

Porcentaje de rutas óptimas:

| Algoritmo | Corta | Media | Larga | Todas |
|---|---|---|---|---|
| BFS | 40 % | 5 % | 0 % | 15 % |
| DFS | 0 % | 0 % | 0 % | 0 % |
| UCS | 100 % | 100 % | 100 % | 100 % |
| IDDFS | 20 % | 0 % | 0 % | 6.67 % |
| Bidireccional | 35 % | 0 % | 0 % | 11.67 % |
| Greedy | 40 % | 0 % | 0 % | 13.33 % |
| A* | 100 % | 100 % | 100 % | 100 % |

- UCS y A* dieron la ruta óptima en las 60 parejas.
- BFS y la bidireccional minimizan aristas, no metros. Las dos dieron rutas con el mismo número de aristas en 60 de 60 parejas.
- IDDFS, con búsqueda de grafo, no garantiza el mínimo de aristas: usó más aristas que BFS en 53 de 60 parejas.
- Greedy es rápido, pero solo encontró la ruta óptima en el 13.33 % de las parejas.
- DFS no sirve para rutas: sus caminos miden de 2.5 a 209.0 km.

## Espacio y esfuerzo (mediana de nodos expandidos)

| Algoritmo | Corta | Media | Larga | Todas |
|---|---|---|---|---|
| BFS | 406 | 3,592 | 8,914 | 3,592 |
| DFS | 5,488 | 5,214 | 7,971 | 6,238 |
| UCS | 282 | 3,492 | 8,358 | 3,492 |
| IDDFS | 2,568 | 64,576 | 434,780 | 58,280 |
| Bidireccional | 124 | 1,214 | 3,779 | 1,214 |
| Greedy | 28 | 103 | 174 | 98 |
| A* | 68 | 896 | 2,454 | 878 |

- A* no expandió más nodos que UCS en ninguna pareja (0 casos). La mediana de la razón UCS / A* por pareja es 3.85 en nodos y 2.99 en tiempo.
- En 3 de 60 parejas A* tardó más que UCS, aunque expandió menos o igual: calcular la heurística tiene un costo.
- Los nodos expandidos son una medida indirecta de la memoria: no se midió la memoria usada.
- IDDFS vuelve a expandir los mismos nodos en cada límite de profundidad, y por eso su conteo es tan alto.

## Algoritmo por defecto: A*

Regla: entre los algoritmos que terminan el 100 % de las veces y dan la ruta óptima en metros en las tres
categorías del banco extenso, el de menor mediana de tiempo.

- Solo UCS y A* cumplen las dos primeras condiciones.
- Mediana de tiempo en las 60 parejas: A* 19.23 ms contra UCS 59.80 ms.
- A* también tiene la mediana más baja de los dos en cada categoría.
- Greedy tiene la mediana global más baja (1.78 ms), pero no garantiza la ruta más corta.

A* mantiene la optimalidad porque la heurística (haversine a la meta) no sobreestima la distancia por calle.

## Generalización: costo = tiempo de viaje

Heurística: haversine dividida entre la velocidad máxima del mapa. Las velocidades son las que estima OSMnx; no
incluyen tráfico ni semáforos.

Mediana de tiempo de cómputo (ms):

| Algoritmo | Corta | Media | Larga | Todas |
|---|---|---|---|---|
| BFS | 4.02 | 53.93 | 160.89 | 53.93 |
| DFS | 440.47 | 375.86 | 546.20 | 430.85 |
| UCS | 4.69 | 103.83 | 268.31 | 103.83 |
| IDDFS | 21.29 | 594.20 | 4,409.81 | 454.53 |
| Bidireccional | 0.43 | 3.38 | 8.82 | 3.27 |
| Greedy | 0.58 | 2.39 | 3.60 | 2.05 |
| A* | 3.41 | 53.81 | 171.45 | 50.91 |

Mediana de nodos expandidos:

| Algoritmo | Corta | Media | Larga | Todas |
|---|---|---|---|---|
| BFS | 406 | 3,592 | 8,914 | 3,592 |
| DFS | 5,488 | 5,214 | 7,971 | 6,238 |
| UCS | 332 | 3,657 | 8,345 | 3,413 |
| IDDFS | 2,568 | 64,576 | 434,780 | 58,280 |
| Bidireccional | 124 | 1,214 | 3,779 | 1,214 |
| Greedy | 28 | 103 | 174 | 98 |
| A* | 174 | 1,611 | 4,788 | 1,344 |

Porcentaje de rutas óptimas en tiempo de viaje:

| Algoritmo | Corta | Media | Larga | Todas |
|---|---|---|---|---|
| BFS | 40 % | 0 % | 0 % | 13.33 % |
| DFS | 0 % | 0 % | 0 % | 0 % |
| UCS | 100 % | 100 % | 100 % | 100 % |
| IDDFS | 20 % | 0 % | 0 % | 6.67 % |
| Bidireccional | 40 % | 0 % | 0 % | 13.33 % |
| Greedy | 30 % | 5 % | 0 % | 11.67 % |
| A* | 100 % | 100 % | 100 % | 100 % |

- UCS y A* dieron la ruta óptima en tiempo en las 60 parejas.
- A* ayuda menos que con metros: la mediana de la razón UCS / A* por pareja baja a 1.86 en nodos y 1.56 en tiempo. Al dividir entre la velocidad máxima, la heurística queda más lejos del costo real.
- La ruta más rápida es distinta de la más corta en 39 de 60 parejas (cortas 5, medias 15, largas 19; de 20 cada una).
- En esas 39 parejas, la ruta más rápida ahorra una mediana de 26.3 s (máximo 100.7 s) y recorre una mediana de 187 m más (máximo 1,198 m).

## Figuras

- `figuras/rutas_tiempos.png`: tiempo por algoritmo y categoría, escala logarítmica.
- `figuras/rutas_costo_relativo.png`: longitud contra la ruta óptima.
- `figuras/rutas_mapa.png`: las 7 rutas de la primera pareja larga del banco mínimo.
