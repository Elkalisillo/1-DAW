"""
Scroll con pellizco al estilo Vision Pro, con IA entrenada con TU mano.

Mejoras respecto a scroll_gestos_pinch.py:
  1) IA personal: la primera vez grabas unos 40 segundos (pellizco, mano abierta,
     dedos casi juntos...) y el programa entrena una pequeña red neuronal que
     aprende cómo es TU pellizco con TU cámara y TU luz. Tecla c para reentrenar.
  2) Filtro One Euro: quita el temblor con la mano quieta y casi no añade retraso
     al moverla rápido (es el filtro que se usa en realidad virtual).
  3) Cámara a 60 fotogramas por segundo si la cámara lo permite (se ve arriba).

Gestos:
  🤏 PELLIZCAR Y ARRASTRAR: junta pulgar e índice, y sin soltarlos mueve la mano
        - hacia ARRIBA -> el contenido sube (siguiente post / reel)
        - hacia ABAJO  -> el contenido baja (post / reel anterior)
     Al soltar con la mano en movimiento, el scroll sigue un poco por inercia.
  👌 TOQUE RÁPIDO: juntar y separar pulgar e índice rápido, sin mover la mano
        -> CLIC donde está el ratón (pausa / reanuda el vídeo de Instagram)

Teclas (con la ventana de la cámara activa):
  c  -> volver a entrenar la IA con tu mano desde cero
  Para ENTRENAR / CORREGIR la IA sobre la marcha (graban 2 segundos de tu mano y la IA aprende):
  n  -> "NO tengo los dedos juntos": úsala cuando la IA detecta pellizco y no lo estás haciendo
  s  -> "SÍ tengo los dedos juntos": pellizca, pulsa s y mantén el pellizco 2 segundos
        (úsala cuando pellizcas y la IA no lo detecta)
  [  -> IA más exigente (pellizca menos)   ]  -> IA más fácil (pellizca más)
  p  -> pausar / reanudar el PROGRAMA (deja de hacer scroll)
  i  -> invertir dirección
  m  -> inercia sí / no
  +  -> más sensibilidad      -  -> menos sensibilidad
  q  -> salir

El scroll y el clic van a la ventana que está debajo del puntero del ratón:
deja el ratón encima de Instagram.
"""

import math
import os
import ssl
import time
import urllib.request

import certifi
import cv2
import joblib
import mediapipe as mp
import numpy as np
import pyautogui

import rapido_mac  # ratón sin pausas y cámara sin cola de fotogramas (evita el lag)
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision
from sklearn.model_selection import cross_val_score
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

CARPETA = os.path.dirname(os.path.abspath(__file__))
MODELO = os.path.join(CARPETA, "hand_landmarker.task")
MODELO_URL = ("https://storage.googleapis.com/mediapipe-models/hand_landmarker/"
              "hand_landmarker/float16/1/hand_landmarker.task")
CARPETA_IA = os.path.join(CARPETA, "ia_pellizco")
RUTA_IA = os.path.join(CARPETA_IA, "modelo.joblib")
RUTA_DATOS = os.path.join(CARPETA_IA, "datos.npz")

# ---------------- Ajustes ----------------
# IA
PROB_CERRAR = 0.80         # probabilidad de pellizco para empezar a pellizcar ([ y ] para ajustar)
HUECO_PROB = 0.45          # se suelta al bajar de PROB_CERRAR - HUECO_PROB (evita parpadeos)
APERTURA_VETO = 0.90       # si pulgar e índice están más separados que esto (medido sin IA),
                           # NO es pellizco aunque la IA diga que sí
