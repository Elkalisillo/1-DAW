"""
Interacciones al estilo de las gafas Apple Vision Pro, usando el detector de manos de Apple (Vision).

En las gafas MIRAS algo y PELLIZCAS. Aquí no hay seguimiento de la mirada, así que:
  - el clic va donde esté el ratón (como en las demás versiones), o
  - con la tecla r, el ratón sigue a tu mano (como "mirar" con la mano) y al pellizcar
    se queda quieto, para que el clic caiga donde apuntabas.

Gestos (con cualquier mano):
  👌 TOQUE: pellizcar y soltar rápido                -> CLIC (en Instagram pausa / reanuda el vídeo)
  👌👌 DOBLE TOQUE: dos toques seguidos              -> DOBLE CLIC (en Instagram: me gusta)
  🤏 MANTENER: pellizcar y aguantar sin moverse      -> CLIC DERECHO (menú, como el "mantener pulsado")
  🤏↕ PELLIZCAR Y ARRASTRAR arriba / abajo          -> SCROLL, el contenido sigue a la mano.
                                                        Al soltar con la mano en movimiento sigue por inercia
  🤏 🤏 DOS MANOS pellizcando y separarlas / juntarlas -> ZOOM + / ZOOM - (Cmd + y Cmd - del navegador)

Teclas (con la ventana de la cámara activa):
  r  -> puntero con la mano sí / no
  p  -> pausar / reanudar el PROGRAMA
  [  -> pellizco más difícil     ]  -> pellizco más fácil
  i  -> invertir el scroll       m  -> inercia sí / no
  +  -> más sensibilidad         -  -> menos sensibilidad
  q  -> salir

Ejecutar desde la carpeta scroll_gestos:
    .venv/bin/python comparativa/02_apple_vision/interacciones_vision_pro.py
"""
import math
import os
import sys
import time

import cv2
import objc
import pyautogui
import Vision
from Foundation import NSDictionary

CARPETA = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, CARPETA)
sys.path.insert(0, os.path.dirname(CARPETA))
sys.path.insert(0, os.path.dirname(os.path.dirname(CARPETA)))  # carpeta scroll_gestos (rapido_mac)
from comun import dibujar_mano, texto  # noqa: E402
from detector_apple_vision import ARTICULACIONES, a_cgimage  # noqa: E402
import rapido_mac  # noqa: E402  (ratón sin pausas y cámara sin cola: evita el lag)

# ---------------- Ajustes ----------------
CONFIANZA_MINIMA = 0.3
PELLIZCO_CERRAR = 0.30     # pulgar-índice / largo de la palma por debajo de esto = pellizco ([ y ])
HUECO_SOLTAR = 0.15        # como mucho, se suelta al pasar de PELLIZCO_CERRAR + esto
SEPARAR_PARA_SOLTAR = 0.10 # ...pero también se suelta en cuanto separas los dedos esto desde
                           # lo juntos que los tenías durante el pellizco (así basta separarlos un poco)
FRAMES_CERRAR = 2          # frames seguidos para confirmar el pellizco
FRAMES_SOLTAR = 2          # frames seguidos abiertos para soltar
TOQUE_MAX = 0.35           # pellizco más corto que esto y sin moverse = toque (clic)
DOBLE_TOQUE = 0.55         # dos toques en menos de esto (de soltar a soltar) = doble toque (doble clic)
MANTENER = 0.65            # pellizco quieto más largo que esto = mantener (clic derecho)
ZONA_MUERTA = 0.025        # movimiento (fracción de la imagen) para empezar a arrastrar
SENSIBILIDAD = 120         # unidades de scroll por recorrer toda la altura de la imagen
INERCIA = True
INERCIA_FRENADO = 0.04
INERCIA_MINIMA = 0.15
ZOOM_PASO = 1.18           # cuánto hay que separar / juntar las manos para un paso de zoom
PUNTERO_MARGEN = 0.15      # zona de la imagen (por los bordes) que no se usa para mover el puntero
EURO_MIN_CORTE, EURO_BETA = 1.5, 3.0

# Si el banco de pruebas encontró ajustes mejores para TU mano, se usan esos
RUTA_AJUSTES = os.path.join(CARPETA, "banco_pruebas", "ajustes_optimos.json")


def cargar_ajustes_optimos():
    if not os.path.exists(RUTA_AJUSTES):
        return None
    import json
    with open(RUTA_AJUSTES, encoding="utf-8") as f:
        datos = json.load(f)
    for nombre, valor in datos.get("ajustes", {}).items():
        if nombre in globals():
            globals()[nombre] = valor
    return datos


