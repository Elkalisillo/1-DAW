"""
BANCO DE PRUEBAS 1/2: graba una sesión guiada para medir la precisión de interacciones_vision_pro.py.

El programa te pide ~45 gestos en orden aleatorio (toque, doble toque, mantener, arrastrar,
zoom y gestos "trampa" que NO deben hacer nada). Graba el vídeo y apunta qué gesto tocaba
en cada momento. No hace clics ni scroll mientras grabas.

Luego evaluar.py pasa la grabación por el programa y calcula el % de aciertos.

Ejecutar desde la carpeta scroll_gestos:
    .venv/bin/python comparativa/02_apple_vision/banco_pruebas/grabar.py

Consejos: haz los gestos con naturalidad, como cuando lo usas de verdad. Si te equivocas en
un gesto no pasa nada, sigue. Tecla q = cancelar (lo grabado se guarda igualmente).
El vídeo se queda solo en tu Mac, en banco_pruebas/sesiones/.
"""
import json
import os
import random
import sys
import time
from datetime import datetime

import cv2

CARPETA = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(CARPETA))))  # scroll_gestos
import rapido_mac  # noqa: E402

# (tipo, instrucción en pantalla, segundos para hacerlo, repeticiones)
PRUEBAS = [
    ("toque", "TOQUE: pellizca y suelta rapido (1 vez)", 2.5, 8),
    ("doble", "DOBLE TOQUE: dos pellizcos rapidos", 2.5, 6),
    ("mantener", "MANTENER: pellizca y aguanta quieto hasta que pase el tiempo", 2.5, 5),
    ("arriba", "ARRASTRAR ARRIBA: pellizca, sube la mano y suelta", 3.0, 5),
    ("abajo", "ARRASTRAR ABAJO: pellizca, baja la mano y suelta", 3.0, 5),
    ("zoom_mas", "ZOOM +: pellizca con las DOS manos y separalas", 3.5, 3),
    ("zoom_menos", "ZOOM -: pellizca con las DOS manos y juntalas", 3.5, 3),
    ("nada", "NADA: deja la mano relajada delante de la camara", 2.5, 3),
    ("trampa_poco", "NADA: separa y junta un poco los dedos SIN tocarlos", 2.5, 3),
    ("trampa_cara", "NADA: tocate la cara o rascate", 2.5, 2),
    ("trampa_mover", "NADA: mueve la mano abierta arriba y abajo", 2.5, 2),
    ("trampa_objeto", "NADA: coge el movil o un vaso y dejalo", 3.0, 2),
]
PREPARACION = 1.3   # segundos para leer la instrucción
RELAJAR = 0.9       # segundos con la mano relajada entre pruebas


def texto(frame, msg, pos, escala=0.8, color=(255, 255, 255), grosor=2):
    cv2.putText(frame, msg, pos, cv2.FONT_HERSHEY_SIMPLEX, escala, (0, 0, 0), grosor + 3)
    cv2.putText(frame, msg, pos, cv2.FONT_HERSHEY_SIMPLEX, escala, color, grosor)


def main():
    cam = rapido_mac.CamaraRapida(0, 1280, 720, 60)
    if not cam.isOpened():
        print("No se pudo abrir la cámara. Revisa el permiso de Cámara para tu Terminal.")
        return

    lista = [(tipo, instr, seg) for tipo, instr, seg, rep in PRUEBAS for _ in range(rep)]
    random.shuffle(lista)

    carpeta = os.path.join(CARPETA, "sesiones", datetime.now().strftime("%Y%m%d_%H%M%S"))
    os.makedirs(carpeta, exist_ok=True)
    video = None
    tiempos = []          # momento de cada fotograma (segundos desde el inicio)
    pruebas = []
    inicio = None
    cancelado = False
    print(f"Grabando {len(lista)} pruebas (unos {sum(s for _, _, s in lista) / 60 + len(lista) * 2.2 / 60:.0f} min).")

    def fotograma(fase, instr, restante, n):
        nonlocal video, inicio
        ok, frame = cam.leer()
        if not ok:
            return None
        frame = cv2.flip(frame, 1)
        ahora = time.monotonic()
        if video is None:
            h, w = frame.shape[:2]
            video = cv2.VideoWriter(os.path.join(carpeta, "video.mp4"), cv2.VideoWriter_fourcc(*"mp4v"), 30, (w, h))
            inicio = ahora
        video.write(frame)            # se graba la imagen limpia, sin textos
        tiempos.append(ahora - inicio)
        # Lo que ves tú (con instrucciones)
        vista = frame.copy()
        h, w = vista.shape[:2]
        cv2.rectangle(vista, (0, 0), (w, 130), (30, 30, 30), -1)
        texto(vista, f"Prueba {n}/{len(lista)}", (20, 35), 0.7, (200, 200, 200))
        color = {"prepara": (0, 200, 255), "ahora": (0, 255, 0), "relaja": (160, 160, 160)}[fase]
        rotulo = {"prepara": "PREPARATE", "ahora": "AHORA!", "relaja": "relaja la mano"}[fase]
        texto(vista, f"{rotulo}  {restante:.1f}s", (20, 75), 1.0, color, 3)
        texto(vista, instr, (20, 115), 0.75, (255, 255, 255))
        texto(vista, "q: terminar", (20, h - 15), 0.5, (200, 200, 200), 1)
        cv2.imshow("Banco de pruebas - grabando", vista)
        return cv2.waitKey(1) & 0xFF

    for n, (tipo, instr, segundos) in enumerate(lista, 1):
        prueba = {"tipo": tipo, "instruccion": instr}
        for fase, dur in (("prepara", PREPARACION), ("ahora", segundos), ("relaja", RELAJAR)):
            t0 = time.monotonic()
            if fase == "ahora":
                prueba["inicio"] = (t0 - inicio) if inicio else 0.0
            while time.monotonic() - t0 < dur:
                tecla = fotograma(fase, instr if fase != "relaja" else "", dur - (time.monotonic() - t0), n)
                if tecla is None or tecla == ord("q"):
                    cancelado = True
                    break
            if fase == "ahora":
                prueba["fin"] = time.monotonic() - inicio
            if cancelado:
                break
        if cancelado:
            break
        pruebas.append(prueba)

    if video is not None:
        video.release()
    cam.release()
    cv2.destroyAllWindows()
    with open(os.path.join(carpeta, "etiquetas.json"), "w", encoding="utf-8") as f:
        json.dump({"pruebas": pruebas, "tiempos": tiempos}, f)
    print(f"\nSesión guardada en {carpeta} ({len(pruebas)} pruebas completas, {len(tiempos)} fotogramas).")
    print("Ahora ejecuta evaluar.py para ver el % de aciertos.")


if __name__ == "__main__":
    main()
