"""
Detector de manos 2/3: Apple Vision (el que trae macOS). Corre en el chip de IA del Mac.

Ejecutar desde la carpeta scroll_gestos:
    .venv/bin/python comparativa/02_apple_vision/detector_apple_vision.py

Nota: Vision da cada punto con una "confianza". Los puntos con poca confianza
(dedos que no ve bien) no se dibujan, para que se vea lo que de verdad detecta.
"""
import os
import sys

import cv2
import objc
import Quartz
import Vision
from Foundation import NSData, NSDictionary

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from comun import ejecutar  # noqa: E402

CONFIANZA_MINIMA = 0.3

# Mismo orden de puntos que MediaPipe (0 muñeca, 1-4 pulgar, 5-8 índice...)
_n = "VNHumanHandPoseObservationJointName"
ARTICULACIONES = [getattr(Vision, _n + nombre) for nombre in (
    "Wrist",
    "ThumbCMC", "ThumbMP", "ThumbIP", "ThumbTip",
    "IndexMCP", "IndexPIP", "IndexDIP", "IndexTip",
    "MiddleMCP", "MiddlePIP", "MiddleDIP", "MiddleTip",
    "RingMCP", "RingPIP", "RingDIP", "RingTip",
    "LittleMCP", "LittlePIP", "LittleDIP", "LittleTip",
)]

peticion = Vision.VNDetectHumanHandPoseRequest.alloc().init()
peticion.setMaximumHandCount_(2)
espacio_color = Quartz.CGColorSpaceCreateDeviceRGB()


def a_cgimage(frame_bgr):
    """Convierte la imagen de OpenCV en la que entiende macOS (CGImage)."""
    h, w = frame_bgr.shape[:2]
    rgba = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGBA)
    datos = NSData.dataWithBytes_length_(rgba.tobytes(), rgba.nbytes)
    proveedor = Quartz.CGDataProviderCreateWithCFData(datos)
    return Quartz.CGImageCreate(w, h, 8, 32, w * 4, espacio_color, Quartz.kCGImageAlphaNoneSkipLast,
                                proveedor, None, False, Quartz.kCGRenderingIntentDefault)


def detectar(frame):
    h, w = frame.shape[:2]
    manos = []
    with objc.autorelease_pool():   # libera la memoria de macOS en cada fotograma
        imagen = a_cgimage(frame)
        manejador = Vision.VNImageRequestHandler.alloc().initWithCGImage_options_(imagen, NSDictionary.dictionary())
        ok, error = manejador.performRequests_error_([peticion], None)
        if not ok:
            return manos
        for observacion in peticion.results() or []:
            puntos, error = observacion.recognizedPointsForJointsGroupName_error_(
                Vision.VNHumanHandPoseObservationJointsGroupNameAll, None)
            if puntos is None:
                continue
            mano = []
            for nombre in ARTICULACIONES:
                p = puntos.get(nombre)
                if p is None or p.confidence() < CONFIANZA_MINIMA:
                    mano.append(None)
                else:
                    loc = p.location()          # 0-1, con el origen ABAJO a la izquierda
                    mano.append((loc.x * w, (1 - loc.y) * h))
            if mano[0] is not None and sum(p is not None for p in mano) >= 10:
                manos.append(mano)
    return manos


if __name__ == "__main__":
    ejecutar("Apple Vision", detectar)
