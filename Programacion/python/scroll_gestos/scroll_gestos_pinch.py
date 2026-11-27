"""
Scroll con gestos de los dedos al estilo de las gafas de Apple (Vision Pro).

Gestos:
  🤏 PELLIZCAR Y ARRASTRAR: junta pulgar e índice, y sin soltarlos mueve la mano
        - hacia ARRIBA -> el contenido sube (siguiente post / reel)
        - hacia ABAJO  -> el contenido baja (post / reel anterior)
     Al soltar con la mano en movimiento, el scroll sigue un poco por inercia.
  👌 TOQUE RÁPIDO: juntar y separar pulgar e índice rápido, sin mover la mano
        -> CLIC donde está el ratón (pausa / reanuda el vídeo de Instagram)

Para no contar movimientos sin querer:
  - con la mano abierta, cerrada o tocándote la cara no pasa nada: solo cuenta el pellizco
  - se ignora cuando hay dos manos en cámara (ponerte los cascos, estirarte...)

Teclas (con la ventana de la cámara activa):
  p  -> pausar / reanudar el PROGRAMA (deja de hacer scroll)
  i  -> invertir dirección
  m  -> inercia sí / no
  +  -> más sensibilidad      -  -> menos sensibilidad
  [  -> pellizco más difícil   ]  -> pellizco más fácil
  q  -> salir

El scroll va a la ventana que está debajo del puntero del ratón:
deja el ratón encima de Instagram.
"""

import math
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

CARPETA = os.path.dirname(os.path.abspath(__file__))
MODELO = os.path.join(CARPETA, "hand_landmarker.task")
MODELO_URL = ("https://storage.googleapis.com/mediapipe-models/hand_landmarker/"
              "hand_landmarker/float16/1/hand_landmarker.task")

# ---------------- Ajustes ----------------
PELLIZCO_CERRAR = 0.45     # pulgar-índice / ancho de la palma por debajo de esto = pellizco
HUECO_SOLTAR = 0.20        # hay que abrir esto MÁS que el umbral para soltar (evita parpadeos)
FRAMES_PELLIZCO = 2        # frames seguidos para dar por bueno el pellizco
FRAMES_SOLTAR = 3          # frames seguidos con los dedos abiertos para soltar (perdona parpadeos)
PERDON_SIN_MANO = 0.30     # segundos que se mantiene el pellizco si la cámara pierde la mano
                           # (pasa al mover la mano rápido: la imagen sale movida)
SALTO_MAXIMO = 0.15        # movimiento máximo por frame (evita saltos raros al recuperar la mano)
BORDE_ABAJO = 0.82         # si la palma baja de aquí, avisa de que te sales de la cámara
SENSIBILIDAD = 120         # unidades de scroll por recorrer toda la altura de la imagen
ZONA_MUERTA = 0.02         # movimiento mínimo (fracción de la imagen) para empezar a arrastrar
TOQUE_MAX = 0.35           # un pellizco más corto que esto y sin moverse = toque (clic)
TOQUES_PAUSA = 1           # toques seguidos necesarios para hacer clic (pon 2 si hace clic sin querer)
TOQUES_VENTANA = 0.6       # segundos máximos entre toques cuando TOQUES_PAUSA = 2
SUAVIZADO = 0.5            # 0 = muy suave (más retraso), 1 = sin suavizar
INERCIA = True
INERCIA_FRENADO = 0.04     # fracción de velocidad que queda tras 1 segundo
INERCIA_MINIMA = 0.15      # velocidad (imagen/segundo) mínima al soltar para que haya inercia

pyautogui.FAILSAFE = False
pyautogui.PAUSE = 0


def descargar_modelo():
    if os.path.exists(MODELO):
        return
    print("Descargando modelo de manos de MediaPipe...")
    contexto = ssl.create_default_context(cafile=certifi.where())
    temporal = MODELO + ".part"
    with urllib.request.urlopen(MODELO_URL, context=contexto) as resp, open(temporal, "wb") as f:
        f.write(resp.read())
    os.replace(temporal, MODELO)


def distancia3d(a, b):
    return math.sqrt((a.x - b.x) ** 2 + (a.y - b.y) ** 2 + (a.z - b.z) ** 2)


def distancia2d(a, b, aspecto):
    return math.hypot((a.x - b.x) * aspecto, a.y - b.y)