SEGUNDOS_CORRECCION = 2.0  # lo que graba la tecla n
PESO_CORRECCION = 3        # cuántas veces cuenta cada muestra corregida al reentrenar
SUAVIZADO_PROB = 0.6       # 1 = sin suavizar la probabilidad, más bajo = más estable
# Cámara
FPS_DESEADOS = 60
# Filtro One Euro (posición de la mano)
EURO_MIN_CORTE = 1.5       # más bajo = menos temblor con la mano quieta (pero más retraso)
EURO_BETA = 3.0            # más alto = menos retraso al mover rápido
# Pellizco y scroll
FRAMES_PELLIZCO = 2        # frames seguidos para dar por bueno el pellizco
FRAMES_SOLTAR = 3          # frames seguidos con los dedos abiertos para soltar (perdona parpadeos)
PERDON_SIN_MANO = 0.30     # segundos que se mantiene el pellizco si la cámara pierde la mano
SALTO_MAXIMO = 0.15        # movimiento máximo por frame (evita saltos raros al recuperar la mano)
BORDE_ABAJO = 0.82         # si la palma baja de aquí, avisa de que te sales de la cámara
SENSIBILIDAD = 120         # unidades de scroll por recorrer toda la altura de la imagen
ZONA_MUERTA = 0.02         # movimiento mínimo (fracción de la imagen) para empezar a arrastrar
TOQUE_MAX = 0.35           # un pellizco más corto que esto y sin moverse = toque (clic)
TOQUES_PAUSA = 1           # toques seguidos necesarios para hacer clic (pon 2 si hace clic sin querer)
TOQUES_VENTANA = 0.6       # segundos máximos entre toques cuando TOQUES_PAUSA = 2
INERCIA = True
INERCIA_FRENADO = 0.04     # fracción de velocidad que queda tras 1 segundo
INERCIA_MINIMA = 0.15      # velocidad (imagen/segundo) mínima al soltar para que haya inercia

# Entrenamiento: (etiqueta, es_pellizco, segundos, instrucción)
PASOS_ENTRENAMIENTO = [
    ("abierta", 0, 7, "Mano ABIERTA: muevela y girala"),
    ("casi", 0, 9, "Dedos CASI juntos SIN tocarse: acerca y aleja un poco"),
    ("pellizco", 1, 9, "PELLIZCA (pulgar + indice) y mantenlo: mueve la mano"),
    ("relajada", 0, 7, "Mano relajada, puno, otros dedos... lo que no sea pellizco"),
    ("pellizco_giro", 1, 9, "PELLIZCA otra vez: sube, baja, gira y apunta a la camara"),
]
DESCARTE_INICIO = 0.6      # segundos que se ignoran al empezar cada paso (mientras cambias de gesto)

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


# ---------------- Medidas de la mano ----------------
def distancia3d(a, b):
    return math.sqrt((a.x - b.x) ** 2 + (a.y - b.y) ** 2 + (a.z - b.z) ** 2)


def distancia2d(a, b, aspecto):
    return math.hypot((a.x - b.x) * aspecto, a.y - b.y)


def angulo(a, b, c):
    """Ángulo en b (grados) formado por a-b-c, en 3D."""
    v1 = (a.x - b.x, a.y - b.y, a.z - b.z)
    v2 = (c.x - b.x, c.y - b.y, c.z - b.z)
    n = math.sqrt(sum(v * v for v in v1)) * math.sqrt(sum(v * v for v in v2))
    if n == 0:
        return 0.0
    cos = sum(p * q for p, q in zip(v1, v2)) / n
    return math.degrees(math.acos(max(-1.0, min(1.0, cos))))


# Puntos del pulgar y del índice/corazón entre los que se miden distancias
PULGAR = (2, 3, 4)
OTROS = (5, 6, 7, 8, 12)


def caracteristicas(mundo, lm, aspecto):
    """
    Lo que "ve" la IA de cada fotograma. Todo está dividido entre el ancho de la
    palma, así que no depende de lo cerca que estés de la cámara ni de dónde esté
    la mano en la imagen.
    """
    palma3 = distancia3d(mundo[5], mundo[17]) or 1e-6
    palma2 = distancia2d(lm[5], lm[17], aspecto) or 1e-6
    f = []
    for a in PULGAR:
        for b in OTROS:
            f.append(distancia3d(mundo[a], mundo[b]) / palma3)
            f.append(distancia2d(lm[a], lm[b], aspecto) / palma2)
    # Cómo de doblados están el pulgar y el índice
    f.append(angulo(mundo[2], mundo[3], mundo[4]) / 180)
    f.append(angulo(mundo[5], mundo[6], mundo[7]) / 180)
    f.append(angulo(mundo[6], mundo[7], mundo[8]) / 180)
    f.append(angulo(mundo[0], mundo[5], mundo[8]) / 180)
    return f