AJUSTES_CARGADOS = cargar_ajustes_optimos()

pyautogui.FAILSAFE = False
pyautogui.PAUSE = 0
ANCHO_PANTALLA, ALTO_PANTALLA = pyautogui.size()

peticion = Vision.VNDetectHumanHandPoseRequest.alloc().init()
peticion.setMaximumHandCount_(2)


# ---------------- Detección (Apple Vision) ----------------
def detectar_crudo(frame):
    """
    Lo que da Vision tal cual: [(lado, [(x, y, confianza) o None] * 21)], coordenadas 0-1.
    Se separa del filtrado para que el banco de pruebas pueda guardarlo y probar ajustes
    (como CONFIANZA_MINIMA) sin volver a pasar el vídeo por Vision.
    La imagen está en espejo, así que la mano que Vision llama "izquierda" es tu derecha.
    """
    manos = []
    with objc.autorelease_pool():
        manejador = Vision.VNImageRequestHandler.alloc().initWithCGImage_options_(
            a_cgimage(frame), NSDictionary.dictionary())
        ok, _ = manejador.performRequests_error_([peticion], None)
        if not ok:
            return manos
        for obs in peticion.results() or []:
            puntos, _ = obs.recognizedPointsForJointsGroupName_error_(
                Vision.VNHumanHandPoseObservationJointsGroupNameAll, None)
            if puntos is None:
                continue
            mano = []
            for nombre in ARTICULACIONES:
                p = puntos.get(nombre)
                if p is None:
                    mano.append(None)
                else:
                    loc = p.location()
                    mano.append((float(loc.x), float(1 - loc.y), float(p.confidence())))
            lado = {Vision.VNChiralityLeft: "derecha", Vision.VNChiralityRight: "izquierda"}.get(obs.chirality(), "?")
            manos.append((lado, mano))
    return manos


def filtrar(crudo):
    """Quita los puntos con poca confianza y las manos sin los puntos imprescindibles."""
    manos = []
    for lado, mano in crudo:
        puntos = [(p[0], p[1]) if p is not None and p[2] >= CONFIANZA_MINIMA else None for p in mano]
        if any(puntos[i] is None for i in (0, 4, 7, 8, 9)):
            continue      # sin muñeca, pulgar o índice no se puede saber si pellizcas
        manos.append((lado, puntos))
    return manos


def detectar(frame):
    """Devuelve [(lado, puntos)], con puntos en coordenadas 0-1 (None si poca confianza)."""
    return filtrar(detectar_crudo(frame))


# ---------------- Utilidades ----------------
def dist(a, b, aspecto):
    return math.hypot((a[0] - b[0]) * aspecto, a[1] - b[1])


def apertura(mano, aspecto):
    """Separación pulgar-índice (punta o yema) dividida entre el largo de la palma."""
    palma = dist(mano[0], mano[9], aspecto) or 1e-6
    return min(dist(mano[4], mano[8], aspecto), dist(mano[4], mano[7], aspecto)) / palma


def punto_mano(mano):
    """
    Punto que se usa para medir el movimiento: entre la muñeca y la base del dedo corazón.
    No se mueve al juntar o separar los dedos (el punto entre pulgar e índice sí, y haría
    que cada toque pareciera un arrastre).
    """
    return ((mano[0][0] + mano[9][0]) / 2, (mano[0][1] + mano[9][1]) / 2)


class FiltroOneEuro:
    def __init__(self):
        self.x, self.dx, self.t = None, 0.0, None

    @staticmethod
    def _alfa(dt, corte):
        return 1.0 / (1.0 + 1.0 / (2 * math.pi * corte * dt))

    def __call__(self, x, t):
        if self.x is None:
            self.x, self.t = x, t
            return x
        dt = max(t - self.t, 1e-3)
        self.t = t
        a_d = self._alfa(dt, 1.0)
        self.dx = a_d * (x - self.x) / dt + (1 - a_d) * self.dx
        a = self._alfa(dt, EURO_MIN_CORTE + EURO_BETA * abs(self.dx))
        self.x = a * x + (1 - a) * self.x
        return self.x


