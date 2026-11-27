"""
Scroll con gestos de la mano usando la cámara del Mac.

Gestos:
  ☝️  Solo el índice estirado (puede apuntar arriba o hacia la cámara) y DESLIZAR la mano:
        - hacia ARRIBA -> siguiente post / reel (scroll abajo)
        - hacia ABAJO  -> post / reel anterior (scroll arriba)
  ✋  Palma abierta quieta 1 segundo -> CLIC donde está el ratón (pausa / reanuda el vídeo)

Para no contar movimientos sin querer, se ignora la mano cuando:
  - no tiene la forma ☝️ (tocarte la cara, rascarte, coger el móvil...)
  - hay dos manos en cámara (ponerte los cascos, estirarte...)
  - es el movimiento de vuelta justo después de un deslizamiento

Teclas (con la ventana de la cámara activa):
  p  -> pausar / reanudar el PROGRAMA (deja de hacer scroll)
  i  -> invertir dirección
  +  -> saltos más largos      -  -> saltos más cortos
  q  -> salir

El scroll va a la ventana que está debajo del puntero del ratón:
deja el ratón encima de Instagram.
"""

import math
import os
import ssl
import time
import urllib.request
from collections import deque

import certifi
import cv2
import mediapipe as mp
import pyautogui

import rapido_mac  # ratón sin pausas y cámara sin cola de fotogramas (evita el lag)
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision

CARPETA = os.path.dirname(os.path.abspath(__file__))
MODELOS = {
    "hand_landmarker.task": "https://storage.googleapis.com/mediapipe-models/hand_landmarker/"
                            "hand_landmarker/float16/1/hand_landmarker.task",
}

# ---------------- Ajustes ----------------
SALTO = 15                 # unidades de scroll por deslizamiento
SWIPE_DISTANCIA = 0.18     # recorrido vertical mínimo (fracción de la altura de la imagen)
SWIPE_TIEMPO = 0.40        # el recorrido debe hacerse en menos de estos segundos
SWIPE_RECTO = 1.8          # el movimiento vertical debe ser X veces mayor que el horizontal
ESPERA_MISMA_DIR = 0.45    # segundos mínimos entre dos deslizamientos iguales
ESPERA_CONTRARIA = 1.1     # segundos que se ignora el movimiento de vuelta
FRAMES_TOLERANCIA = 6      # frames que se perdona perder el gesto ☝️ (unos 0,2 s)
FRAMES_POSE = 3           # frames seguidos en forma ☝️ antes de empezar a contar
TIEMPO_PALMA = 1.0         # segundos con la palma abierta para hacer clic (pausar el vídeo)

pyautogui.FAILSAFE = False
pyautogui.PAUSE = 0


def descargar_modelos():
    contexto = ssl.create_default_context(cafile=certifi.where())
    for nombre, url in MODELOS.items():
        ruta = os.path.join(CARPETA, nombre)
        if os.path.exists(ruta):
            continue
        print(f"Descargando {nombre}...")
        temporal = ruta + ".part"
        with urllib.request.urlopen(url, context=contexto) as resp, open(temporal, "wb") as f:
            f.write(resp.read())
        os.replace(temporal, ruta)
    print("Modelos listos.")


# ---------------- Forma de la mano ----------------
def resta(a, b):
    return (a.x - b.x, a.y - b.y, a.z - b.z)


def norma(v):
    return math.sqrt(v[0] ** 2 + v[1] ** 2 + v[2] ** 2)


def doblez(lm, base, medio, punta):
    """Ángulo (grados) que dobla el dedo en el nudillo medio: 0 = recto, ~90+ = doblado."""
    v1, v2 = resta(lm[medio], lm[base]), resta(lm[punta], lm[medio])
    n = norma(v1) * norma(v2)
    if n == 0:
        return 0.0
    cos = (v1[0] * v2[0] + v1[1] * v2[1] + v1[2] * v2[2]) / n
    return math.degrees(math.acos(max(-1.0, min(1.0, cos))))


# (base, nudillo medio, punta) de cada dedo
DEDOS = {"indice": (5, 6, 8), "corazon": (9, 10, 12), "anular": (13, 14, 16), "menique": (17, 18, 20)}


def analizar_dedos(mundo):
    """
    Usa los puntos 3D reales de la mano (en metros), así que da igual si el dedo
    apunta hacia arriba, de lado o hacia la cámara.
    Devuelve el doblez de cada dedo y lo lejos que está cada punta de la muñeca.
    """
    doblado = {n: doblez(mundo, *idx) for n, idx in DEDOS.items()}
    alcance = {n: norma(resta(mundo[idx[2]], mundo[0])) for n, idx in DEDOS.items()}
    pulgar_fuera = norma(resta(mundo[4], mundo[17])) > norma(resta(mundo[3], mundo[17])) * 1.1
    return doblado, alcance, pulgar_fuera


