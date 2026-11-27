"""
Scroll con gestos de la mano usando la cámara del Mac.

Gestos:
  ☝️  Solo el índice levantado      -> scroll hacia ABAJO (siguiente post / reel)
  ✌️  Índice + corazón levantados   -> scroll hacia ARRIBA
  ✊  Puño cerrado                   -> CLIC donde está el ratón (pausa / reanuda el vídeo)
      (un clic por puño: abre la mano para poder hacer otro)
  ✋  Mano abierta u otra forma      -> no hace nada

Teclas (con la ventana de la cámara activa):
  m  -> cambiar modo: CONTINUO (scroll suave) / PASOS (un salto por gesto, ideal para Reels)
  +  -> más velocidad      -  -> menos velocidad
  q  -> salir

El scroll va a la ventana que está debajo del puntero del ratón:
deja el ratón encima de Instagram.
"""

import os
import ssl
import time
import urllib.request

import certifi
import cv2
import mediapipe as mp
import pyautogui

import rapido_mac  # ratón sin pausas y cámara sin cola de fotogramas (evita el lag)
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision

MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/hand_landmarker/"
    "hand_landmarker/float16/1/hand_landmarker.task"
)
MODEL_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "hand_landmarker.task")

# Ajustes
FRAMES_ESTABLES = 4        # frames seguidos con el mismo gesto antes de actuar
VELOCIDAD_CONTINUO = 3     # unidades de scroll por frame en modo continuo
SALTO_PASOS = 15           # unidades de scroll por gesto en modo pasos
ESPERA_PASOS = 0.9         # segundos entre saltos en modo pasos

pyautogui.FAILSAFE = False
pyautogui.PAUSE = 0


def descargar_modelo():
    if not os.path.exists(MODEL_PATH):
        print("Descargando modelo de manos de MediaPipe...")
        # El Python de python.org en macOS no trae certificados: usamos los de certifi
        contexto = ssl.create_default_context(cafile=certifi.where())
        temporal = MODEL_PATH + ".part"
        with urllib.request.urlopen(MODEL_URL, context=contexto) as resp, open(temporal, "wb") as f:
            f.write(resp.read())
        os.replace(temporal, MODEL_PATH)
        print("Modelo listo.")


def dedos_levantados(lm):
    """Devuelve [índice, corazón, anular, meñique] -> True si el dedo está estirado."""
    puntas = [8, 12, 16, 20]
    nudillos = [6, 10, 14, 18]
    return [lm[p].y < lm[n].y for p, n in zip(puntas, nudillos)]


def detectar_gesto(lm):
    indice, corazon, anular, menique = dedos_levantados(lm)
    if indice and not corazon and not anular and not menique:
        return "abajo"
    if indice and corazon and not anular and not menique:
        return "arriba"
    if not indice and not corazon and not anular and not menique:
        return "puno"
    return "pausa"


def dibujar_mano(frame, lm):
    h, w = frame.shape[:2]
    for c in vision.HandLandmarksConnections.HAND_CONNECTIONS:
        a, b = lm[c.start], lm[c.end]
        cv2.line(frame, (int(a.x * w), int(a.y * h)), (int(b.x * w), int(b.y * h)), (0, 255, 0), 2)
    for p in lm:
        cv2.circle(frame, (int(p.x * w), int(p.y * h)), 4, (255, 0, 255), -1)


def main():
    global VELOCIDAD_CONTINUO, SALTO_PASOS
    descargar_modelo()

    opciones = vision.HandLandmarkerOptions(
        base_options=mp_python.BaseOptions(model_asset_path=MODEL_PATH),
        running_mode=vision.RunningMode.VIDEO,
        num_hands=1,
        min_hand_detection_confidence=0.6,
        min_tracking_confidence=0.5,
    )
    detector = vision.HandLandmarker.create_from_options(opciones)

    cam = rapido_mac.CamaraRapida(0)
    if not cam.isOpened():
        print("No se pudo abrir la cámara. Revisa el permiso de Cámara para tu Terminal.")
        return

    modo = "CONTINUO"
    gesto_actual, contador = "pausa", 0
    ultimo_salto = 0.0
    ultimo_clic = 0.0
    inicio = time.monotonic()

    print("Listo. Pon el ratón encima de Instagram y usa la mano. 'q' para salir.")
    while True:
        ok, frame = cam.read()
        if not ok:
            break
        frame = cv2.flip(frame, 1)  # efecto espejo
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        imagen = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        ts = int((time.monotonic() - inicio) * 1000)
        resultado = detector.detect_for_video(imagen, ts)

        gesto = "sin mano"
        if resultado.hand_landmarks:
            lm = resultado.hand_landmarks[0]
            dibujar_mano(frame, lm)
            gesto = detectar_gesto(lm)

        # Estabilizar: solo actuar si el gesto se mantiene varios frames
        if gesto == gesto_actual:
            contador += 1
        else:
            gesto_actual, contador = gesto, 1

        # Puño: un solo clic cuando el gesto se confirma (en Instagram pausa / reanuda el vídeo)
        if contador == FRAMES_ESTABLES and gesto == "puno":
            rapido_mac.clic()
            ultimo_clic = time.monotonic()

        if contador >= FRAMES_ESTABLES and gesto in ("abajo", "arriba"):
            signo = -1 if gesto == "abajo" else 1
            if modo == "CONTINUO":
                rapido_mac.scroll(signo * VELOCIDAD_CONTINUO)
            elif time.monotonic() - ultimo_salto > ESPERA_PASOS:
                rapido_mac.scroll(signo * SALTO_PASOS)
                ultimo_salto = time.monotonic()

        # Interfaz
        etiquetas = {"abajo": "ABAJO", "arriba": "ARRIBA", "puno": "PUNO", "pausa": "NADA", "sin mano": "SIN MANO"}
        color = (0, 200, 0) if gesto in ("abajo", "arriba", "puno") else (0, 165, 255)
        cv2.putText(frame, etiquetas[gesto], (20, 50), cv2.FONT_HERSHEY_SIMPLEX, 1.4, color, 3)
        if time.monotonic() - ultimo_clic < 0.7:
            h, w = frame.shape[:2]
            cv2.putText(frame, "CLIC", (w // 2 - 70, h // 2), cv2.FONT_HERSHEY_SIMPLEX, 2, (0, 255, 255), 5)
        vel = VELOCIDAD_CONTINUO if modo == "CONTINUO" else SALTO_PASOS
        cv2.putText(frame, f"Modo: {modo}  Vel: {vel}  (m/+/-/q)", (20, 90),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
        cv2.imshow("Scroll con gestos", frame)

        tecla = cv2.waitKey(1) & 0xFF
        if tecla == ord("q"):
            break
        if tecla == ord("m"):
            modo = "PASOS" if modo == "CONTINUO" else "CONTINUO"
        if tecla in (ord("+"), ord("=")):
            if modo == "CONTINUO":
                VELOCIDAD_CONTINUO += 1
            else:
                SALTO_PASOS += 3
        if tecla == ord("-"):
            if modo == "CONTINUO":
                VELOCIDAD_CONTINUO = max(1, VELOCIDAD_CONTINUO - 1)
            else:
                SALTO_PASOS = max(3, SALTO_PASOS - 3)

    cam.release()
    cv2.destroyAllWindows()
    detector.close()


if __name__ == "__main__":
    main()
