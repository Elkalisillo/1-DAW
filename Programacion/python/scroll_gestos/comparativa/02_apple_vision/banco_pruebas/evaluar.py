"""
BANCO DE PRUEBAS 2/2: mide el % de aciertos de interacciones_vision_pro.py con tus grabaciones
y, con --optimizar, busca los ajustes que más aciertan para TU mano.

Ejecutar desde la carpeta scroll_gestos:
    .venv/bin/python comparativa/02_apple_vision/banco_pruebas/evaluar.py              (medir)
    .venv/bin/python comparativa/02_apple_vision/banco_pruebas/evaluar.py --optimizar  (mejorar)

Cómo se decide si una prueba es un acierto (en su ventana de tiempo):
  toque       -> exactamente 1 clic, sin clic derecho, zoom ni scroll
  doble       -> exactamente 2 clics marcados como doble toque
  mantener    -> 1 clic derecho y ningún clic
  arriba      -> scroll hacia arriba (contenido sube) y ningún clic
  abajo       -> scroll hacia abajo y ningún clic
  zoom_mas    -> al menos un zoom + y ningún zoom - ni clic
  zoom_menos  -> al menos un zoom - y ningún zoom + ni clic
  nada / trampa_* -> NINGÚN evento (ni clic, ni clic derecho, ni zoom, ni scroll)

Con --optimizar:
  - Si hay 2 o más sesiones, primero optimiza con todas menos la última y la usa para
    comprobar que los ajustes sirven con datos que no ha visto (para no "hacer trampa").
  - Después optimiza con todas y guarda los mejores en ajustes_optimos.json, que
    interacciones_vision_pro.py carga automáticamente al arrancar.
"""
import glob
import json
import os
import pickle
import random
import sys
from collections import Counter, defaultdict

import cv2

CARPETA = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(CARPETA))
import interacciones_vision_pro as iv  # noqa: E402

RUTA_AJUSTES = os.path.join(CARPETA, "ajustes_optimos.json")
SCROLL_MINIMO = 5            # unidades de scroll para que cuente como arrastre
SCROLL_TOLERADO = 3          # scroll "accidental" que se perdona en las demás pruebas
OBJETIVO = 95.0

# Ajustes que se optimizan: (mínimo, máximo, es_entero)
ESPACIO = {
    "CONFIANZA_MINIMA": (0.10, 0.60, False),
    "PELLIZCO_CERRAR": (0.12, 0.50, False),
    "HUECO_SOLTAR": (0.05, 0.35, False),
    "SEPARAR_PARA_SOLTAR": (0.04, 0.30, False),
    "FRAMES_CERRAR": (1, 4, True),
    "FRAMES_SOLTAR": (1, 4, True),
    "TOQUE_MAX": (0.20, 0.70, False),
    "DOBLE_TOQUE": (0.25, 0.70, False),
    "MANTENER": (0.45, 1.20, False),
    "ZONA_MUERTA": (0.010, 0.070, False),
    "ZOOM_PASO": (1.05, 1.35, False),
    "EURO_MIN_CORTE": (0.5, 4.0, False),
    "EURO_BETA": (0.5, 8.0, False),
}


# ---------------- Sesiones ----------------
def cargar_sesiones():
    sesiones = []
    for carpeta in sorted(glob.glob(os.path.join(CARPETA, "sesiones", "*"))):
        ruta_etq = os.path.join(carpeta, "etiquetas.json")
        if not os.path.exists(ruta_etq):
            continue
        with open(ruta_etq, encoding="utf-8") as f:
            etq = json.load(f)
        if not etq["pruebas"]:
            continue
        crudo, aspecto = detecciones(carpeta, len(etq["tiempos"]))
        n = min(len(crudo), len(etq["tiempos"]))
        sesiones.append({"nombre": os.path.basename(carpeta), "pruebas": etq["pruebas"],
                         "tiempos": etq["tiempos"][:n], "crudo": crudo[:n], "aspecto": aspecto})
    return sesiones


