"""
Detector de manos 1/3: MediaPipe (Google). Es el que usan ahora tus programas de scroll.

Ejecutar desde la carpeta scroll_gestos:
    .venv/bin/python comparativa/01_mediapipe/detector_mediapipe.py
"""
import os
import sys
import time

import cv2
import mediapipe as mp
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from comun import ejecutar  # noqa: E402

# Reutiliza el modelo que ya descargaron tus programas de scroll
MODELO = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                      "hand_landmarker.task")

detector = vision.HandLandmarker.create_from_options(vision.HandLandmarkerOptions(
    base_options=mp_python.BaseOptions(model_asset_path=MODELO),
    running_mode=vision.RunningMode.VIDEO,
    num_hands=2,
    min_hand_detection_confidence=0.6,
    min_tracking_confidence=0.5,
))
inicio = time.monotonic()
ultimo_ts = -1


def detectar(frame):
    global ultimo_ts
    h, w = frame.shape[:2]
    imagen = mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
    ts = max(int((time.monotonic() - inicio) * 1000), ultimo_ts + 1)
    ultimo_ts = ts
    resultado = detector.detect_for_video(imagen, ts)
    return [[(p.x * w, p.y * h) for p in mano] for mano in resultado.hand_landmarks]


if __name__ == "__main__":
    ejecutar("MediaPipe", detectar)