# ---------------- Estado de cada mano ----------------
class Mano:
    def __init__(self):
        self.pellizco = False
        self.frames_cerrado = self.frames_abierto = 0
        self.t_inicio = 0.0
        self.origen = None
        self.ultimo = None
        self.ultimo_t = 0.0
        self.arrastrando = False
        self.mantenido = False
        self.en_zoom = False       # esta mano ha participado en un zoom: no hace scroll hasta soltar
        self.min_ap = 0.0          # lo más juntos que han estado los dedos en este pellizco
        self.max_ap = 99.0         # lo más separados que han estado desde que soltaste
        self.umbral_soltar = None  # separación a partir de la cual se suelta (para dibujarla)
        self.velocidad = 0.0
        self.fx, self.fy = FiltroOneEuro(), FiltroOneEuro()
        self.visto = 0.0
        self.punto = None          # centro de la mano filtrado (0-1)


class Interacciones:
    """Convierte las manos de cada fotograma en eventos: clic, doble clic, clic derecho, scroll, zoom."""

    def __init__(self):
        self.manos = {}
        self.activo = True
        self.acumulado = 0.0
        self.inercia_v = 0.0
        self.ultimo_toque = float("-inf")   # aún no ha habido ningún toque
        self.zoom_base = None
        self.t_frame = 0.0

    def procesar(self, detectadas, ahora, aspecto):
        ev = {"clic": False, "doble": False, "derecho": False, "scroll": 0, "zoom": 0, "estado": {}}
        dt_frame = min(ahora - self.t_frame, 0.1) if self.t_frame else 1 / 30
        self.t_frame = ahora

        vistas = set()
        for lado, puntos in detectadas:
            clave = lado if lado not in vistas else lado + "2"
            vistas.add(clave)
            m = self.manos.setdefault(clave, Mano())
            m.visto = ahora
            self._actualizar(m, puntos, ahora, aspecto, ev, clave)
        # Manos que han desaparecido: se sueltan
        for clave in list(self.manos):
            if clave not in vistas and ahora - self.manos[clave].visto > 0.3:
                self._soltar(self.manos[clave], ahora, ev, por_perdida=True)
                del self.manos[clave]

        # --- Dos manos pellizcando: zoom ---
        pellizcando = [m for m in self.manos.values() if m.pellizco and m.punto]
        if len(pellizcando) == 2:
            for m in pellizcando:
                m.en_zoom = True          # con dos manos no hay scroll ni toques
            d = dist(pellizcando[0].punto, pellizcando[1].punto, aspecto)
            if self.zoom_base is None:
                self.zoom_base = d
            elif d > self.zoom_base * ZOOM_PASO:
                ev["zoom"], self.zoom_base = 1, d
            elif d < self.zoom_base / ZOOM_PASO:
                ev["zoom"], self.zoom_base = -1, d
            ev["zoom_linea"] = (pellizcando[0].punto, pellizcando[1].punto)
        else:
            self.zoom_base = None

        # --- Inercia del scroll ---
        if not any(m.pellizco for m in self.manos.values()) and self.inercia_v and self.activo:
            ev["scroll"] += self._scroll(self.inercia_v * dt_frame)
            self.inercia_v *= INERCIA_FRENADO ** dt_frame
            if abs(self.inercia_v) < 0.05:
                self.inercia_v = 0.0
        if not self.activo:
            ev.update(clic=False, doble=False, derecho=False, scroll=0, zoom=0)
        return ev

    def _scroll(self, dy):
        self.acumulado += dy * SENSIBILIDAD
        unidades = int(self.acumulado)
        self.acumulado -= unidades
        return unidades

    def _actualizar(self, m, puntos, ahora, aspecto, ev, clave):
        ap = apertura(puntos, aspecto)
        px, py = punto_mano(puntos)
        x, y = m.fx(px, ahora), m.fy(py, ahora)
        m.punto = (x, y)

        if m.pellizco:
            m.min_ap = min(m.min_ap, ap)
            m.umbral_soltar = min(PELLIZCO_CERRAR + HUECO_SOLTAR, m.min_ap + SEPARAR_PARA_SOLTAR)
            cerrado = ap < m.umbral_soltar
        else:
            # Para volver a pellizcar hay que JUNTAR los dedos respecto a lo separados que estaban
            # (si solo los separaste un poco, no vale con quedarse ahí: no hay clics fantasma)
            m.max_ap = max(m.max_ap, ap)
            cerrado = ap < min(PELLIZCO_CERRAR, m.max_ap - SEPARAR_PARA_SOLTAR)
        m.frames_cerrado = m.frames_cerrado + 1 if cerrado else 0
        m.frames_abierto = 0 if cerrado else m.frames_abierto + 1

        if not m.pellizco and m.frames_cerrado >= FRAMES_CERRAR:
            m.pellizco = True
            m.min_ap = ap
            m.t_inicio = ahora
            m.origen = m.ultimo = (x, y)
            m.ultimo_t = ahora
            m.arrastrando = m.mantenido = m.en_zoom = False
            m.velocidad = 0.0
            self.inercia_v = 0.0
        elif m.pellizco and m.frames_abierto >= FRAMES_SOLTAR:
            self._soltar(m, ahora, ev)
        elif m.pellizco and m.frames_abierto == 0:
            if not m.arrastrando and not m.mantenido and not m.en_zoom:
                if math.hypot(x - m.origen[0], y - m.origen[1]) > ZONA_MUERTA:
                    m.arrastrando = True
                elif ahora - m.t_inicio > MANTENER:
                    m.mantenido = True
                    ev["derecho"] = True
            if m.arrastrando and not m.en_zoom and self.zoom_base is None:
                dy = y - m.ultimo[1]
                ev["scroll"] += self._scroll(dy)
                dt = max(ahora - m.ultimo_t, 1e-3)
                m.velocidad = m.velocidad * 0.6 + (dy / dt) * 0.4
            m.ultimo, m.ultimo_t = (x, y), ahora

        if m.pellizco:
            estado = ("zoom" if m.en_zoom else "arrastrando" if m.arrastrando
                      else "mantenido" if m.mantenido else "pellizco")
        else:
            estado = "lista"
        ev["estado"][clave] = (estado, ap, puntos, m.umbral_soltar if m.pellizco else None)

    def _soltar(self, m, ahora, ev, por_perdida=False):
        if not m.pellizco:
            return
        duracion = ahora - m.t_inicio
        if (not m.arrastrando and not m.mantenido and not m.en_zoom
                and duracion < TOQUE_MAX and not por_perdida):
            if ahora - self.ultimo_toque < DOBLE_TOQUE:
                ev["doble"] = True
                self.ultimo_toque = float("-inf")
            else:
                self.ultimo_toque = ahora
            ev["clic"] = True       # dos clics seguidos = doble clic para el sistema
        elif m.arrastrando and not m.en_zoom and INERCIA and abs(m.velocidad) > INERCIA_MINIMA:
            self.inercia_v = m.velocidad
        m.pellizco = m.arrastrando = m.mantenido = m.en_zoom = False
        m.max_ap = 0.0
        m.frames_cerrado = m.frames_abierto = 0