def apertura_simple(mundo, lm, aspecto):
    """Medida antigua (sin IA): solo se usa para la barra de la pantalla."""
    a3 = min(distancia3d(mundo[4], mundo[8]), distancia3d(mundo[4], mundo[7]))
    a3 /= distancia3d(mundo[5], mundo[17]) or 1e-6
    a2 = min(distancia2d(lm[4], lm[8], aspecto), distancia2d(lm[4], lm[7], aspecto))
    a2 /= distancia2d(lm[5], lm[17], aspecto) or 1e-6
    return min(a3, a2)


def punto_mano(lm):
    # Centro de la palma: se mueve con la mano pero no con los dedos al pellizcar
    return (lm[0].x + lm[5].x + lm[17].x) / 3, (lm[0].y + lm[5].y + lm[17].y) / 3


# ---------------- Filtro One Euro ----------------
class FiltroOneEuro:
    """
    Filtro adaptativo: si la mano va despacio filtra mucho (quita el temblor) y
    si va rápido filtra poco (no se nota retraso). Casiez et al., 2012.
    """

    def __init__(self, min_corte=EURO_MIN_CORTE, beta=EURO_BETA, corte_derivada=1.0):
        self.min_corte, self.beta, self.corte_d = min_corte, beta, corte_derivada
        self.x = None
        self.dx = 0.0
        self.t = None

    @staticmethod
    def _alfa(dt, corte):
        tau = 1.0 / (2 * math.pi * corte)
        return 1.0 / (1.0 + tau / dt)

    def reiniciar(self):
        self.x, self.dx, self.t = None, 0.0, None

    def __call__(self, x, t):
        if self.x is None:
            self.x, self.t = x, t
            return x
        dt = max(t - self.t, 1e-3)
        self.t = t
        dx = (x - self.x) / dt
        a_d = self._alfa(dt, self.corte_d)
        self.dx = a_d * dx + (1 - a_d) * self.dx
        corte = self.min_corte + self.beta * abs(self.dx)
        a = self._alfa(dt, corte)
        self.x = a * x + (1 - a) * self.x
        return self.x


# ---------------- IA del pellizco ----------------
def entrenar(X, y, medir=True):
    """Entrena una red neuronal pequeña. Devuelve el modelo y su precisión estimada."""
    modelo = make_pipeline(
        StandardScaler(),
        MLPClassifier(hidden_layer_sizes=(32, 16), max_iter=800, early_stopping=True, random_state=0),
    )
    # Precisión con validación cruzada (datos que el modelo no ha visto al entrenar)
    precision = float(np.mean(cross_val_score(modelo, X, y, cv=5))) if medir else None
    modelo.fit(X, y)
    return modelo, precision


def corregir_ia(nuevas_X, es_pellizco):
    """Añade muestras corregidas a los datos guardados y reentrena (rápido, sin medir)."""
    datos = np.load(RUTA_DATOS)
    # Las correcciones cuentan triple: son justo los casos en los que la IA se equivoca
    nuevas = np.repeat(np.array(nuevas_X), PESO_CORRECCION, axis=0)
    X = np.vstack([datos["X"], nuevas])
    y = np.concatenate([datos["y"], np.full(len(nuevas), es_pellizco)])
    modelo, _ = entrenar(X, y, medir=False)
    joblib.dump(modelo, RUTA_IA)
    np.savez(RUTA_DATOS, X=X, y=y)
    return modelo


def cargar_ia():
    if os.path.exists(RUTA_IA):
        try:
            return joblib.load(RUTA_IA)
        except Exception as e:  # modelo de otra versión de scikit-learn, etc.
            print(f"No se pudo cargar la IA guardada ({e}). Hay que reentrenar.")
    return None


