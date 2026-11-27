"""
Utilidades para que los programas de gestos NO se laggeen.

1) Eventos de ratón directos a macOS (Quartz), sin las pausas de pyautogui.
   pyautogui se para 10 ms en cada scroll, clic y movimiento del ratón "para que el
   sistema se ponga al día". Con la mano en cámara se manda scroll casi en cada
   fotograma, así que esas pausas se acumulan y el programa va más lento que la cámara.
   Aquí se envían los mismos eventos sin esperar (tardan una fracción de milisegundo).

2) Cámara en un hilo aparte que siempre da el ÚLTIMO fotograma.
   Si el programa tarda en procesar un fotograma, OpenCV guarda los siguientes en una
   cola y la imagen va cada vez más atrasada. Con el hilo, los fotogramas viejos se
   descartan y siempre trabajas con lo que la cámara ve AHORA.
"""
import threading
import time

import cv2
import Quartz

# ---------------- Ratón ----------------
_ultimo_clic = {"t": 0.0, "pos": None, "boton": None, "n": 0}
TIEMPO_DOBLE_CLIC = 0.5


def posicion():
    p = Quartz.CGEventGetLocation(Quartz.CGEventCreate(None))
    return p.x, p.y


def scroll(lineas):
    """Igual que pyautogui.scroll (en líneas, positivo = hacia arriba) pero sin pausas."""
    lineas = int(lineas)
    signo = 1 if lineas >= 0 else -1
    restante = abs(lineas)
    while restante > 0:
        paso = min(10, restante)      # macOS recomienda pasos de -10 a 10
        ev = Quartz.CGEventCreateScrollWheelEvent(None, Quartz.kCGScrollEventUnitLine, 1, signo * paso)
        Quartz.CGEventPost(Quartz.kCGHIDEventTap, ev)
        restante -= paso


def mover(x, y):
    ev = Quartz.CGEventCreateMouseEvent(None, Quartz.kCGEventMouseMoved, (x, y), Quartz.kCGMouseButtonLeft)
    Quartz.CGEventPost(Quartz.kCGHIDEventTap, ev)


def clic(boton="izquierdo"):
    """
    Clic donde está el ratón. Si llega otro clic enseguida en el mismo sitio, se marca
    como doble clic (macOS solo lo reconoce como doble si el evento lo dice).
    """
    x, y = posicion()
    ahora = time.monotonic()
    u = _ultimo_clic
    if (u["boton"] == boton and ahora - u["t"] < TIEMPO_DOBLE_CLIC and u["pos"]
            and abs(u["pos"][0] - x) < 5 and abs(u["pos"][1] - y) < 5):
        u["n"] += 1
    else:
        u["n"] = 1
    u.update(t=ahora, pos=(x, y), boton=boton)

    if boton == "derecho":
        abajo, arriba, b = Quartz.kCGEventRightMouseDown, Quartz.kCGEventRightMouseUp, Quartz.kCGMouseButtonRight
    else:
        abajo, arriba, b = Quartz.kCGEventLeftMouseDown, Quartz.kCGEventLeftMouseUp, Quartz.kCGMouseButtonLeft
    for tipo in (abajo, arriba):
        ev = Quartz.CGEventCreateMouseEvent(None, tipo, (x, y), b)
        Quartz.CGEventSetIntegerValueField(ev, Quartz.kCGMouseEventClickState, u["n"])
        Quartz.CGEventPost(Quartz.kCGHIDEventTap, ev)


# ---------------- Cámara ----------------
class CamaraRapida:
    """Lee la cámara en segundo plano y guarda solo el fotograma más reciente."""

    def __init__(self, indice=0, ancho=1280, alto=720, fps=60):
        self.cam = cv2.VideoCapture(indice)
        self.ok = self.cam.isOpened()
        if not self.ok:
            return
        self.cam.set(cv2.CAP_PROP_FRAME_WIDTH, ancho)
        self.cam.set(cv2.CAP_PROP_FRAME_HEIGHT, alto)
        self.cam.set(cv2.CAP_PROP_FPS, fps)
        self.cam.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        self._frame = None
        self._numero = 0
        self._entregado = 0
        self._cond = threading.Condition()
        self._seguir = True
        self.tiempos = []             # para medir los FPS reales de la cámara
        self._hilo = threading.Thread(target=self._bucle, daemon=True)
        self._hilo.start()

    def _bucle(self):
        while self._seguir:
            ok, frame = self.cam.read()
            if not ok:
                time.sleep(0.005)
                continue
            ahora = time.monotonic()
            with self._cond:
                self._frame = frame
                self._numero += 1
                self.tiempos = [t for t in self.tiempos if ahora - t < 1.0] + [ahora]
                self._cond.notify_all()

    def leer(self, espera_max=1.0):
        """Devuelve el fotograma más nuevo (espera si aún no ha llegado uno nuevo)."""
        with self._cond:
            if self._numero == self._entregado:
                self._cond.wait(timeout=espera_max)
            if self._frame is None:
                return False, None
            descartados = self._numero - self._entregado - 1
            self._entregado = self._numero
            self.descartados = max(0, descartados)
            return True, self._frame.copy()

    # Mismos nombres que cv2.VideoCapture, para poder cambiarla sin tocar el resto del programa
    def read(self):
        return self.leer()

    def set(self, propiedad, valor):
        return self.cam.set(propiedad, valor) if self.ok else False

    def get(self, propiedad):
        return self.cam.get(propiedad) if self.ok else 0

    @property
    def fps_camara(self):
        return len(self.tiempos)

    def isOpened(self):
        return self.ok

    def release(self):
        self._seguir = False
        if self.ok:
            self._hilo.join(timeout=1.0)
            self.cam.release()