def pistas_indice(mundo, lm):
    """
    Tres pistas de que el índice está estirado. Al apuntar a la cámara el modelo
    a veces cree que el dedo está doblado, así que basta con que acierte una:
      - recto:     el dedo casi no se dobla (3D)
      - dominante: su punta está bastante más lejos de la muñeca que las demás (3D)
      - delante:   su punta está mucho más cerca de la cámara que las demás (profundidad)
    """
    doblado, alcance, pulgar_fuera = analizar_dedos(mundo)
    otros = ("corazon", "anular", "menique")
    tamano = math.hypot(lm[0].x - lm[9].x, lm[0].y - lm[9].y) or 1e-6   # tamaño de la palma en la imagen
    adelanto = (min(lm[12].z, lm[16].z, lm[20].z) - lm[8].z) / tamano
    return {
        "doblado": doblado,
        "alcance": alcance,
        "pulgar_fuera": pulgar_fuera,
        "dominancia": alcance["indice"] / max(max(alcance[n] for n in otros), 1e-6),
        "adelanto": adelanto,
    }


def forma_mano(mundo, lm, ya_en_swipe=False):
    p = pistas_indice(mundo, lm)
    doblado, alcance = p["doblado"], p["alcance"]
    # Si ya estabas deslizando somos más tolerantes, para no perder el gesto a medias
    t = 1 if not ya_en_swipe else 0
    indice_ok = (doblado["indice"] < (50 if t else 70)
                 or p["dominancia"] > (1.25 if t else 1.1)
                 or p["adelanto"] > (0.5 if t else 0.35))
    recogidos = all(doblado[n] > (50 if t else 35) or alcance[n] < alcance["indice"] * (0.8 if t else 0.9)
                    for n in ("corazon", "anular", "menique"))
    if all(d < 35 for d in doblado.values()) and p["pulgar_fuera"]:
        return "palma"
    if indice_ok and recogidos:
        return "swipe"
    return "otra"


def centro_mano(lm):
    # Punto medio entre la muñeca y la base del dedo corazón: estable al mover los dedos
    return (lm[0].x + lm[9].x) / 2, (lm[0].y + lm[9].y) / 2


# ---------------- Dibujo ----------------
def dibujar_mano(frame, lm, color):
    h, w = frame.shape[:2]
    for c in vision.HandLandmarksConnections.HAND_CONNECTIONS:
        a, b = lm[c.start], lm[c.end]
        cv2.line(frame, (int(a.x * w), int(a.y * h)), (int(b.x * w), int(b.y * h)), color, 2)
    for p in lm:
        cv2.circle(frame, (int(p.x * w), int(p.y * h)), 3, (255, 255, 255), -1)


def texto(frame, msg, pos, escala=0.7, color=(255, 255, 255), grosor=2):
    cv2.putText(frame, msg, pos, cv2.FONT_HERSHEY_SIMPLEX, escala, (0, 0, 0), grosor + 3)
    cv2.putText(frame, msg, pos, cv2.FONT_HERSHEY_SIMPLEX, escala, color, grosor)