# ---------------- Lógica del pellizco ----------------
class Pellizco:
    """Lógica de gestos sin cámara ni pantalla: recibe manos, devuelve qué hacer."""

    def __init__(self, ia):
        self.ia = ia
        self.activo = True
        self.pellizcando = False
        self.frames_cerrado = 0
        self.inicio_pellizco = 0.0
        self.arrastrando = False
        self.origen = None           # posición al empezar el pellizco
        self.ultimo = None           # última posición filtrada
        self.ultimo_t = 0.0
        self.velocidad = 0.0         # imagen/segundo en vertical (suavizada)
        self.inercia_v = 0.0
        self.acumulado = 0.0         # scroll fraccionario pendiente
        self.toques = []             # momentos de los toques recientes
        self.t_frame = 0.0           # momento del frame anterior
        self.frames_abierto = 0      # frames seguidos con los dedos abiertos durante un pellizco
        self.t_abierto = None        # cuándo empezaron a abrirse
        self.t_perdida = None        # cuándo se perdió la mano durante un pellizco
        self.prob = 0.0              # probabilidad de pellizco (suavizada)
        self.caract = None           # características del último frame (para corregir la IA)
        self.corrigiendo_hasta = 0.0 # mientras dure, no hay pellizcos (se está grabando una corrección)
        self.filtro_x = FiltroOneEuro()
        self.filtro_y = FiltroOneEuro()

    def _scroll(self, dy):
        """Convierte un movimiento vertical en unidades de scroll enteras."""
        # Mano hacia arriba (dy < 0) = contenido hacia arriba = scroll negativo
        self.acumulado += dy * SENSIBILIDAD
        unidades = int(self.acumulado)
        self.acumulado -= unidades
        return unidades

    def probabilidad(self, mundo, lm, aspecto):
        self.caract = caracteristicas(mundo, lm, aspecto)
        p = float(self.ia.predict_proba(np.array([self.caract]))[0][1])
        self.prob = self.prob + (p - self.prob) * SUAVIZADO_PROB
        return self.prob

    def procesar(self, manos, mundos, ahora, aspecto=16 / 9):
        info = {"estado": "sin mano", "prob": None, "apertura": None, "pellizco": False, "scroll": 0,
                "toque": False, "click": False, "borde": False,
                "lm": manos[0] if len(manos) == 1 else None}

        if len(manos) >= 2:
            info["estado"] = "ignorado: 2 manos"
            self._soltar(ahora, info, con_inercia=False)
            self.frames_cerrado = 0
            self.prob = 0.0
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
                self.prob = 0.0
                self.filtro_x.reiniciar()
                self.filtro_y.reiniciar()
        else:
            self.t_perdida = None
            lm, mundo = manos[0], mundos[0]
            prob = self.probabilidad(mundo, lm, aspecto)
            info["prob"] = prob
            info["apertura"] = apertura_simple(mundo, lm, aspecto)

            # Histéresis: cuesta más "soltar" que "cerrar", así no parpadea
            if self.pellizcando:
                cerrado = prob > max(0.05, PROB_CERRAR - HUECO_PROB)
            else:
                # Veto: si los dedos están claramente separados, no es pellizco diga lo que diga la IA
                cerrado = prob > PROB_CERRAR and info["apertura"] < APERTURA_VETO
            if ahora < self.corrigiendo_hasta:
                cerrado = False
            self.frames_cerrado = self.frames_cerrado + 1 if cerrado else 0

            # Posición de la mano filtrada con One Euro
            x0, y0 = punto_mano(lm)
            x = self.filtro_x(x0, ahora)
            y = self.filtro_y(y0, ahora)
            info["borde"] = y0 > BORDE_ABAJO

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
                mx = max(-SALTO_MAXIMO, min(SALTO_MAXIMO, x - self.ultimo[0]))
                my = max(-SALTO_MAXIMO, min(SALTO_MAXIMO, y - self.ultimo[1]))
                sx, sy = self.ultimo[0] + mx, self.ultimo[1] + my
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


# ---------------- Cámara y dibujo ----------------
def abrir_camara():
    cam = rapido_mac.CamaraRapida(0)
    if not cam.isOpened():
        print("No se pudo abrir la cámara. Revisa el permiso de Cámara para tu Terminal.")
        return None
    cam.set(cv2.CAP_PROP_FPS, FPS_DESEADOS)
    cam.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
    cam.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
    print(f"Cámara: pedidos {FPS_DESEADOS} FPS, la cámara dice {cam.get(cv2.CAP_PROP_FPS):.0f} FPS")
    return cam


