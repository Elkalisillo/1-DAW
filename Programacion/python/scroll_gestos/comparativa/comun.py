"""
Código común para comparar detectores de manos en las mismas condiciones.

Cada programa (MediaPipe, Apple Vision, RTMPose) solo tiene que dar una función
    detectar(frame_bgr) -> lista de manos
donde cada mano es una lista de 21 puntos (x, y) en píxeles, en el orden estándar:
    0 muñeca | 1-4 pulgar | 5-8 índice | 9-12 corazón | 13-16 anular | 17-20 meñique
y este módulo se encarga de la cámara, el dibujo y las mediciones.

Qué se mide:
  - FPS: fotogramas por segundo que procesa de verdad (cámara + detector).
  - ms detector: lo que tarda el detector en cada fotograma.
  - % con mano: en qué porcentaje de fotogramas encuentra tu mano (con la mano delante).
  - Temblor (tecla ESPACIO): 5 segundos con la mano QUIETA. Mide cuánto "baila" la punta
    del índice sin moverte. Menos es mejor. En % del tamaño de tu palma.
  - Pellizco: separación pulgar-índice en directo (en palmas). Junta y separa los dedos y
    mira si baja a casi 0 al tocarse y si es estable.

Teclas: ESPACIO = prueba de temblor, q = salir y guardar resultados.
"""

import csv
import math
import os
import time
from datetime import datetime

import cv2
import numpy as np

CARPETA = os.path.dirname(os.path.abspath(__file__))
RESULTADOS = os.path.join(CARPETA, "resultados.csv")

CONEXIONES = [(0, 1), (1, 2), (2, 3), (3, 4), (0, 5), (5, 6), (6, 7), (7, 8), (5, 9), (9, 10), (10, 11),
              (11, 12), (9, 13), (13, 14), (14, 15), (15, 16), (13, 17), (0, 17), (17, 18), (18, 19), (19, 20)]
SEGUNDOS_TEMBLOR = 5.0


def texto(frame, msg, pos, escala=0.7, color=(255, 255, 255), grosor=2):
    cv2.putText(frame, msg, pos, cv2.FONT_HERSHEY_SIMPLEX, escala, (0, 0, 0), grosor + 3)
    cv2.putText(frame, msg, pos, cv2.FONT_HERSHEY_SIMPLEX, escala, color, grosor)


def dibujar_mano(frame, puntos, color=(0, 220, 0)):
    for a, b in CONEXIONES:
        pa, pb = puntos[a], puntos[b]
        if pa is None or pb is None:
            continue
        cv2.line(frame, (int(pa[0]), int(pa[1])), (int(pb[0]), int(pb[1])), color, 2)
    for i, p in enumerate(puntos):
        if p is not None:
            cv2.circle(frame, (int(p[0]), int(p[1])), 6 if i in (4, 8) else 3,
                       (0, 255, 255) if i in (4, 8) else (255, 255, 255), -1)


def tamano_palma(puntos):
    """Distancia muñeca -> base del dedo corazón, en píxeles (para normalizar)."""
    if puntos[0] is None or puntos[9] is None:
        return None
    return math.dist(puntos[0], puntos[9]) or None