def apertura_pellizco(mundo, lm, aspecto):
    """
    Lo separados que están pulgar e índice, dividido entre el ancho de la palma
    (así no depende de lo lejos que estés de la cámara).
      - Se mide desde la punta del pulgar hasta la punta O la yema del índice,
        porque al pellizcar se suele tocar la yema, no la punta exacta.
      - Se calcula en 3D y en la imagen, y se usa el menor: el modelo a veces
        "separa" los dedos en profundidad aunque en la imagen se vean juntos.
    """
    a3 = min(distancia3d(mundo[4], mundo[8]), distancia3d(mundo[4], mundo[7]))
    a3 /= distancia3d(mundo[5], mundo[17]) or 1e-6
    a2 = min(distancia2d(lm[4], lm[8], aspecto), distancia2d(lm[4], lm[7], aspecto))
    a2 /= distancia2d(lm[5], lm[17], aspecto) or 1e-6
    return min(a3, a2)


def punto_mano(lm):
    # Centro de la palma: se mueve con la mano pero no con los dedos al pellizcar
    return (lm[0].x + lm[5].x + lm[17].x) / 3, (lm[0].y + lm[5].y + lm[17].y) / 3


class Pellizco:
    """Lógica de gestos sin cámara ni pantalla: recibe manos, devuelve qué hacer."""

    def __init__(self):
        self.activo = True
        self.pellizcando = False
        self.frames_cerrado = 0
        self.inicio_pellizco = 0.0
        self.arrastrando = False
        self.origen = None           # posición al empezar el pellizco
        self.ultimo = None           # última posición suavizada
        self.ultimo_t = 0.0
        self.velocidad = 0.0         # imagen/segundo en vertical (suavizada)
        self.inercia_v = 0.0
        self.acumulado = 0.0         # scroll fraccionario pendiente
        self.toques = []             # momentos de los toques recientes
        self.t_frame = 0.0           # momento del frame anterior
        self.frames_abierto = 0      # frames seguidos con los dedos abiertos durante un pellizco
        self.t_abierto = None        # cuándo empezaron a abrirse
        self.t_perdida = None        # cuándo se perdió la mano durante un pellizco

    def _scroll(self, dy):
        """Convierte un movimiento vertical en unidades de scroll enteras."""
        # Mano hacia arriba (dy < 0) = contenido hacia arriba = scroll negativo
        self.acumulado += dy * SENSIBILIDAD
        unidades = int(self.acumulado)
        self.acumulado -= unidades
        return unidades

    def procesar(self, manos, mundos, ahora, aspecto=16 / 9):
        info = {"estado": "sin mano", "apertura": None, "pellizco": False, "scroll": 0,
                "toque": False, "click": False, "borde": False, "lm": manos[0] if len(manos) == 1 else None}

        if len(manos) >= 2:
            info["estado"] = "ignorado: 2 manos"
            self._soltar(ahora, info, con_inercia=False)
            self.frames_cerrado = 0
        elif len(manos) == 0:
            self.frames_cerrado = 0
            if self.pellizcando:
                # Perder la mano un momento (movimiento rápido) no corta el arrastre
                if self.t_perdida is None:
                    self.t_perdida = ahora
                if ahora - self.t_perdida > PERDON_SIN_MANO:
                    self._soltar(ahora, info, con_inercia=True, puede_ser_toque=False)
                else:
                    info["pellizco"] = True
                    info["estado"] = "arrastrando (mano perdida un momento)"
        else:
            self.t_perdida = None
            lm, mundo = manos[0], mundos[0]
            apertura = apertura_pellizco(mundo, lm, aspecto)
            info["apertura"] = apertura

            # Histéresis: cuesta más "soltar" que "cerrar", así no parpadea
            if self.pellizcando:
                cerrado = apertura < PELLIZCO_CERRAR + HUECO_SOLTAR
            else:
                cerrado = apertura < PELLIZCO_CERRAR
            self.frames_cerrado = self.frames_cerrado + 1 if cerrado else 0

            x, y = punto_mano(lm)
            info["borde"] = y > BORDE_ABAJO
            if self.pellizcando and not cerrado:
                if self.frames_abierto == 0:
                    self.t_abierto = ahora
                self.frames_abierto += 1
            else:
                self.frames_abierto = 0
            if self.pellizcando and self.frames_abierto >= FRAMES_SOLTAR:
                self._soltar(self.t_abierto, info, con_inercia=True)
            elif not self.pellizcando and self.frames_cerrado >= FRAMES_PELLIZCO:
                # Empieza un pellizco
                self.pellizcando = True
                self.arrastrando = False
                self.inicio_pellizco = ahora
                self.origen = (x, y)
                self.ultimo = (x, y)
                self.ultimo_t = ahora
                self.velocidad = 0.0
                self.inercia_v = 0.0
            elif self.pellizcando:
                # Suavizar la posición para que el scroll no tiemble
                mx = max(-SALTO_MAXIMO, min(SALTO_MAXIMO, x - self.ultimo[0]))
                my = max(-SALTO_MAXIMO, min(SALTO_MAXIMO, y - self.ultimo[1]))
                sx = self.ultimo[0] + mx * SUAVIZADO
                sy = self.ultimo[1] + my * SUAVIZADO
                if not self.arrastrando:
                    if math.hypot(sx - self.origen[0], sy - self.origen[1]) > ZONA_MUERTA:
                        self.arrastrando = True
                if self.arrastrando and self.activo:
                    dy = sy - self.ultimo[1]
                    info["scroll"] = self._scroll(dy)
                    dt = max(ahora - self.ultimo_t, 1e-3)
                    self.velocidad = self.velocidad * 0.6 + (dy / dt) * 0.4
                self.ultimo = (sx, sy)
                self.ultimo_t = ahora

            info["pellizco"] = self.pellizcando
            if self.pellizcando and info["borde"]:
                info["estado"] = "arrastrando - SUBE LA MANO, te sales de la camara"
            elif self.pellizcando:
                info["estado"] = "arrastrando" if self.arrastrando else "pellizco"
            else:
                info["estado"] = "mano lista"

        # Inercia después de soltar
        dt = min(ahora - self.t_frame, 0.1) if self.t_frame else 1 / 30
        self.t_frame = ahora
        if not self.pellizcando and self.inercia_v and self.activo:
            info["scroll"] += self._scroll(self.inercia_v * dt)
            self.inercia_v *= INERCIA_FRENADO ** dt
            if abs(self.inercia_v) < 0.05:
                self.inercia_v = 0.0

        # Toques -> clic (en Instagram el vídeo se pausa / reanuda con un clic)
        if info["toque"] and self.activo:
            self.toques = [t for t in self.toques if ahora - t < TOQUES_VENTANA] + [ahora]
            if len(self.toques) >= TOQUES_PAUSA:
                self.toques = []
                self.inercia_v = 0.0
                info["click"] = True
        return info

    def _soltar(self, ahora, info, con_inercia, puede_ser_toque=True):
        if not self.pellizcando:
            return
        duracion = ahora - self.inicio_pellizco
        self.frames_abierto = 0
        self.t_perdida = None
        if not self.arrastrando and duracion < TOQUE_MAX and con_inercia and puede_ser_toque:
            info["toque"] = True
        elif self.arrastrando and con_inercia and INERCIA and abs(self.velocidad) > INERCIA_MINIMA:
            self.inercia_v = self.velocidad
        self.pellizcando = False
        self.arrastrando = False