class Lector:
    """Lee fotogramas, detecta las manos y mide los FPS reales."""

    def __init__(self, cam, detector):
        self.cam, self.detector = cam, detector
        self.inicio = time.monotonic()
        self.ultimo_ts = -1
        self.tiempos = []

    def leer(self):
        ok, frame = self.cam.read()
        if not ok:
            return None, None, None, None
        frame = cv2.flip(frame, 1)  # efecto espejo
        ahora = time.monotonic()
        self.tiempos = [t for t in self.tiempos if ahora - t < 1.0] + [ahora]
        ts = max(int((ahora - self.inicio) * 1000), self.ultimo_ts + 1)  # MediaPipe exige tiempos crecientes
        self.ultimo_ts = ts
        imagen = mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        resultado = self.detector.detect_for_video(imagen, ts)
        return frame, ahora, resultado.hand_landmarks, resultado.hand_world_landmarks

    @property
    def fps(self):
        return len(self.tiempos)


def dibujar_mano(frame, lm, color):
    h, w = frame.shape[:2]
    for c in vision.HandLandmarksConnections.HAND_CONNECTIONS:
        a, b = lm[c.start], lm[c.end]
        cv2.line(frame, (int(a.x * w), int(a.y * h)), (int(b.x * w), int(b.y * h)), color, 2)


def texto(frame, msg, pos, escala=0.7, color=(255, 255, 255), grosor=2):
    cv2.putText(frame, msg, pos, cv2.FONT_HERSHEY_SIMPLEX, escala, (0, 0, 0), grosor + 3)
    cv2.putText(frame, msg, pos, cv2.FONT_HERSHEY_SIMPLEX, escala, color, grosor)


def dibujar_barra_prob(frame, prob, pellizco, apertura):
    """Barra abajo: probabilidad de pellizco según la IA, con los umbrales marcados."""
    h, w = frame.shape[:2]
    x0, x1, y0, y1 = 20, 320, h - 45, h - 25
    relleno = int(x0 + (x1 - x0) * prob)
    cv2.rectangle(frame, (x0, y0), (relleno, y1), (0, 220, 0) if pellizco else (200, 200, 200), -1)
    cv2.rectangle(frame, (x0, y0), (x1, y1), (255, 255, 255), 2)
    for umbral, color in ((max(0.05, PROB_CERRAR - HUECO_PROB), (0, 165, 255)), (PROB_CERRAR, (0, 255, 0))):
        ux = int(x0 + (x1 - x0) * umbral)
        cv2.line(frame, (ux, y0 - 6), (ux, y1 + 6), color, 3)
    vetado = apertura >= APERTURA_VETO
    texto(frame, f"IA: pellizco {prob * 100:.0f}% (umbral {PROB_CERRAR * 100:.0f}%)   "
                 f"separacion: {apertura:.2f}{'  -> dedos separados, NO cuenta' if vetado else ''}",
          (x0, y0 - 12), 0.5, (0, 200, 255) if vetado else (255, 255, 255))