def detecciones(carpeta, total):
    """Pasa el vídeo por Apple Vision una sola vez y lo guarda (cache.pkl) para no repetirlo."""
    cache = os.path.join(carpeta, "cache.pkl")
    if os.path.exists(cache):
        with open(cache, "rb") as f:
            return pickle.load(f)
    video = cv2.VideoCapture(os.path.join(carpeta, "video.mp4"))
    crudo, aspecto, i = [], 16 / 9, 0
    while True:
        ok, frame = video.read()
        if not ok:
            break
        aspecto = frame.shape[1] / frame.shape[0]
        crudo.append(iv.detectar_crudo(frame))
        i += 1
        if i % 300 == 0:
            print(f"  analizando {os.path.basename(carpeta)}: {i}/{total} fotogramas...")
    video.release()
    with open(cache, "wb") as f:
        pickle.dump((crudo, aspecto), f)
    return crudo, aspecto


# ---------------- Simulación y puntuación ----------------
def aplicar(ajustes):
    for nombre, valor in ajustes.items():
        setattr(iv, nombre, valor)


def simular(sesion):
    """Pasa la sesión por la lógica del programa y devuelve los eventos con su momento."""
    g = iv.Interacciones()
    eventos = []
    for t, crudo in zip(sesion["tiempos"], sesion["crudo"]):
        ev = g.procesar(iv.filtrar(crudo), t, sesion["aspecto"])
        if ev["clic"]:
            eventos.append((t, "doble" if ev["doble"] else "clic"))
        if ev["derecho"]:
            eventos.append((t, "derecho"))
        if ev["zoom"]:
            eventos.append((t, "zoom+" if ev["zoom"] > 0 else "zoom-"))
        if ev["scroll"]:
            eventos.append((t, ("scroll", ev["scroll"])))
    return eventos


def resumir(eventos):
    c = Counter()
    for _, e in eventos:
        if isinstance(e, tuple):
            c["scroll"] += e[1]
        else:
            c[e] += 1
    c["clics"] = c["clic"] + c["doble"]
    return c


def acierta(tipo, c):
    sin_extras = c["derecho"] == 0 and c["zoom+"] == 0 and c["zoom-"] == 0
    if tipo == "toque":
        return c["clics"] == 1 and c["doble"] == 0 and sin_extras and abs(c["scroll"]) <= SCROLL_TOLERADO
    if tipo == "doble":
        return c["clics"] == 2 and c["doble"] == 1 and sin_extras and abs(c["scroll"]) <= SCROLL_TOLERADO
    if tipo == "mantener":
        return c["derecho"] == 1 and c["clics"] == 0 and c["zoom+"] == c["zoom-"] == 0
    if tipo == "arriba":     # mano arriba = contenido sube = scroll negativo
        return c["scroll"] <= -SCROLL_MINIMO and c["clics"] == 0 and sin_extras
    if tipo == "abajo":
        return c["scroll"] >= SCROLL_MINIMO and c["clics"] == 0 and sin_extras
    if tipo == "zoom_mas":
        return c["zoom+"] >= 1 and c["zoom-"] == 0 and c["clics"] == 0 and c["derecho"] == 0
    if tipo == "zoom_menos":
        return c["zoom-"] >= 1 and c["zoom+"] == 0 and c["clics"] == 0 and c["derecho"] == 0
    # nada y trampas
    return c["clics"] == 0 and sin_extras and abs(c["scroll"]) <= SCROLL_TOLERADO


def puntuar(sesiones):
    """Devuelve (acierto %, detalle por tipo, lista de fallos)."""
    por_tipo = defaultdict(lambda: [0, 0])
    fallos = []
    for s in sesiones:
        eventos = simular(s)
        pruebas = s["pruebas"]
        for k, p in enumerate(pruebas):
            # Ventana: desde que empieza la prueba hasta que empieza la siguiente
            fin = pruebas[k + 1]["inicio"] if k + 1 < len(pruebas) else float("inf")
            c = resumir([e for e in eventos if p["inicio"] <= e[0] < fin])
            ok = acierta(p["tipo"], c)
            por_tipo[p["tipo"]][0] += ok
            por_tipo[p["tipo"]][1] += 1
            if not ok:
                fallos.append((s["nombre"], k + 1, p["tipo"], c))
    total = sum(v[1] for v in por_tipo.values())
    aciertos = sum(v[0] for v in por_tipo.values())
    return 100 * aciertos / max(total, 1), por_tipo, fallos