# ---------------- Programa principal ----------------
def main():
    global PELLIZCO_CERRAR, SENSIBILIDAD, INERCIA
    cam = rapido_mac.CamaraRapida(0, 1280, 720, 60)
    if not cam.isOpened():
        print("No se pudo abrir la cámara. Revisa el permiso de Cámara para tu Terminal.")
        return

    g = Interacciones()
    invertido = False
    puntero = False
    aviso, aviso_t = "", 0.0
    tiempos = []
    ms_detector = ms_acciones = 0.0
    if AJUSTES_CARGADOS:
        print(f"Usando ajustes optimizados para tu mano (acierto medido: {AJUSTES_CARGADOS.get('acierto', '?')}%)")
    print("Listo. Pon el ratón encima de Instagram y usa los gestos. 'q' para salir.")

    while True:
        ok, frame = cam.leer()
        if not ok:
            break
        frame = cv2.flip(frame, 1)
        h, w = frame.shape[:2]
        ahora = time.monotonic()
        tiempos = [t for t in tiempos if ahora - t < 1.0] + [ahora]

        t0 = time.perf_counter()
        detectadas = detectar(frame)
        t1 = time.perf_counter()
        ev = g.procesar(detectadas, ahora, w / h)

        # --- Acciones en el Mac ---
        if ev["scroll"]:
            rapido_mac.scroll(-ev["scroll"] if invertido else ev["scroll"])
        if ev["clic"]:
            rapido_mac.clic()
            aviso, aviso_t = ("DOBLE TOQUE" if ev["doble"] else "TOQUE"), ahora
        if ev["derecho"]:
            rapido_mac.clic("derecho")
            aviso, aviso_t = "MANTENER (clic derecho)", ahora
        if ev["zoom"]:
            pyautogui.hotkey("command", "=" if ev["zoom"] > 0 else "-")
            aviso, aviso_t = ("ZOOM +" if ev["zoom"] > 0 else "ZOOM -"), ahora
        # Puntero con la mano: sigue el punto de pellizco y se congela mientras pellizcas
        if puntero and g.activo:
            libres = [m for m in g.manos.values() if m.punto and not m.pellizco]
            if libres and not any(m.pellizco for m in g.manos.values()):
                x, y = libres[0].punto
                u = min(1, max(0, (x - PUNTERO_MARGEN) / (1 - 2 * PUNTERO_MARGEN)))
                v = min(1, max(0, (y - PUNTERO_MARGEN) / (1 - 2 * PUNTERO_MARGEN)))
                rapido_mac.mover(u * (ANCHO_PANTALLA - 1), v * (ALTO_PANTALLA - 1))

        t2 = time.perf_counter()
        ms_detector = ms_detector * 0.8 + (t1 - t0) * 1000 * 0.2
        ms_acciones = ms_acciones * 0.8 + (t2 - t1) * 1000 * 0.2

        # --- Pantalla ---
        colores = {"lista": (160, 160, 160), "pellizco": (0, 255, 0), "arrastrando": (0, 255, 255),
                   "mantenido": (255, 0, 255), "zoom": (255, 120, 0)}
        fila = 175
        for clave, (estado, ap, puntos, soltar) in ev["estado"].items():
            px = [(p[0] * w, p[1] * h) if p else None for p in puntos]
            dibujar_mano(frame, px, colores[estado])
            cx, cy = int((puntos[4][0] + puntos[8][0]) / 2 * w), int((puntos[4][1] + puntos[8][1]) / 2 * h)
            if estado == "lista":
                radio = int(12 + 30 * max(0.0, min(1.0, (ap - PELLIZCO_CERRAR) / 0.5)))
                cv2.circle(frame, (cx, cy), radio, (255, 255, 255), 2)
            else:
                cv2.circle(frame, (cx, cy), 14, colores[estado], -1)
            umbral = f"suelta > {soltar:.2f}" if soltar is not None else f"pellizco < {PELLIZCO_CERRAR:.2f}"
            texto(frame, f"mano {clave}: {estado}  (separacion {ap:.2f}, {umbral})",
                  (20, fila), 0.55, colores[estado])
            fila += 25
        if "zoom_linea" in ev:
            (ax, ay), (bx, by) = ev["zoom_linea"]
            cv2.line(frame, (int(ax * w), int(ay * h)), (int(bx * w), int(by * h)), (255, 0, 255), 3)

        cv2.rectangle(frame, (0, 0), (w, 150), (30, 30, 30), -1)
        texto(frame, "ACTIVO" if g.activo else "PAUSA", (20, 45), 1.2, (0, 220, 0) if g.activo else (0, 0, 255), 3)
        texto(frame, f"Apple Vision  FPS: {len(tiempos)}/{cam.fps_camara} (programa/camara)   "
                     f"detector {ms_detector:.1f} ms  acciones {ms_acciones:.1f} ms   "
                     f"Puntero: {'SI' if puntero else 'no'} (r)", (230, 40), 0.5)
        texto(frame, "Toque = clic | Doble toque = doble clic | Mantener = clic derecho", (20, 80), 0.55, (0, 255, 255), 1)
        texto(frame, "Pellizcar y arrastrar = scroll | 2 manos pellizcando: separar/juntar = zoom", (20, 105), 0.55,
              (0, 255, 255), 1)
        texto(frame, f"Sensibilidad {SENSIBILIDAD}  Inercia {'si' if INERCIA else 'no'}  "
                     f"Invertido {'si' if invertido else 'no'}   (r/p/[/]/i/m/+/-/q)", (20, 135), 0.5, (200, 200, 200), 1)
        if ahora - aviso_t < 0.7:
            texto(frame, aviso, (w // 2 - 200, h // 2), 1.5, (0, 255, 255), 4)
        cv2.imshow("Interacciones Vision Pro (Apple Vision)", frame)

        tecla = cv2.waitKey(1) & 0xFF
        if tecla == ord("q"):
            break
        if tecla == ord("r"):
            puntero = not puntero
        if tecla == ord("p"):
            g.activo = not g.activo
            g.inercia_v = 0.0
            aviso, aviso_t = ("REANUDADO" if g.activo else "PAUSADO"), ahora
        if tecla == ord("["):
            PELLIZCO_CERRAR = max(0.10, round(PELLIZCO_CERRAR - 0.05, 2))
        if tecla == ord("]"):
            PELLIZCO_CERRAR = min(0.80, round(PELLIZCO_CERRAR + 0.05, 2))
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


if __name__ == "__main__":
    main()