# ---------------- Entrenamiento ----------------
def grabar_entrenamiento(lector):
    """Te guía por los pasos, graba las características y entrena la IA."""
    X, y = [], []
    nombre_ventana = "Entrenando la IA con tu mano"
    for n, (etiqueta, es_pellizco, segundos, instruccion) in enumerate(PASOS_ENTRENAMIENTO, 1):
        for fase, duracion in (("prepara", 3.0), ("graba", float(segundos))):
            t0 = time.monotonic()
            while time.monotonic() - t0 < duracion:
                frame, ahora, manos, mundos = lector.leer()
                if frame is None:
                    return None
                h, w = frame.shape[:2]
                aspecto = w / h
                transcurrido = ahora - t0
                grabado = False
                if len(manos) == 1:
                    dibujar_mano(frame, manos[0], (0, 220, 0) if es_pellizco else (255, 200, 0))
                    if fase == "graba" and transcurrido > DESCARTE_INICIO:
                        X.append(caracteristicas(mundos[0], manos[0], aspecto))
                        y.append(es_pellizco)
                        grabado = True

                cv2.rectangle(frame, (0, 0), (w, 120), (40, 40, 40), -1)
                texto(frame, f"Paso {n}/{len(PASOS_ENTRENAMIENTO)}   muestras: {len(X)}", (20, 30), 0.6,
                      (200, 200, 200))
                if fase == "prepara":
                    texto(frame, f"PREPARATE ({duracion - transcurrido:.0f})", (20, 70), 1.0, (0, 200, 255), 3)
                    texto(frame, instruccion, (20, 105), 0.7)
                else:
                    texto(frame, instruccion, (20, 70), 0.75, (0, 255, 0) if es_pellizco else (255, 200, 0), 2)
                    texto(frame, f"GRABANDO {duracion - transcurrido:.1f}s", (20, 105), 0.7, (0, 0, 255))
                    cv2.rectangle(frame, (0, 115), (int(w * transcurrido / duracion), 120), (0, 0, 255), -1)
                if fase == "graba" and not grabado:
                    texto(frame, "No veo una mano (o hay dos)", (20, 150), 0.7, (0, 0, 255))
                texto(frame, "q: cancelar", (20, h - 15), 0.5, (200, 200, 200), 1)
                cv2.imshow(nombre_ventana, frame)
                if cv2.waitKey(1) & 0xFF == ord("q"):
                    cv2.destroyWindow(nombre_ventana)
                    return None
    cv2.destroyWindow(nombre_ventana)

    X, y = np.array(X), np.array(y)
    if len(set(y)) < 2 or min(np.sum(y == 0), np.sum(y == 1)) < 30:
        print("No hay suficientes muestras de pellizco y de no-pellizco. Vuelve a intentarlo.")
        return None
    print(f"Entrenando con {len(y)} muestras ({int(np.sum(y))} de pellizco)...")
    modelo, precision = entrenar(X, y)
    os.makedirs(CARPETA_IA, exist_ok=True)
    joblib.dump(modelo, RUTA_IA)
    np.savez(RUTA_DATOS, X=X, y=y)
    print(f"IA entrenada. Precisión estimada: {precision * 100:.1f}%")
    return modelo, precision


