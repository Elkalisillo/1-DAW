"""
Scroll moviendo SOLO el dedo índice, como si hicieras scroll en el móvil, con IA entrenada con TU mano.

Cómo se usa:
  ☝️ Pon la mano en "postura de scroll": índice estirado y el resto recogidos o relajados,
     y deja la mano quieta. Mueve SOLO el dedo (poquito, como en la pantalla del móvil):
        - golpe de dedo hacia ARRIBA -> el contenido sube (siguiente post / reel)
        - golpe de dedo hacia ABAJO  -> el contenido baja (post / reel anterior)
     Cuenta el movimiento RÁPIDO del dedo. Al volver el dedo despacio a su sitio no hace nada,
     igual que en el móvil cuando levantas el dedo para el siguiente deslizamiento.
     Tras un golpe rápido, el scroll sigue un poco por inercia.
  👌 Toque rápido PULGAR + ÍNDICE -> CLIC donde está el ratón (pausa / reanuda el vídeo)

La IA aprende cuándo tu mano está en postura de scroll (para no hacer scroll al tocarte
la cara, coger algo, etc.). La primera vez te pide unos 50 segundos de entrenamiento.

Teclas (con la ventana de la cámara activa):
  Para ENTRENAR / CORREGIR la IA sobre la marcha (graban 2 segundos de tu mano y la IA aprende):
  n  -> "NO estoy en postura de scroll": úsala cuando hace scroll sin que quieras
  s  -> "SÍ estoy en postura de scroll": ponte en postura, pulsa s y mueve el dedo 2 segundos
  c  -> volver a entrenar la IA desde cero (borra las correcciones)
  [  -> IA más exigente      ]  -> IA más fácil
  p  -> pausar / reanudar el PROGRAMA
  i  -> invertir dirección
  m  -> inercia sí / no
  +  -> más sensibilidad     -  -> menos sensibilidad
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
CARPETA_IA = os.path.join(CARPETA, "ia_dedo")
RUTA_IA = os.path.join(CARPETA_IA, "modelo.joblib")
RUTA_DATOS = os.path.join(CARPETA_IA, "datos.npz")

# ---------------- Ajustes ----------------
# IA (postura de scroll)
PROB_ENTRAR = 0.75         # probabilidad para entrar en postura de scroll ([ y ] para ajustar)
HUECO_PROB = 0.40          # se sale al bajar de PROB_ENTRAR - HUECO_PROB
SUAVIZADO_PROB = 0.5
SEGUNDOS_CORRECCION = 2.0
PESO_CORRECCION = 3        # cuántas veces cuenta cada muestra corregida
# Cámara y filtro
FPS_DESEADOS = 60
EURO_MIN_CORTE = 2.0       # más bajo = menos temblor (más retraso)
EURO_BETA = 0.8            # más alto = menos retraso al mover rápido
# Movimiento del dedo (medido en "palmas": 1 = el largo de tu palma)
VEL_EMPEZAR = 1.6          # velocidad del dedo (palmas/segundo) para que cuente como golpe
VEL_TERMINAR = 0.6         # por debajo de esto el golpe termina
BLOQUEO_RETORNO = 0.45     # segundos en que se ignora el dedo volviendo en sentido contrario
SENSIBILIDAD = 50          # unidades de scroll por cada "palma" que se mueve la punta del dedo
INERCIA = True
INERCIA_FACTOR = 0.8       # cuánta velocidad del golpe pasa a la inercia
INERCIA_FRENADO = 0.03     # fracción de velocidad que queda tras 1 segundo
# Clic (toque pulgar + índice)
TOQUE_CERRADO = 0.35       # pulgar-índice por debajo de esto = tocándose
TOQUE_ABIERTO = 0.55       # por encima = separados
TOQUE_MAX = 0.40           # el toque debe durar menos que esto
SIN_GOLPE_ANTES = 0.30     # no hay clic si acabas de dar un golpe de dedo

# Entrenamiento: (etiqueta, es_postura, segundos, instrucción)
PASOS_ENTRENAMIENTO = [
    ("postura", 1, 10, "POSTURA DE SCROLL: indice estirado, mano quieta, mueve el dedo arriba/abajo"),
    ("postura_giro", 1, 9, "POSTURA DE SCROLL otra vez: gira un poco la mano, acercala y alejala"),
    ("abierta", 0, 7, "Mano ABIERTA: muevela y girala"),
    ("puno", 0, 7, "Puno cerrado y mano relajada"),
    ("otros", 0, 10, "Lo que NO sea scrollear: tocate la cara, coge algo, dos dedos..."),
]
DESCARTE_INICIO = 0.6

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


# (base, nudillo, nudillo, punta) de cada dedo
DEDOS = {"pulgar": (1, 2, 3, 4), "indice": (5, 6, 7, 8), "corazon": (9, 10, 11, 12),
         "anular": (13, 14, 15, 16), "menique": (17, 18, 19, 20)}


def caracteristicas(mundo):
    """
    Lo que "ve" la IA: cuánto se dobla cada articulación y lo lejos que está cada punta
    de la muñeca (dividido entre el ancho de la palma). En 3D, así da igual la distancia
    a la cámara y la posición de la mano en la imagen.
    """
    palma = distancia3d(mundo[5], mundo[17]) or 1e-6
    f = []
    for base, a, b, punta in DEDOS.values():
        f.append(angulo(mundo[0], mundo[base], mundo[a]) / 180)
        f.append(angulo(mundo[base], mundo[a], mundo[b]) / 180)
        f.append(angulo(mundo[a], mundo[b], mundo[punta]) / 180)
        f.append(distancia3d(mundo[punta], mundo[0]) / palma)
    # Índice frente a los demás dedos
    f.append(distancia3d(mundo[8], mundo[12]) / palma)
    f.append(distancia3d(mundo[8], mundo[4]) / palma)
    return f


def apertura_pulgar_indice(mundo, lm, aspecto):
    """Separación pulgar-índice (para el clic), dividida entre el ancho de la palma."""
    a3 = min(distancia3d(mundo[4], mundo[8]), distancia3d(mundo[4], mundo[7]))
    a3 /= distancia3d(mundo[5], mundo[17]) or 1e-6
    a2 = min(distancia2d(lm[4], lm[8], aspecto), distancia2d(lm[4], lm[7], aspecto))
    a2 /= distancia2d(lm[5], lm[17], aspecto) or 1e-6
    return min(a3, a2)


def posicion_dedo(lm, aspecto):
    """
    Altura de la punta del índice RESPECTO A LA MANO, en "palmas".
    Si mueves toda la mano, no cambia; solo cambia al mover el dedo.
    """
    cx = (lm[0].x + lm[5].x + lm[17].x) / 3
    cy = (lm[0].y + lm[5].y + lm[17].y) / 3
    palma = distancia2d(lm[0], lm[9], aspecto) or 1e-6
    return (lm[8].y - cy) / palma, (cx, cy)


# ---------------- Filtro One Euro ----------------
class FiltroOneEuro:
    """Quita el temblor con el dedo quieto y casi no añade retraso al moverlo rápido."""

    def __init__(self, min_corte=EURO_MIN_CORTE, beta=EURO_BETA, corte_derivada=1.0):
        self.min_corte, self.beta, self.corte_d = min_corte, beta, corte_derivada
        self.reiniciar()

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
        a = self._alfa(dt, self.min_corte + self.beta * abs(self.dx))
        self.x = a * x + (1 - a) * self.x
        return self.x


# ---------------- IA ----------------
def entrenar(X, y, medir=True):
    modelo = make_pipeline(
        StandardScaler(),
        MLPClassifier(hidden_layer_sizes=(32, 16), max_iter=800, early_stopping=True, random_state=0),
    )
    precision = float(np.mean(cross_val_score(modelo, X, y, cv=5))) if medir else None
    modelo.fit(X, y)
    return modelo, precision


def corregir_ia(nuevas_X, es_postura):
    """Añade muestras corregidas (con más peso) a los datos guardados y reentrena."""
    datos = np.load(RUTA_DATOS)
    nuevas = np.repeat(np.array(nuevas_X), PESO_CORRECCION, axis=0)
    X = np.vstack([datos["X"], nuevas])
    y = np.concatenate([datos["y"], np.full(len(nuevas), es_postura)])
    modelo, _ = entrenar(X, y, medir=False)
    joblib.dump(modelo, RUTA_IA)
    np.savez(RUTA_DATOS, X=X, y=y)
    return modelo


def cargar_ia():
    if os.path.exists(RUTA_IA):
        try:
            return joblib.load(RUTA_IA)
        except Exception as e:
            print(f"No se pudo cargar la IA guardada ({e}). Hay que reentrenar.")
    return None


# ---------------- Lógica del scroll con el dedo ----------------
class ScrollDedo:
    """Recibe las manos de cada frame y decide scroll y clics. No toca la pantalla."""

    def __init__(self, ia):
        self.ia = ia
        self.activo = True
        self.prob = 0.0
        self.en_postura = False
        self.caract = None
        self.corrigiendo_hasta = 0.0
        self.filtro = FiltroOneEuro()
        self.pos_anterior = None
        self.t_anterior = None
        self.vel = 0.0               # velocidad del dedo (palmas/segundo, suavizada)
        self.golpe = 0               # 0 = sin golpe, -1 = dedo subiendo, 1 = dedo bajando
        self.ultimo_golpe_dir = 0
        self.ultimo_golpe_fin = 0.0
        self.inercia_v = 0.0
        self.acumulado = 0.0
        self.t_frame = 0.0
        # Clic
        self.toque_desde = None
        self.toque_preparado = False  # hay que tener los dedos separados antes de un toque

    def _scroll(self, cantidad):
        self.acumulado += cantidad
        unidades = int(self.acumulado)
        self.acumulado -= unidades
        return unidades

    def _terminar_golpe(self, ahora):
        if self.golpe:
            self.ultimo_golpe_dir = self.golpe
            self.ultimo_golpe_fin = ahora
            if INERCIA and self.activo:
                self.inercia_v = self.vel * INERCIA_FACTOR
            self.golpe = 0

    def _reiniciar_dedo(self):
        self.filtro.reiniciar()
        self.pos_anterior = None
        self.vel = 0.0

    def procesar(self, manos, mundos, ahora, aspecto=16 / 9):
        info = {"estado": "sin mano", "prob": None, "postura": False, "scroll": 0, "click": False,
                "pos": None, "centro": None, "golpe": 0, "lm": manos[0] if len(manos) == 1 else None}
        dt_frame = min(ahora - self.t_frame, 0.1) if self.t_frame else 1 / 30
        self.t_frame = ahora

        if len(manos) != 1:
            info["estado"] = "ignorado: 2 manos" if len(manos) >= 2 else "sin mano"
            self._terminar_golpe(ahora)
            self.en_postura = False
            self.prob = 0.0
            self._reiniciar_dedo()
            self.toque_desde, self.toque_preparado = None, False
        else:
            lm, mundo = manos[0], mundos[0]
            # --- IA: ¿está la mano en postura de scroll? ---
            self.caract = caracteristicas(mundo)
            p = float(self.ia.predict_proba(np.array([self.caract]))[0][1])
            self.prob += (p - self.prob) * SUAVIZADO_PROB
            info["prob"] = self.prob
            if self.en_postura:
                self.en_postura = self.prob > max(0.05, PROB_ENTRAR - HUECO_PROB)
            else:
                self.en_postura = self.prob > PROB_ENTRAR
            if ahora < self.corrigiendo_hasta:
                self.en_postura = False
            info["postura"] = self.en_postura

            # --- Clic: toque rápido pulgar + índice ---
            apertura = apertura_pulgar_indice(mundo, lm, aspecto)
            if apertura > TOQUE_ABIERTO:
                if self.toque_desde is not None:
                    duracion = ahora - self.toque_desde
                    golpe_reciente = ahora - self.ultimo_golpe_fin < SIN_GOLPE_ANTES or self.golpe
                    if duracion < TOQUE_MAX and not golpe_reciente and self.activo:
                        info["click"] = True
                    self.toque_desde = None
                self.toque_preparado = True
            elif apertura < TOQUE_CERRADO and self.toque_preparado and self.toque_desde is None:
                self.toque_desde = ahora
                self.toque_preparado = False
            if self.toque_desde is not None and ahora - self.toque_desde > TOQUE_MAX:
                self.toque_desde = None      # demasiado largo: no es un toque

            # --- Movimiento del dedo ---
            bruto, centro = posicion_dedo(lm, aspecto)
            pos = self.filtro(bruto, ahora)
            info["pos"], info["centro"] = pos, centro
            if not self.en_postura or self.toque_desde is not None:
                self._terminar_golpe(ahora)
                self.pos_anterior, self.t_anterior = pos, ahora
                info["estado"] = "postura de scroll" if self.en_postura else "mano (no es postura de scroll)"
            else:
                if self.pos_anterior is not None:
                    dt = max(ahora - self.t_anterior, 1e-3)
                    dpos = pos - self.pos_anterior
                    self.vel = self.vel * 0.5 + (dpos / dt) * 0.5
                    direccion = 1 if self.vel > 0 else -1

                    if self.golpe == 0 and abs(self.vel) > VEL_EMPEZAR:
                        # ¿Es el dedo volviendo justo después de un golpe? Entonces no cuenta
                        vuelta = (direccion == -self.ultimo_golpe_dir
                                  and ahora - self.ultimo_golpe_fin < BLOQUEO_RETORNO)
                        if not vuelta:
                            self.golpe = direccion
                            self.inercia_v = 0.0
                    elif self.golpe and (abs(self.vel) < VEL_TERMINAR or direccion != self.golpe):
                        self._terminar_golpe(ahora)

                    if self.golpe and self.activo:
                        # El contenido sigue al dedo: dedo hacia arriba (dpos < 0) = scroll negativo
                        info["scroll"] = self._scroll(dpos * SENSIBILIDAD)
                self.pos_anterior, self.t_anterior = pos, ahora
                info["estado"] = "SCROLL" if self.golpe else "postura de scroll: mueve el dedo"
            info["golpe"] = self.golpe

        # Inercia después de un golpe
        if self.golpe == 0 and self.inercia_v and self.activo:
            info["scroll"] += self._scroll(self.inercia_v * SENSIBILIDAD * dt_frame)
            self.inercia_v *= INERCIA_FRENADO ** dt_frame
            if abs(self.inercia_v) < 0.1:
                self.inercia_v = 0.0
        return info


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
        frame = cv2.flip(frame, 1)
        ahora = time.monotonic()
        self.tiempos = [t for t in self.tiempos if ahora - t < 1.0] + [ahora]
        ts = max(int((ahora - self.inicio) * 1000), self.ultimo_ts + 1)
        self.ultimo_ts = ts
        imagen = mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        r = self.detector.detect_for_video(imagen, ts)
        return frame, ahora, r.hand_landmarks, r.hand_world_landmarks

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


def dibujar_barra_prob(frame, prob, postura):
    h, w = frame.shape[:2]
    x0, x1, y0, y1 = 20, 320, h - 45, h - 25
    cv2.rectangle(frame, (x0, y0), (int(x0 + (x1 - x0) * prob), y1), (0, 220, 0) if postura else (200, 200, 200), -1)
    cv2.rectangle(frame, (x0, y0), (x1, y1), (255, 255, 255), 2)
    for umbral, color in ((max(0.05, PROB_ENTRAR - HUECO_PROB), (0, 165, 255)), (PROB_ENTRAR, (0, 255, 0))):
        ux = int(x0 + (x1 - x0) * umbral)
        cv2.line(frame, (ux, y0 - 6), (ux, y1 + 6), color, 3)
    texto(frame, f"IA: postura de scroll {prob * 100:.0f}% (umbral {PROB_ENTRAR * 100:.0f}%)", (x0, y0 - 12), 0.5)


# ---------------- Entrenamiento ----------------
def grabar_entrenamiento(lector):
    X, y = [], []
    ventana = "Entrenando la IA con tu mano"
    for n, (etiqueta, es_postura, segundos, instruccion) in enumerate(PASOS_ENTRENAMIENTO, 1):
        for fase, duracion in (("prepara", 3.0), ("graba", float(segundos))):
            t0 = time.monotonic()
            while time.monotonic() - t0 < duracion:
                frame, ahora, manos, mundos = lector.leer()
                if frame is None:
                    return None
                h, w = frame.shape[:2]
                transcurrido = ahora - t0
                grabado = False
                if len(manos) == 1:
                    dibujar_mano(frame, manos[0], (0, 220, 0) if es_postura else (255, 200, 0))
                    if fase == "graba" and transcurrido > DESCARTE_INICIO:
                        X.append(caracteristicas(mundos[0]))
                        y.append(es_postura)
                        grabado = True
                cv2.rectangle(frame, (0, 0), (w, 120), (40, 40, 40), -1)
                texto(frame, f"Paso {n}/{len(PASOS_ENTRENAMIENTO)}   muestras: {len(X)}", (20, 30), 0.6, (200, 200, 200))
                if fase == "prepara":
                    texto(frame, f"PREPARATE ({duracion - transcurrido:.0f})", (20, 70), 1.0, (0, 200, 255), 3)
                    texto(frame, instruccion, (20, 105), 0.6)
                else:
                    texto(frame, instruccion, (20, 70), 0.6, (0, 255, 0) if es_postura else (255, 200, 0), 2)
                    texto(frame, f"GRABANDO {duracion - transcurrido:.1f}s", (20, 105), 0.7, (0, 0, 255))
                    cv2.rectangle(frame, (0, 115), (int(w * transcurrido / duracion), 120), (0, 0, 255), -1)
                if fase == "graba" and not grabado:
                    texto(frame, "No veo una mano (o hay dos)", (20, 150), 0.7, (0, 0, 255))
                texto(frame, "q: cancelar", (20, h - 15), 0.5, (200, 200, 200), 1)
                cv2.imshow(ventana, frame)
                if cv2.waitKey(1) & 0xFF == ord("q"):
                    cv2.destroyWindow(ventana)
                    return None
    cv2.destroyWindow(ventana)

    X, y = np.array(X), np.array(y)
    if len(set(y)) < 2 or min(np.sum(y == 0), np.sum(y == 1)) < 30:
        print("No hay suficientes muestras. Vuelve a intentarlo.")
        return None
    print(f"Entrenando con {len(y)} muestras ({int(np.sum(y))} de postura de scroll)...")
    modelo, precision = entrenar(X, y)
    os.makedirs(CARPETA_IA, exist_ok=True)
    joblib.dump(modelo, RUTA_IA)
    np.savez(RUTA_DATOS, X=X, y=y)
    print(f"IA entrenada. Precisión estimada: {precision * 100:.1f}%")
    return modelo, precision


# ---------------- Programa principal ----------------
def main():
    global SENSIBILIDAD, INERCIA, PROB_ENTRAR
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
        print("Primera vez: vamos a entrenar la IA con tu mano (unos 60 segundos).")
        resultado = grabar_entrenamiento(lector)
        if resultado is None:
            print("Entrenamiento cancelado.")
            cam.release()
            cv2.destroyAllWindows()
            return
        ia, precision = resultado
        aviso, aviso_t = f"IA lista: {precision * 100:.0f}%", time.monotonic() + 1.5

    g = ScrollDedo(ia)
    invertido = False
    correccion = []
    correccion_es_postura = 0

    print("Listo. Pon el ratón encima de Instagram y mueve el índice como en el móvil. 'q' para salir.")
    while True:
        frame, ahora, manos, mundos = lector.leer()
        if frame is None:
            break
        h, w = frame.shape[:2]
        info = g.procesar(manos, mundos, ahora, w / h)

        # --- Corrección con n / s ---
        if ahora < g.corrigiendo_hasta:
            if len(manos) == 1 and g.caract is not None:
                correccion.append(g.caract)
            restante = g.corrigiendo_hasta - ahora
            if correccion_es_postura:
                msg, color = f"APRENDIENDO: esto SI es postura de scroll ({restante:.1f}s) - mueve el dedo", (0, 255, 0)
            else:
                msg, color = f"APRENDIENDO: esto NO es postura de scroll ({restante:.1f}s)", (0, 200, 255)
            texto(frame, msg, (20, 170), 0.6, color, 2)
        elif correccion:
            if len(correccion) >= 10:
                g.ia = corregir_ia(correccion, correccion_es_postura)
                que = "SI postura" if correccion_es_postura else "NO postura"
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
            dibujar_mano(frame, lm, (0, 220, 0) if info["postura"] else (160, 160, 160))
            punta = (int(lm[8].x * w), int(lm[8].y * h))
            if info["golpe"]:
                # Flecha en la punta del dedo mientras hace scroll
                fin = (punta[0], punta[1] + 50 * info["golpe"])
                cv2.arrowedLine(frame, punta, fin, (0, 255, 255), 5, tipLength=0.4)
            cv2.circle(frame, punta, 10, (0, 255, 255) if info["postura"] else (200, 200, 200), -1)
            dibujar_barra_prob(frame, info["prob"], info["postura"])

        texto(frame, "ACTIVO" if g.activo else "PAUSA", (20, 45), 1.3, (0, 220, 0) if g.activo else (0, 0, 255), 3)
        texto(frame, f"FPS: {lector.fps}", (w - 140, 40), 0.8, (0, 220, 0) if lector.fps >= 45 else (0, 200, 255), 2)
        texto(frame, info["estado"], (20, 80))
        texto(frame, f"Sensibilidad: {SENSIBILIDAD}  Inercia: {'si' if INERCIA else 'no'}  "
                     f"Invertido: {'si' if invertido else 'no'}  (c/[/]/p/i/m/+/-/q)", (20, 110), 0.5)
        texto(frame, "Entrenar IA:  n = NO es postura de scroll   s = SI es postura de scroll",
              (20, 135), 0.5, (0, 255, 255), 1)
        if ahora - aviso_t < 0.7:
            texto(frame, aviso, (w // 2 - 200, h // 2), 1.4, (0, 255, 255), 4)
        cv2.imshow("Scroll con el dedo (IA)", frame)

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
            g.inercia_v = 0.0
            correccion = []
            correccion_es_postura = 1 if tecla == ord("s") else 0
        if tecla == ord("["):
            PROB_ENTRAR = min(0.98, round(PROB_ENTRAR + 0.05, 2))
        if tecla == ord("]"):
            PROB_ENTRAR = max(0.50, round(PROB_ENTRAR - 0.05, 2))
        if tecla == ord("p"):
            g.activo = not g.activo
            g.inercia_v = 0.0
            aviso, aviso_t = ("REANUDADO" if g.activo else "PAUSADO"), ahora
        if tecla == ord("i"):
            invertido = not invertido
        if tecla == ord("m"):
            INERCIA = not INERCIA
        if tecla in (ord("+"), ord("=")):
            SENSIBILIDAD += 10
        if tecla == ord("-"):
            SENSIBILIDAD = max(10, SENSIBILIDAD - 10)

    cam.release()
    cv2.destroyAllWindows()
    detector.close()


if __name__ == "__main__":
    main()