def main():
    global SALTO
    descargar_modelos()

    detector_manos = vision.HandLandmarker.create_from_options(vision.HandLandmarkerOptions(
        base_options=mp_python.BaseOptions(model_asset_path=os.path.join(CARPETA, "hand_landmarker.task")),
        running_mode=vision.RunningMode.VIDEO,
        num_hands=2,
        min_hand_detection_confidence=0.6,
        min_tracking_confidence=0.5,
    ))
    cam = rapido_mac.CamaraRapida(0)
    if not cam.isOpened():
        print("No se pudo abrir la cámara. Revisa el permiso de Cámara para tu Terminal.")
        return

    activo = True
    invertido = False
    recorrido = deque()            # (tiempo, x, y) mientras la mano está en forma ☝️
    frames_pose = 0
    forma_estable = None           # forma del frame anterior
    frames_fallo = 0               # frames seguidos en que el gesto ☝️ "se ha perdido"
    ultimo_swipe = {"t": 0.0, "dir": None}
    palma_desde = None
    palma_bloqueada = False        # hay que bajar la mano antes de volver a usar la palma
    aviso, aviso_t = "", 0.0
    inicio = time.monotonic()

    print("Listo. Pon el ratón encima de Instagram y desliza con ☝️. 'q' para salir.")
    while True:
        ok, frame = cam.read()
        if not ok:
            break
        frame = cv2.flip(frame, 1)  # efecto espejo
        h, w = frame.shape[:2]
        ahora = time.monotonic()
        ts = int((ahora - inicio) * 1000)
        imagen = mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))

        resultado_manos = detector_manos.detect_for_video(imagen, ts)
        manos = resultado_manos.hand_landmarks
        mundos = resultado_manos.hand_world_landmarks

        estado = "sin mano"
        lm = None
        forma = None
        if len(manos) != 1:
            forma_estable, frames_fallo = None, 0
        if len(manos) >= 2:
            estado = "ignorado: 2 manos"
            for m in manos:
                dibujar_mano(frame, m, (0, 0, 255))
        elif len(manos) == 1:
            lm = manos[0]
            forma = forma_mano(mundos[0], lm, ya_en_swipe=forma_estable == "swipe")
            # Un fallo de pocos frames en mitad del gesto no lo corta
            if forma_estable == "swipe" and forma == "otra":
                frames_fallo += 1
                if frames_fallo <= FRAMES_TOLERANCIA:
                    forma = "swipe"
            else:
                frames_fallo = 0
            forma_estable = forma
            p = pistas_indice(mundos[0], lm)
            d = p["doblado"]
            texto(frame, "doblez i:%d c:%d a:%d m:%d  dominancia:%.2f  adelanto:%.2f" % (
                d["indice"], d["corazon"], d["anular"], d["menique"], p["dominancia"], p["adelanto"]),
                (20, h - 55), 0.45)
            if forma == "swipe":
                estado = "listo (desliza)" if activo else "en pausa"
                dibujar_mano(frame, lm, (0, 220, 0))
            elif forma == "palma":
                estado = "palma"
                dibujar_mano(frame, lm, (255, 200, 0))
            else:
                estado = "ignorado: otra forma"
                dibujar_mano(frame, lm, (120, 120, 120))
                lm = None
        forma_actual = forma if lm is not None else None

        # --- Palma abierta mantenida: clic (pausa / reanuda el vídeo de Instagram) ---
        if activo and forma_actual == "palma" and not palma_bloqueada:
            if palma_desde is None:
                palma_desde = ahora
            progreso = (ahora - palma_desde) / TIEMPO_PALMA
            cv2.rectangle(frame, (20, h - 40), (20 + int(min(progreso, 1) * 300), h - 20), (255, 200, 0), -1)
            cv2.rectangle(frame, (20, h - 40), (320, h - 20), (255, 255, 255), 2)
            if progreso >= 1:
                rapido_mac.clic()
                palma_bloqueada = True
                palma_desde = None
                recorrido.clear()
                aviso, aviso_t = "CLIC", ahora
        elif forma_actual != "palma":
            # Al quitar la palma se puede volver a usar
            palma_desde = None
            palma_bloqueada = False

        # --- Deslizamiento con ☝️ ---
        if forma_actual == "swipe":
            frames_pose += 1
        else:
            frames_pose = 0
            # Perder la mano un instante (movimiento rápido) no borra el recorrido
            if recorrido and ahora - recorrido[-1][0] > 0.15:
                recorrido.clear()

        if activo and forma_actual == "swipe" and frames_pose >= FRAMES_POSE:
            x, y = centro_mano(lm)
            recorrido.append((ahora, x, y))
            while recorrido and ahora - recorrido[0][0] > SWIPE_TIEMPO:
                recorrido.popleft()

            t0, x0, y0 = recorrido[0]
            dy, dx = y - y0, x - x0
            if abs(dy) >= SWIPE_DISTANCIA and abs(dy) >= abs(dx) * SWIPE_RECTO:
                direccion = "arriba" if dy < 0 else "abajo"
                desde = ahora - ultimo_swipe["t"]
                es_vuelta = ultimo_swipe["dir"] not in (None, direccion) and desde < ESPERA_CONTRARIA
                muy_seguido = ultimo_swipe["dir"] == direccion and desde < ESPERA_MISMA_DIR
                if not es_vuelta and not muy_seguido:
                    # Mano hacia arriba = siguiente contenido (como en el móvil)
                    signo = -1 if direccion == "arriba" else 1
                    if invertido:
                        signo = -signo
                    rapido_mac.scroll(signo * SALTO)
                    ultimo_swipe = {"t": ahora, "dir": direccion}
                    aviso, aviso_t = ("SIGUIENTE" if signo < 0 else "ANTERIOR"), ahora
                recorrido.clear()

            # Estela del movimiento
            for (_, px, py), (_, qx, qy) in zip(list(recorrido), list(recorrido)[1:]):
                cv2.line(frame, (int(px * w), int(py * h)), (int(qx * w), int(qy * h)), (0, 255, 255), 4)

        # --- Interfaz ---
        texto(frame, "ACTIVO" if activo else "PAUSA", (20, 45), 1.3,
              (0, 220, 0) if activo else (0, 0, 255), 3)
        texto(frame, estado, (20, 80))
        texto(frame, f"Salto: {SALTO}  Invertido: {'si' if invertido else 'no'}  (p/i/+/-/q)", (20, 110), 0.55)
        if ahora - aviso_t < 0.7:
            texto(frame, aviso, (w // 2 - 120, h // 2), 1.6, (0, 255, 255), 4)
        cv2.imshow("Scroll con gestos", frame)

        tecla = cv2.waitKey(1) & 0xFF
        if tecla == ord("q"):
            break
        if tecla == ord("p"):
            activo = not activo
            recorrido.clear()
            aviso, aviso_t = ("REANUDADO" if activo else "PAUSADO"), ahora
        if tecla == ord("i"):
            invertido = not invertido
        if tecla in (ord("+"), ord("=")):
            SALTO += 3
        if tecla == ord("-"):
            SALTO = max(3, SALTO - 3)

    cam.release()
    cv2.destroyAllWindows()
    detector_manos.close()


if __name__ == "__main__":
    main()
