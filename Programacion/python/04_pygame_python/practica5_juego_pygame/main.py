# ==========================================================
#  Practica 5 - Juego Pygame: "Caza Estrellas"
#
#  Objetivo: mover al personaje y coger todas las estrellas
#  que puedas. Cada estrella vale 10 puntos.
#
#  Controles:
#    ESPACIO -> empezar a jugar (desde el menu)
#    Flechas -> mover al personaje
#    ESC     -> volver al menu
# ==========================================================

# ---------------- IMPORTS ----------------
import os        # para trabajar con carpetas y rutas de archivos
import random    # para sacar numeros al azar (posicion de la estrella)
import pygame    # la libreria para hacer el juego

# Cambiamos la carpeta de trabajo a la carpeta donde esta este archivo.
# Asi Python encuentra la carpeta "assets" aunque ejecutemos el juego
# desde otro sitio (por ejemplo desde VS Code).
os.chdir(os.path.dirname(os.path.abspath(__file__)))

# ---------------- CONSTANTES ----------------
# Tamano de la ventana en pixeles
ANCHO = 800
ALTO = 600

# Colores en formato RGB (rojo, verde, azul), cada uno de 0 a 255
BLANCO = (255, 255, 255)
AMARILLO = (255, 215, 0)

# ---------------- INICIAR PYGAME ----------------
pygame.init()                                         # arranca todos los modulos de pygame
ventana = pygame.display.set_mode((ANCHO, ALTO))      # crea la ventana del juego
pygame.display.set_caption("Caza Estrellas")          # titulo que sale arriba de la ventana
reloj = pygame.time.Clock()                           # reloj para controlar la velocidad (FPS)

# ---------------- CARGAR IMAGENES ----------------
# pygame.image.load() lee una imagen del disco y la guarda en una variable
fondo_menu = pygame.image.load("assets/imagenes/fondo_menu.png")      # fondo de la pantalla de menu
fondo_juego = pygame.image.load("assets/imagenes/fondo_juego.png")    # fondo de la pantalla de juego
img_personaje = pygame.image.load("assets/imagenes/personaje.png")    # dibujo del personaje
img_estrella = pygame.image.load("assets/imagenes/estrella.png")      # dibujo de la estrella

# ---------------- CARGAR SONIDOS ----------------
# pygame.mixer.Sound() carga un efecto de sonido corto
sonido_paso = pygame.mixer.Sound("assets/sonidos/paso.wav")          # suena al moverse
sonido_estrella = pygame.mixer.Sound("assets/sonidos/estrella.wav")  # suena al coger una estrella

# ---------------- CARGAR FUENTES ----------------
# pygame.font.Font(archivo, tamano) carga una fuente .ttf con un tamano de letra
fuente_grande = pygame.font.Font("assets/fuentes/fuente_juego.ttf", 70)  # para el titulo
fuente = pygame.font.Font("assets/fuentes/fuente_juego.ttf", 28)         # para el resto de textos

# ---------------- PERSONAJE Y ESTRELLA ----------------
# get_rect() crea un rectangulo (Rect) del mismo tamano que la imagen.
# El Rect guarda la posicion (x, y) y el tamano, y nos sirve para
# mover la imagen y para saber si dos cosas se tocan.

