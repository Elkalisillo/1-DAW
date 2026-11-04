import random

import pygame

ANCHO = 800
ALTO = 600
VELOCIDAD = 5
NUM_ESTRELLAS = 150

# Inicializar Pygame
pygame.init()
pantalla = pygame.display.set_mode((ANCHO, ALTO))
# Configurar el título de la ventana
pygame.display.set_caption("Mi Juego")
# El reloj se crea una sola vez, fuera del bucle
reloj = pygame.time.Clock()

# Crear el jugador fuera del bucle para que conserve su posición entre fotogramas
jugador = pygame.Rect(400, 300, 50, 50)

# Crear las estrellas una sola vez para que no cambien de sitio en cada fotograma
estrellas = []
for _ in range(NUM_ESTRELLAS):
    x = random.randint(0, ANCHO - 1)
    y = random.randint(0, ALTO - 1)
    radio = random.randint(1, 2)
    brillo = random.randint(120, 255)
    estrellas.append((x, y, radio, brillo))

# Juego principal
while True:
    for evento in pygame.event.get():
        if evento.type == pygame.QUIT:
            pygame.quit()
            exit()

    # Aquí esta la logica del juego, el jugador se mueve con WASD
    teclas = pygame.key.get_pressed()
    if teclas[pygame.K_w]:
        # Mover jugador hacia arriba
        jugador.y -= VELOCIDAD
    if teclas[pygame.K_s]:
        # Mover jugador hacia abajo
        jugador.y += VELOCIDAD
    if teclas[pygame.K_a]:
        # Mover jugador hacia la izquierda
        jugador.x -= VELOCIDAD
    if teclas[pygame.K_d]:
        # Mover jugador hacia la derecha
        jugador.x += VELOCIDAD
    # Evitar que el jugador se salga de la pantalla
    jugador.clamp_ip(pantalla.get_rect())

    # Rellenar la pantalla con un color
    pantalla.fill((0, 0, 0))
    # Dibujar las estrellas
    for x, y, radio, brillo in estrellas:
        pygame.draw.circle(pantalla, (brillo, brillo, brillo), (x, y), radio)
    # Dibujar el jugador
    pygame.draw.rect(pantalla, (255, 255, 255), jugador)
    # Actualizar la pantalla
    pygame.display.flip()
    # Limitar la velocidad de fotogramas
    reloj.tick(60)