# ---------------- Dibujo ----------------
def dibujar_mano(frame, lm, color):
    h, w = frame.shape[:2]
    for c in vision.HandLandmarksConnections.HAND_CONNECTIONS:
        a, b = lm[c.start], lm[c.end]
        cv2.line(frame, (int(a.x * w), int(a.y * h)), (int(b.x * w), int(b.y * h)), color, 2)


def texto(frame, msg, pos, escala=0.7, color=(255, 255, 255), grosor=2):
    cv2.putText(frame, msg, pos, cv2.FONT_HERSHEY_SIMPLEX, escala, (0, 0, 0), grosor + 3)
    cv2.putText(frame, msg, pos, cv2.FONT_HERSHEY_SIMPLEX, escala, color, grosor)


def dibujar_barra(frame, apertura, pellizco):
    """Barra abajo: lo abiertos que están los dedos y dónde está el umbral de pellizco."""
    h, w = frame.shape[:2]
    x0, x1, y0, y1 = 20, 320, h - 45, h - 25
    escala = 1.5   # la barra va de 0 a 1.5 de apertura
    relleno = int(x0 + (x1 - x0) * min(apertura / escala, 1))
    cv2.rectangle(frame, (x0, y0), (relleno, y1), (0, 220, 0) if pellizco else (200, 200, 200), -1)
    cv2.rectangle(frame, (x0, y0), (x1, y1), (255, 255, 255), 2)
    for umbral, color in ((PELLIZCO_CERRAR, (0, 255, 0)), (PELLIZCO_CERRAR + HUECO_SOLTAR, (0, 165, 255))):
        ux = int(x0 + (x1 - x0) * min(umbral / escala, 1))
        cv2.line(frame, (ux, y0 - 6), (ux, y1 + 6), color, 3)
    texto(frame, f"apertura {apertura:.2f}  | pellizco < {PELLIZCO_CERRAR:.2f}  ([ / ] para ajustar)",
          (x0, y0 - 12), 0.5)