def informe(titulo, sesiones):
    acierto, por_tipo, fallos = puntuar(sesiones)
    print(f"\n===== {titulo} =====")
    for tipo in sorted(por_tipo):
        a, n = por_tipo[tipo]
        print(f"  {tipo:14} {a:3}/{n:<3} {100 * a / n:5.1f}%")
    print(f"  {'TOTAL':14} {acierto:5.1f}%   (objetivo: {OBJETIVO:.0f}%)")
    if fallos:
        print("  Fallos:")
        for sesion, n, tipo, c in fallos[:25]:
            hecho = ", ".join(f"{k} {v}" for k, v in c.items() if v and k != "clic" and k != "doble") or "nada"
            if c["doble"]:
                hecho += " (doble toque)"
            print(f"    {sesion} prueba {n:2} [{tipo}] -> detectado: {hecho}")
    return acierto


# ---------------- Optimización ----------------
def aleatorio(base, escala):
    nuevo = dict(base)
    for nombre, (lo, hi, entero) in ESPACIO.items():
        if random.random() < 0.5:
            continue
        if entero:
            nuevo[nombre] = max(lo, min(hi, base[nombre] + random.choice((-1, 1))))
        else:
            ancho = (hi - lo) * escala
            nuevo[nombre] = round(max(lo, min(hi, base[nombre] + random.uniform(-ancho, ancho))), 3)
    if nuevo["TOQUE_MAX"] >= nuevo["MANTENER"]:
        nuevo["TOQUE_MAX"] = round(nuevo["MANTENER"] - 0.1, 3)
    return nuevo


def optimizar(sesiones, iteraciones=500):
    random.seed(0)
    mejor = {n: getattr(iv, n) for n in ESPACIO}
    aplicar(mejor)
    mejor_acierto = puntuar(sesiones)[0]
    print(f"  punto de partida: {mejor_acierto:.1f}%")
    for i in range(iteraciones):
        escala = 0.5 if i < iteraciones * 0.4 else 0.15      # primero saltos grandes, luego afinar
        prueba = aleatorio(mejor, escala)
        aplicar(prueba)
        acierto = puntuar(sesiones)[0]
        if acierto > mejor_acierto:
            mejor, mejor_acierto = prueba, acierto
            print(f"  iteración {i + 1}: {acierto:.1f}%")

    # Segunda fase: probar cada ajuste POR SEPARADO en todo su rango. Encuentra mejoras que
    # la búsqueda aleatoria no ve porque, al cambiar varios a la vez, uno estropea lo que arregla otro.
    for vuelta in range(2):
        for nombre, (lo, hi, entero) in ESPACIO.items():
            valores = range(lo, hi + 1) if entero else [round(lo + (hi - lo) * k / 10, 3) for k in range(11)]
            for valor in valores:
                prueba = dict(mejor, **{nombre: valor})
                if prueba["TOQUE_MAX"] >= prueba["MANTENER"]:
                    continue
                aplicar(prueba)
                acierto = puntuar(sesiones)[0]
                if acierto > mejor_acierto:
                    mejor, mejor_acierto = prueba, acierto
                    print(f"  ajuste fino {nombre} = {valor}: {acierto:.1f}%")
    aplicar(mejor)
    return mejor, mejor_acierto


def main():
    sesiones = cargar_sesiones()
    if not sesiones:
        print("No hay sesiones. Graba una primero con grabar.py.")
        return
    print(f"{len(sesiones)} sesión(es): {', '.join(s['nombre'] for s in sesiones)}")

    if "--optimizar" not in sys.argv:
        informe("Ajustes actuales", sesiones)
        return

    informe("Antes de optimizar", sesiones)
    if len(sesiones) >= 2:
        print("\nComprobación honesta: optimizar sin la última sesión y medir con ella...")
        optimizar(sesiones[:-1])
        informe(f"Sesión NO vista ({sesiones[-1]['nombre']}) con esos ajustes", sesiones[-1:])

    print("\nOptimizando con todas las sesiones...")
    ajustes, acierto = optimizar(sesiones)
    informe("Después de optimizar", sesiones)
    with open(RUTA_AJUSTES, "w", encoding="utf-8") as f:
        json.dump({"acierto": round(acierto, 1), "sesiones": [s["nombre"] for s in sesiones],
                   "ajustes": ajustes}, f, indent=2)
    print(f"\nGuardado en {RUTA_AJUSTES}. interacciones_vision_pro.py lo usará al arrancar.")
    if acierto < OBJETIVO:
        print(f"Aún no llega al {OBJETIVO:.0f}%: pásale el informe a Claude para cambiar el algoritmo.")


if __name__ == "__main__":
    main()
