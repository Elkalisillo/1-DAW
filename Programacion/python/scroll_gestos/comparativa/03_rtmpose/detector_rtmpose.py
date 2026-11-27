"""
Detector de manos 3/3: RTMPose (OpenMMLab), un modelo de investigación más preciso
en la posición de los dedos. Usa el chip de IA del Mac a través de CoreML.

Ejecutar desde la carpeta scroll_gestos:
    .venv/bin/python comparativa/03_rtmpose/detector_rtmpose.py

La primera vez descarga sus modelos (unos 50 MB) de OpenMMLab.
Funciona en dos pasos por fotograma: primero busca la mano y luego sitúa los 21 puntos.
Para ir más rápido, solo busca la mano de cero cada pocos fotogramas y el resto del
tiempo reutiliza dónde estaba (como hace MediaPipe).
"""
import os
import sys

import certifi

# El Python de python.org en macOS no trae certificados: sin esto falla la descarga
os.environ.setdefault("SSL_CERT_FILE", certifi.where())

import numpy as np  # noqa: E402
from rtmlib import RTMDet, RTMPose  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from comun import ejecutar  # noqa: E402

DET = ("https://download.openmmlab.com/mmpose/v1/projects/rtmposev1/onnx_sdk/"
       "rtmdet_nano_8xb32-300e_hand-267f9c8f.zip")
POSE = ("https://download.openmmlab.com/mmpose/v1/projects/rtmposev1/onnx_sdk/"
        "rtmpose-m_simcc-hand5_pt-aic-coco_210e-256x256-74fb594_20230320.zip")
DISPOSITIVO = "mps"          # puntos de la mano: "mps" = chip de IA del Mac (CoreML); "cpu" si da problemas
DISPOSITIVO_BUSCADOR = "cpu" # el buscador de manos no es compatible con CoreML, va en el procesador
CONFIANZA_MINIMA = 0.3
BUSCAR_CADA = 5              # fotogramas entre búsquedas completas de la mano

buscador = RTMDet(DET, model_input_size=(320, 320), backend="onnxruntime", device=DISPOSITIVO_BUSCADOR)
puntero = RTMPose(POSE, model_input_size=(256, 256), backend="onnxruntime", device=DISPOSITIVO)
cajas = []
contador = 0


def caja_desde_puntos(puntos, w, h, margen=0.25):
    """Recuadro alrededor de la mano detectada, para seguirla en el siguiente fotograma."""
    xs, ys = puntos[:, 0], puntos[:, 1]
    x0, x1, y0, y1 = xs.min(), xs.max(), ys.min(), ys.max()
    mx, my = (x1 - x0) * margen, (y1 - y0) * margen
    return [max(0, x0 - mx), max(0, y0 - my), min(w, x1 + mx), min(h, y1 + my)]


def detectar(frame):
    global cajas, contador
    h, w = frame.shape[:2]
    if contador % BUSCAR_CADA == 0 or not cajas:
        encontradas = buscador(frame)
        cajas = [list(c) for c in encontradas[:2]]
    contador += 1
    if not cajas:
        return []
    puntos, confianzas = puntero(frame, bboxes=cajas)
    manos, nuevas_cajas = [], []
    for pts, conf in zip(puntos, confianzas):
        if np.mean(conf) < CONFIANZA_MINIMA:
            continue
        manos.append([(float(x), float(y)) if c >= CONFIANZA_MINIMA else None
                      for (x, y), c in zip(pts, conf)])
        nuevas_cajas.append(caja_desde_puntos(np.array(pts), w, h))
    cajas = nuevas_cajas
    return manos


if __name__ == "__main__":
    ejecutar("RTMPose", detectar)
