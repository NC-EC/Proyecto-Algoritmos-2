# Planeador de rutas en San Salvador

Situación Problema 2 de Análisis y diseño de algoritmos avanzados (Gpo 602).

## Instalación

Lo probamos con Python 3.12 en Windows y con Python 3.15.2 en macOS.

```
python -m venv .venv
.venv\Scripts\activate          # Windows
source .venv/bin/activate       # macOS / Linux
pip install osmnx simpleai==0.8.3 geopy matplotlib pandas
```

Para revisar que todo quedó instalado:

```
python -c "import osmnx, simpleai, geopy; print(osmnx.__version__)"
```

## Cómo correrlo

```
python app.py
```

Después se abre http://localhost:8000 en el navegador. La primera vez, `app.py` (o cualquiera de los componentes) descarga el mapa de OpenStreetMap a `cache/`, así que necesita internet.

Los experimentos de cada componente y las pruebas se corren con:

```
python componente1_kdtree.py
python componente2_rutas.py
python componente3_emergencias.py
python -m unittest discover tests
```

Cada componente vuelve a generar sus CSV en `resultados/` y sus figuras en `figuras/`.

El botón de pánico (`esp32/boton_panico.py`) corre en una ESP32 con MicroPython. Sin la placa, el botón "Simular alerta" de la página hace lo mismo.
