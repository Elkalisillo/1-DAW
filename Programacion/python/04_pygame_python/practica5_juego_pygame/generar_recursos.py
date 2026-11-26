# generar_recursos.py
# Este script crea las imagenes y los sonidos del juego.
# Solo hace falta ejecutarlo una vez (ya estan creados en la carpeta assets).

import os
import math
import random
import wave
import struct
import shutil
import pygame

CARPETA = os.path.dirname(os.path.abspath(__file__))
IMAGENES = os.path.join(CARPETA, "assets", "imagenes")
SONIDOS = os.path.join(CARPETA, "assets", "sonidos")
FUENTES = os.path.join(CARPETA, "assets", "fuentes")

os.makedirs(IMAGENES, exist_ok=True)
os.makedirs(SONIDOS, exist_ok=True)
os.makedirs(FUENTES, exist_ok=True)

pygame.init()
random.seed(5)


# ---------------- IMAGENES ----------------

def crear_fondo_menu():
    fondo = pygame.Surface((800, 600))
    # degradado de morado oscuro a azul
    for y in range(600):
        r = 40 - y * 30 // 600
        g = 10 + y * 20 // 600
        b = 70 + y * 60 // 600
        pygame.draw.line(fondo, (r, g, b), (0, y), (800, y))
    # estrellas pequenas
    for i in range(150):
        x = random.randint(0, 799)
        y = random.randint(0, 599)
        brillo = random.randint(150, 255)
        pygame.draw.circle(fondo, (brillo, brillo, brillo), (x, y), random.choice([1, 1, 2]))
    # una luna
    pygame.draw.circle(fondo, (240, 230, 180), (650, 120), 60)
    pygame.draw.circle(fondo, (225, 215, 165), (630, 100), 12)
    pygame.draw.circle(fondo, (225, 215, 165), (675, 145), 8)
    pygame.image.save(fondo, os.path.join(IMAGENES, "fondo_menu.png"))


def crear_fondo_juego():
    fondo = pygame.Surface((800, 600))
    # cesped a cuadros
    for fila in range(0, 600, 40):
        for col in range(0, 800, 40):
            if (fila // 40 + col // 40) % 2 == 0:
                color = (70, 160, 70)
            else:
                color = (60, 145, 60)
            pygame.draw.rect(fondo, color, (col, fila, 40, 40))
    # algunas flores
    for i in range(40):
        x = random.randint(10, 790)
        y = random.randint(60, 590)
        pygame.draw.circle(fondo, random.choice([(255, 230, 90), (255, 140, 180), (255, 255, 255)]), (x, y), 3)
    pygame.image.save(fondo, os.path.join(IMAGENES, "fondo_juego.png"))


def crear_personaje():
    img = pygame.Surface((50, 50), pygame.SRCALPHA)
    pygame.draw.circle(img, (40, 120, 230), (25, 25), 23)       # cuerpo
    pygame.draw.circle(img, (20, 70, 160), (25, 25), 23, 3)     # borde
    pygame.draw.circle(img, (255, 255, 255), (17, 20), 7)       # ojo izq
    pygame.draw.circle(img, (255, 255, 255), (33, 20), 7)       # ojo der
    pygame.draw.circle(img, (0, 0, 0), (18, 21), 3)
    pygame.draw.circle(img, (0, 0, 0), (34, 21), 3)
    pygame.draw.arc(img, (0, 0, 0), (14, 22, 22, 16), math.pi, 2 * math.pi, 2)  # sonrisa
    pygame.image.save(img, os.path.join(IMAGENES, "personaje.png"))


def crear_estrella():
    img = pygame.Surface((36, 36), pygame.SRCALPHA)
    puntos = []
    for i in range(10):
        angulo = math.pi / 2 + i * math.pi / 5
        if i % 2 == 0:
            radio = 17
        else:
            radio = 7
        puntos.append((18 + radio * math.cos(angulo), 18 - radio * math.sin(angulo)))
    pygame.draw.polygon(img, (255, 215, 0), puntos)
    pygame.draw.polygon(img, (200, 150, 0), puntos, 2)
    pygame.image.save(img, os.path.join(IMAGENES, "estrella.png"))


# ---------------- SONIDOS ----------------

FRECUENCIA_MUESTREO = 22050


def guardar_wav(nombre, muestras):
    ruta = os.path.join(SONIDOS, nombre)
    with wave.open(ruta, "w") as archivo:
        archivo.setnchannels(1)
        archivo.setsampwidth(2)
        archivo.setframerate(FRECUENCIA_MUESTREO)
        datos = b""
        for m in muestras:
            m = max(-1.0, min(1.0, m))
            datos += struct.pack("<h", int(m * 32000))
        archivo.writeframes(datos)


def nota(frecuencia, duracion, volumen=0.3, tipo="seno"):
    muestras = []
    total = int(FRECUENCIA_MUESTREO * duracion)
    for i in range(total):
        t = i / FRECUENCIA_MUESTREO
        if frecuencia == 0:
            valor = 0
        elif tipo == "cuadrada":
            valor = 1 if math.sin(2 * math.pi * frecuencia * t) > 0 else -1
        else:
            valor = math.sin(2 * math.pi * frecuencia * t)
        # pequeno desvanecimiento al final de cada nota para que no "chasquee"
        envolvente = min(1.0, (total - i) / (FRECUENCIA_MUESTREO * 0.03))
        muestras.append(valor * volumen * envolvente)
    return muestras


def crear_musica_menu():
    # melodia tranquila (Do, Mi, Sol, La...)
    melodia = [262, 330, 392, 330, 349, 440, 392, 0,
               262, 330, 392, 523, 494, 392, 330, 0]
    muestras = []
    for f in melodia:
        muestras += nota(f, 0.35, 0.25, "seno")
    guardar_wav("musica_menu.wav", muestras * 2)


def crear_musica_juego():
    # melodia mas rapida y "arcade"
    melodia = [523, 659, 784, 659, 523, 659, 784, 1047,
               587, 698, 880, 698, 587, 698, 880, 0]
    muestras = []
    for f in melodia:
        muestras += nota(f, 0.18, 0.12, "cuadrada")
    guardar_wav("musica_juego.wav", muestras * 3)


def crear_sonido_paso():
    guardar_wav("paso.wav", nota(180, 0.06, 0.35, "cuadrada"))


def crear_sonido_estrella():
    guardar_wav("estrella.wav", nota(880, 0.08, 0.3) + nota(1320, 0.15, 0.3))


crear_fondo_menu()
crear_fondo_juego()
crear_personaje()
crear_estrella()
crear_musica_menu()
crear_musica_juego()
crear_sonido_paso()
crear_sonido_estrella()

# Fuente .ttf: copiamos la fuente libre que trae pygame
fuente_pygame = os.path.join(os.path.dirname(pygame.__file__), "freesansbold.ttf")
shutil.copy(fuente_pygame, os.path.join(FUENTES, "fuente_juego.ttf"))

print("Recursos creados en la carpeta assets")