def main():
    global SENSIBILIDAD, INERCIA, PELLIZCO_CERRAR
    descargar_modelo()
    detector = vision.HandLandmarker.create_from_options(vision.HandLandmarkerOptions(
        base_options=mp_python.BaseOptions(model_asset_path=MODELO),
        running_mode=vision.RunningMode.VIDEO,
        num_hands=2,
        min_hand_detection_confidence=0.6,
        min_tracking_confidence=0.5,
    ))
    cam = rapido_mac.CamaraRapida(0)
    if not cam.isOpened():
        print("No se pudo abrir la cámara. Revisa el permiso de Cámara para tu Terminal.")
        return

    g = Pellizco()
    invertido = False
    aviso, aviso_t = "", 0.0
    inicio = time.monotonic()

    print("Listo. Pon el ratón encima de Instagram, pellizca y arrastra. 'q' para salir.")
    while True:
        ok, frame = cam.read()
        if not ok:
            break
        frame = cv2.flip(frame, 1)  # efecto espejo
        h, w = frame.shape[:2]
        ahora = time.monotonic()
        imagen = mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        resultado = detector.detect_for_video(imagen, int((ahora - inicio) * 1000))
        manos, mundos = resultado.hand_landmarks, resultado.hand_world_landmarks

        info = g.procesar(manos, mundos, ahora, w / h)
        if info["scroll"]:
            rapido_mac.scroll(-info["scroll"] if invertido else info["scroll"])
        if info["click"]:
            rapido_mac.clic()
            aviso, aviso_t = "CLIC", ahora

        # --- Dibujo ---
        if len(manos) >= 2:
            for m in manos:
                dibujar_mano(frame, m, (0, 0, 255))
        elif info["lm"] is not None:
            lm = info["lm"]
            dibujar_mano(frame, lm, (0, 220, 0) if info["pellizco"] else (160, 160, 160))
            # Punto entre pulgar e índice: se rellena al pellizcar
            px = int((lm[4].x + lm[8].x) / 2 * w)
            py = int((lm[4].y + lm[8].y) / 2 * h)
            if info["pellizco"]:
                cv2.circle(frame, (px, py), 14, (0, 255, 0), -1)
            else:
                # El círculo se encoge a medida que juntas los dedos
                radio = int(14 + 30 * max(0.0, min(1.0, (info["apertura"] - PELLIZCO_CERRAR) / 0.6)))
                cv2.circle(frame, (px, py), radio, (255, 255, 255), 2)
            dibujar_barra(frame, info["apertura"], info["pellizco"])

        texto(frame, "ACTIVO" if g.activo else "PAUSA", (20, 45), 1.3,
              (0, 220, 0) if g.activo else (0, 0, 255), 3)
        texto(frame, info["estado"], (20, 80), 0.7, (0, 0, 255) if info["borde"] else (255, 255, 255))
        texto(frame, f"Sensibilidad: {SENSIBILIDAD}  Inercia: {'si' if INERCIA else 'no'}  "
                     f"Invertido: {'si' if invertido else 'no'}  (p/i/m/+/-/[/]/q)", (20, 110), 0.5)
        if ahora - aviso_t < 0.7:
            texto(frame, aviso, (w // 2 - 120, h // 2), 1.6, (0, 255, 255), 4)
        cv2.imshow("Scroll con gestos (pellizco)", frame)

        tecla = cv2.waitKey(1) & 0xFF
        if tecla == ord("q"):
            break
        if tecla == ord("p"):
            g.activo = not g.activo
            g.inercia_v = 0.0
            aviso, aviso_t = ("REANUDADO" if g.activo else "PAUSADO"), ahora
        if tecla == ord("i"):
            invertido = not invertido
        if tecla == ord("["):
            PELLIZCO_CERRAR = max(0.10, round(PELLIZCO_CERRAR - 0.05, 2))
        if tecla == ord("]"):
            PELLIZCO_CERRAR = min(1.20, round(PELLIZCO_CERRAR + 0.05, 2))
        if tecla == ord("m"):
            INERCIA = not INERCIA
        if tecla in (ord("+"), ord("=")):
            SENSIBILIDAD += 20
        if tecla == ord("-"):
            SENSIBILIDAD = max(20, SENSIBILIDAD - 20)

    cam.release()
    cv2.destroyAllWindows()
    detector.close()


if __name__ == "__main__":
    main()