# ---------------- Programa principal ----------------
def main():
    global SENSIBILIDAD, INERCIA, PROB_CERRAR
    descargar_modelo()
    detector = vision.HandLandmarker.create_from_options(vision.HandLandmarkerOptions(
        base_options=mp_python.BaseOptions(model_asset_path=MODELO),
        running_mode=vision.RunningMode.VIDEO,
        num_hands=2,
        min_hand_detection_confidence=0.6,
        min_tracking_confidence=0.5,
    ))
    cam = abrir_camara()
    if cam is None:
        return
    lector = Lector(cam, detector)

    ia = cargar_ia()
    aviso, aviso_t = "", 0.0
    if ia is None:
        print("Primera vez: vamos a entrenar la IA con tu mano (unos 50 segundos).")
        resultado = grabar_entrenamiento(lector)
        if resultado is None:
            print("Entrenamiento cancelado.")
            cam.release()
            cv2.destroyAllWindows()
            return
        ia, precision = resultado
        aviso, aviso_t = f"IA lista: {precision * 100:.0f}%", time.monotonic() + 1.5

    g = Pellizco(ia)
    invertido = False
    correccion = []                # muestras que se están grabando con la tecla n o s
    correccion_es_pellizco = 0     # 0 = tecla n (no es pellizco), 1 = tecla s (sí es pellizco)

    print("Listo. Pon el ratón encima de Instagram, pellizca y arrastra. 'q' para salir.")
    while True:
        frame, ahora, manos, mundos = lector.leer()
        if frame is None:
            break
        h, w = frame.shape[:2]

        info = g.procesar(manos, mundos, ahora, w / h)

        # --- Corrección con las teclas n / s: graba 2 s de tu mano y reentrena ---
        if ahora < g.corrigiendo_hasta:
            if len(manos) == 1 and g.caract is not None:
                correccion.append(g.caract)
            restante = g.corrigiendo_hasta - ahora
            if correccion_es_pellizco:
                msg, color = f"APRENDIENDO: esto SI es pellizco ({restante:.1f}s) - manten los dedos juntos", (0, 255, 0)
            else:
                msg, color = f"APRENDIENDO: esto NO es pellizco ({restante:.1f}s) - mueve la mano como antes", (0, 200, 255)
            texto(frame, msg, (20, 170), 0.65, color, 2)
            if len(manos) != 1:
                texto(frame, "No veo una mano (o hay dos)", (20, 200), 0.6, (0, 0, 255))
        elif correccion:
            if len(correccion) >= 10:
                g.ia = corregir_ia(correccion, correccion_es_pellizco)
                que = "SI pellizco" if correccion_es_pellizco else "NO pellizco"
                aviso, aviso_t = f"IA corregida: {que} (+{len(correccion)})", ahora
            else:
                aviso, aviso_t = "Pocas muestras, repite", ahora
            correccion = []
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
            px = int((lm[4].x + lm[8].x) / 2 * w)
            py = int((lm[4].y + lm[8].y) / 2 * h)
            if info["pellizco"]:
                cv2.circle(frame, (px, py), 14, (0, 255, 0), -1)
            else:
                # El círculo se encoge a medida que la IA ve más probable el pellizco
                radio = int(14 + 30 * (1 - min(1.0, info["prob"] / PROB_CERRAR)))
                cv2.circle(frame, (px, py), radio, (255, 255, 255), 2)
            dibujar_barra_prob(frame, info["prob"], info["pellizco"], info["apertura"])

        texto(frame, "ACTIVO" if g.activo else "PAUSA", (20, 45), 1.3,
              (0, 220, 0) if g.activo else (0, 0, 255), 3)
        texto(frame, f"FPS: {lector.fps}", (w - 140, 40), 0.8,
              (0, 220, 0) if lector.fps >= 45 else (0, 200, 255), 2)
        texto(frame, info["estado"], (20, 80), 0.7, (0, 0, 255) if info["borde"] else (255, 255, 255))
        texto(frame, f"Sensibilidad: {SENSIBILIDAD}  Inercia: {'si' if INERCIA else 'no'}  "
                     f"Invertido: {'si' if invertido else 'no'}  (c/[/]/p/i/m/+/-/q)", (20, 110), 0.5)
        texto(frame, "Entrenar IA:  n = NO tengo los dedos juntos   s = SI tengo los dedos juntos",
              (20, 135), 0.5, (0, 255, 255), 1)
        if ahora - aviso_t < 0.7:
            texto(frame, aviso, (w // 2 - 160, h // 2), 1.6, (0, 255, 255), 4)
        cv2.imshow("Scroll con gestos (pellizco IA)", frame)

        tecla = cv2.waitKey(1) & 0xFF
        if tecla == ord("q"):
            break
        if tecla == ord("c"):
            resultado = grabar_entrenamiento(lector)
            if resultado is not None:
                g.ia, precision = resultado
                aviso, aviso_t = f"IA lista: {precision * 100:.0f}%", time.monotonic() + 1.5
        if tecla in (ord("n"), ord("s")) and ahora >= g.corrigiendo_hasta:
            g.corrigiendo_hasta = ahora + SEGUNDOS_CORRECCION
            g._soltar(ahora, info, con_inercia=False, puede_ser_toque=False)
            correccion = []
            correccion_es_pellizco = 1 if tecla == ord("s") else 0
        if tecla == ord("["):
            PROB_CERRAR = min(0.98, round(PROB_CERRAR + 0.05, 2))
        if tecla == ord("]"):
            PROB_CERRAR = max(0.50, round(PROB_CERRAR - 0.05, 2))
        if tecla == ord("p"):
            g.activo = not g.activo
            g.inercia_v = 0.0
            aviso, aviso_t = ("REANUDADO" if g.activo else "PAUSADO"), ahora
        if tecla == ord("i"):
            invertido = not invertido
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