# El personaje empieza en el centro de la ventana
personaje = img_personaje.get_rect(center=(ANCHO // 2, ALTO // 2))

# La estrella empieza en la posicion x=100, y=100 (esquina de arriba a la izquierda)
estrella = img_estrella.get_rect(topleft=(100, 100))

# ---------------- VARIABLES DEL JUEGO ----------------
puntos = 0           # puntos que lleva el jugador
pantalla = "menu"    # en que pantalla estamos: "menu" o "juego"

# ---------------- MUSICA DEL MENU ----------------
# La musica se carga con pygame.mixer.music (es distinta a los efectos de sonido)
pygame.mixer.music.load("assets/sonidos/musica_menu.wav")  # carga la cancion del menu
pygame.mixer.music.play(-1)                                # -1 significa que se repite siempre

# ==========================================================
#                   BUCLE PRINCIPAL
#  Todo lo que hay dentro se repite 60 veces por segundo
#  hasta que cerremos la ventana.
# ==========================================================
jugando = True
while jugando:

    # ---------- 1. EVENTOS (lo que hace el jugador) ----------
    # pygame.event.get() nos da una lista con todo lo que ha pasado
    # (teclas pulsadas, clics, cerrar la ventana...)
    for evento in pygame.event.get():

        # Si el jugador pulsa la X de la ventana, salimos del bucle
        if evento.type == pygame.QUIT:
            jugando = False

        # KEYDOWN = se acaba de pulsar una tecla (solo avisa una vez)
        if evento.type == pygame.KEYDOWN:

            # Si estamos en el menu y pulsa ESPACIO -> empieza el juego
            if pantalla == "menu" and evento.key == pygame.K_SPACE:
                pantalla = "juego"   # cambiamos de pantalla
                puntos = 0           # reiniciamos los puntos
                # Cambiamos la musica por la del juego
                pygame.mixer.music.load("assets/sonidos/musica_juego.wav")
                pygame.mixer.music.play(-1)

            # Si estamos jugando y pulsa ESC -> volvemos al menu
            elif pantalla == "juego" and evento.key == pygame.K_ESCAPE:
                pantalla = "menu"    # cambiamos de pantalla
                # Volvemos a poner la musica del menu
                pygame.mixer.music.load("assets/sonidos/musica_menu.wav")
                pygame.mixer.music.play(-1)

            # Si estamos jugando y pulsa una flecha -> suena el paso
            elif pantalla == "juego" and evento.key in (pygame.K_LEFT, pygame.K_RIGHT, pygame.K_UP, pygame.K_DOWN):
                sonido_paso.play()

    # ---------- 2. PANTALLA DE MENU ----------
    if pantalla == "menu":
        # blit() dibuja una imagen en la ventana en la posicion indicada.
        # (0, 0) es la esquina de arriba a la izquierda.
        ventana.blit(fondo_menu, (0, 0))

        # render(texto, suavizado, color) convierte un texto en una imagen
        titulo = fuente_grande.render("CAZA ESTRELLAS", True, AMARILLO)
        texto = fuente.render("Pulsa ESPACIO para empezar", True, BLANCO)

        # Dibujamos los textos (las x estan calculadas para que queden centrados)
        ventana.blit(titulo, (82, 180))
        ventana.blit(texto, (192, 400))

    # ---------- 3. PANTALLA DE JUEGO ----------
    elif pantalla == "juego":

        # --- Mover al personaje ---
        # get_pressed() nos dice que teclas estan pulsadas AHORA MISMO.
        # Asi el personaje se mueve todo el rato mientras mantengas la tecla.
        teclas = pygame.key.get_pressed()
        if teclas[pygame.K_LEFT]:
            personaje.x -= 5     # izquierda: restamos a la x
        if teclas[pygame.K_RIGHT]:
            personaje.x += 5     # derecha: sumamos a la x
        if teclas[pygame.K_UP]:
            personaje.y -= 5     # arriba: restamos a la y (la y crece hacia abajo)
        if teclas[pygame.K_DOWN]:
            personaje.y += 5     # abajo: sumamos a la y

        # --- No salirse de la ventana ---
        # clamp_ip() mete el rectangulo del personaje dentro del de la ventana
        # si se ha salido un poco por algun borde.
        personaje.clamp_ip(ventana.get_rect())

        # --- Coger la estrella ---
        # colliderect() devuelve True si los dos rectangulos se tocan
        if personaje.colliderect(estrella):
            puntos += 10             # sumamos 10 puntos
            sonido_estrella.play()   # suena el efecto de la estrella
            # Ponemos la estrella en un sitio al azar dentro de la ventana.
            # Restamos su tamano para que no se quede medio fuera.
            # La y empieza en 50 para que no tape el marcador de puntos.
            estrella.x = random.randint(0, ANCHO - estrella.width)
            estrella.y = random.randint(50, ALTO - estrella.height)

        # --- Dibujar todo ---
        # El orden importa: lo primero que se dibuja queda debajo.
        ventana.blit(fondo_juego, (0, 0))      # 1. el fondo
        ventana.blit(img_estrella, estrella)   # 2. la estrella (en la posicion de su Rect)
        ventana.blit(img_personaje, personaje) # 3. el personaje (en la posicion de su Rect)

        # Marcador de puntos arriba a la izquierda.
        # str() convierte el numero en texto para poder unirlo con "Puntos: "
        marcador = fuente.render("Puntos: " + str(puntos), True, AMARILLO)
        ventana.blit(marcador, (10, 10))

    # ---------- 4. ACTUALIZAR LA VENTANA ----------
    pygame.display.flip()   # muestra en pantalla todo lo que hemos dibujado
    reloj.tick(60)          # espera lo necesario para ir a 60 fotogramas por segundo

# Al salir del bucle cerramos pygame correctamente
pygame.quit()
