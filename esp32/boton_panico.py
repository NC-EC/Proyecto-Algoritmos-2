import time

import network
from machine import Pin

try:
    import urequests as requests
except ImportError:
    import requests

import pantalla

from secretos import SERVIDOR, WIFI_PASSWORD, WIFI_SSID

PIN_BOTON = 10
VARIANTE = "urgencias"
LATIDO_S = 10


def mostrar(lineas):
    pantalla.fb.fill(0)
    for i, linea in enumerate(lineas):
        pantalla.fb.text(linea, 0, i * 16)
    pantalla.mostrar()
    print(" | ".join(lineas))

def conectar():
    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)
    wlan.config(txpower=8.5)
    if not wlan.isconnected():
        wlan.connect(WIFI_SSID, WIFI_PASSWORD)
        for _ in range(60):
            if wlan.isconnected():
                break
            time.sleep(0.25)
    return wlan.isconnected()


def pedir(ruta):
    r = requests.get(SERVIDOR + ruta)
    texto = r.text
    r.close()
    return texto

boton = Pin(PIN_BOTON, Pin.IN, Pin.PULL_UP)
pantalla.iniciar()
mostrar(["Conectando WiFi..."])
while not conectar():
    mostrar(["Sin WiFi", WIFI_SSID[:16], "reintentando"])
mostrar(["Listo", "Presiona en", "una emergencia"])

ultimo_latido = 0
while True:
    if boton.value() == 0:
        mostrar(["EMERGENCIA", "buscando ruta..."])
        try:
            nombre, distancia, minutos = pedir("/api/panico?variante=" + VARIANTE).split("|")
            corte = nombre.rfind(" ", 0, 17)
            if corte < 1:
                corte = 16
            mostrar([nombre[:corte], nombre[corte:].strip()[:16], distancia, "Llegas en " + minutos])
        except Exception as e:
            mostrar(["Sin servidor", str(e)[:16]])
        while boton.value() == 0:
            time.sleep(0.05)
    if time.time() - ultimo_latido >= LATIDO_S:
        try:
            pedir("/api/latido")
        except Exception:
            pass
        ultimo_latido = time.time()
    time.sleep(0.05)