def ejecutar(nombre, detectar, preparar=None):
    """Bucle común: cámara, detección, dibujo, mediciones y guardado de resultados."""
    if preparar:
        preparar()
    cam = cv2.VideoCapture(0)
    if not cam.isOpened():
        print("No se pudo abrir la cámara. Revisa el permiso de Cámara para tu Terminal.")
        return
    cam.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
    cam.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
    cam.set(cv2.CAP_PROP_FPS, 60)

    tiempos_frame, ms_detector = [], []
    frames_total = frames_con_mano = 0
    temblor_desde = None
    temblor_muestras = []          # posiciones de la punta del índice relativas a la muñeca, en palmas
    temblor_resultado = None
    ultimo = time.monotonic()
    print(f"[{nombre}] Listo. ESPACIO = prueba de temblor (mano quieta 5 s), q = salir.")

    while True:
        ok, frame = cam.read()
        if not ok:
            break
        frame = cv2.flip(frame, 1)
        ahora = time.monotonic()
        tiempos_frame.append(ahora - ultimo)
        ultimo = ahora

        t0 = time.perf_counter()
        manos = detectar(frame)
        ms_detector.append((time.perf_counter() - t0) * 1000)
        frames_total += 1

        pellizco = None
        if manos:
            frames_con_mano += 1
            for mano in manos:
                dibujar_mano(frame, mano)
            mano = manos[0]
            palma = tamano_palma(mano)
            if palma and mano[4] is not None and mano[8] is not None:
                pellizco = math.dist(mano[4], mano[8]) / palma
            # Prueba de temblor
            if temblor_desde is not None and palma and mano[8] is not None:
                temblor_muestras.append(((mano[8][0] - mano[0][0]) / palma, (mano[8][1] - mano[0][1]) / palma))

        if temblor_desde is not None and ahora - temblor_desde >= SEGUNDOS_TEMBLOR:
            if len(temblor_muestras) > 20:
                arr = np.array(temblor_muestras)
                # Desviación típica de la posición: cuánto baila el punto sin moverte (en % de palma)
                temblor_resultado = float(np.mean(np.std(arr, axis=0))) * 100
                print(f"[{nombre}] Temblor: {temblor_resultado:.2f}% de la palma "
                      f"({len(temblor_muestras)} muestras)")
            else:
                print(f"[{nombre}] Temblor: no se vio bien la mano, repite la prueba.")
            temblor_desde = None

        # --- Pantalla ---
        h, w = frame.shape[:2]
        recientes = tiempos_frame[-30:]
        fps = len(recientes) / max(sum(recientes), 1e-6)
        ms = float(np.mean(ms_detector[-30:]))
        cv2.rectangle(frame, (0, 0), (w, 125), (30, 30, 30), -1)
        texto(frame, nombre, (20, 40), 1.1, (0, 255, 255), 3)
        texto(frame, f"FPS: {fps:.0f}   detector: {ms:.1f} ms   con mano: "
                     f"{100 * frames_con_mano / max(frames_total, 1):.0f}%", (20, 78), 0.7)
        linea = f"Pellizco (pulgar-indice): {pellizco:.2f} palmas" if pellizco is not None else "Pellizco: -"
        if temblor_resultado is not None:
            linea += f"   |   Temblor: {temblor_resultado:.2f}%"
        texto(frame, linea, (20, 110), 0.6)
        if temblor_desde is not None:
            restante = SEGUNDOS_TEMBLOR - (ahora - temblor_desde)
            texto(frame, f"DEJA LA MANO QUIETA ({restante:.1f}s)", (w // 2 - 250, h // 2), 1.2, (0, 0, 255), 3)
        texto(frame, "ESPACIO: prueba de temblor   q: salir y guardar", (20, h - 15), 0.5, (200, 200, 200), 1)
        cv2.imshow(f"Comparativa - {nombre}", frame)

        tecla = cv2.waitKey(1) & 0xFF
        if tecla == ord("q"):
            break
        if tecla == ord(" ") and temblor_desde is None:
            temblor_desde = ahora
            temblor_muestras = []

    cam.release()
    cv2.destroyAllWindows()
    guardar(nombre, tiempos_frame, ms_detector, frames_total, frames_con_mano, temblor_resultado)


def guardar(nombre, tiempos_frame, ms_detector, frames_total, frames_con_mano, temblor):
    if frames_total < 30:
        print("Muy pocos fotogramas, no se guardan resultados.")
        return
    tiempos = tiempos_frame[10:] or tiempos_frame   # los primeros son de arranque
    fila = {
        "libreria": nombre,
        "fecha": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "fps_medio": round(len(tiempos) / sum(tiempos), 1),
        "ms_detector": round(float(np.mean(ms_detector[10:] or ms_detector)), 1),
        "pct_con_mano": round(100 * frames_con_mano / frames_total, 1),
        "temblor_pct_palma": round(temblor, 2) if temblor is not None else "",
    }
    nuevo = not os.path.exists(RESULTADOS)
    with open(RESULTADOS, "a", newline="", encoding="utf-8") as f:
        escritor = csv.DictWriter(f, fieldnames=list(fila))
        if nuevo:
            escritor.writeheader()
        escritor.writerow(fila)
    print(f"\n[{nombre}] Resultados guardados en comparativa/resultados.csv:")
    for k, v in fila.items():
        print(f"  {k}: {v}")
