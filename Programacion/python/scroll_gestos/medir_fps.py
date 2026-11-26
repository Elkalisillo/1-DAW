"""Mide a cuántos FPS va de verdad la cámara del Mac con distintas configuraciones."""
import time

import cv2

PRUEBAS = [(60, 1280, 720), (60, 1920, 1080), (30, 1280, 720), (30, 1920, 1080)]

for fps_pedidos, ancho, alto in PRUEBAS:
    cam = cv2.VideoCapture(0)
    if not cam.isOpened():
        print("No se pudo abrir la cámara. Revisa el permiso de Cámara para tu Terminal.")
        break
    cam.set(cv2.CAP_PROP_FRAME_WIDTH, ancho)
    cam.set(cv2.CAP_PROP_FRAME_HEIGHT, alto)
    cam.set(cv2.CAP_PROP_FPS, fps_pedidos)
    for _ in range(15):          # la cámara tarda un poco en estabilizarse
        cam.read()
    n, t0 = 0, time.monotonic()
    while time.monotonic() - t0 < 3:
        ok, _ = cam.read()
        n += ok
    medidos = n / (time.monotonic() - t0)
    print(f"Pedidos {fps_pedidos} FPS a {ancho}x{alto} -> resolución real "
          f"{int(cam.get(cv2.CAP_PROP_FRAME_WIDTH))}x{int(cam.get(cv2.CAP_PROP_FRAME_HEIGHT))}, "
          f"MEDIDOS {medidos:.1f} FPS")
    cam.release()

print("\nConsejo: con buena luz la cámara suele dar más FPS; con poca luz los baja para exponer más.")
